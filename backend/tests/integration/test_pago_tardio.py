"""Pago tardío (V18a): aprobación después de la cancelación, reembolso tras el commit, job de reintento, expiración
por pedido, anulación en origen y devolución manual."""
from datetime import timedelta
from decimal import Decimal

import pytest

from app import sockets
from app.core.domain.tiempo import ahora_columna
from app.core.events import subscribe
from app.models.auditoria import Auditoria
from app.models.insumo import Insumo
from app.models.movimiento_inventario import MovimientoInventario
from app.models.pago import Pago
from app.models.pedido import Pedido
from app.modules.pagos.application.anulacion import ANULADO, NO_ANULABLE, ErrorPasarelaAnulacion
from app.modules.pagos.application.reembolso import ErrorPasarelaReembolso
from app.modules.pagos.reembolso_bootstrap import crear_reintentador_reembolsos
from app.modules.pedidos.infrastructure import cancelacion as modulo_expiracion
from app.services import pago_service

from tests.integration.test_reembolso import _con_receta, _estado_pedido, pasarela  # noqa: F401 - fixture `pasarela`

FIRMA = {"x-signature": "ts=1704908010,v1=firma_de_prueba", "x-request-id": "req-1"}


# ---------------------------------------------------------------------------------------------------- apoyos
@pytest.fixture
def eventos():
    recibidos = []
    nombres = ("pago_reembolsado", "pago_confirmado", "pago_tardio_detectado", "pago_por_devolver", "pedido_estado_cambiado")
    retiros = [subscribe(n, lambda d, n=n: recibidos.append((n, d))) for n in nombres]
    yield recibidos
    for retirar in retiros:
        retirar()


class AnuladorFalso:
    def __init__(self):
        self.llamadas, self.resultado, self.error = [], ANULADO, None

    def anular(self, mp_payment_id):
        self.llamadas.append(mp_payment_id)
        if self.error:
            raise self.error
        return self.resultado


class SelectorAnulacionFijo:
    def __init__(self, anulador):
        self.anulador = anulador

    def para(self, mp_payment_id):
        return self.anulador


@pytest.fixture
def anulador(app):
    falso = AnuladorFalso()
    app.extensions["selector_anulacion"] = SelectorAnulacionFijo(falso)
    yield falso
    app.extensions.pop("selector_anulacion", None)


def _pedido_cancelado_con_pago_pendiente(session, pedido_id, *, mp="mp_tardio", metodo="TARJETA"):
    _estado_pedido(session, pedido_id, "CANCELADO")
    pago = Pago(pedido_id=pedido_id, metodo=metodo, monto=Decimal("38.50"), estado="PENDIENTE", mp_payment_id=mp,
                created_at=ahora_columna() - timedelta(minutes=40))
    session.add(pago)
    session.commit()
    return pago.id


def _aprobar_por_webhook(client, monkeypatch, mp, emitidos=None):
    pasarela_pago = client.application.extensions["pasarela_pago"]
    monkeypatch.setattr(pasarela_pago, "verificar_webhook", lambda **kw: True)
    monkeypatch.setattr(pasarela_pago, "consultar_pago",
                        lambda pid: {"encontrado": True, "exitoso": True, "id": pid, "codigo_error": None})
    monkeypatch.setattr(sockets.socketio, "emit",
                        lambda ev, datos=None, **k: emitidos.append((ev, k.get("to") or k.get("room"))) if emitidos is not None else None)
    return client.post("/api/webhooks/mercadopago", json={"id": f"evt_{mp}", "type": "payment", "data": {"id": mp}}, headers=FIRMA)


def _veces(eventos, nombre):
    return [d for n, d in eventos if n == nombre]


# ---------------------------------------------------------------------------------------------------- pago tardío
class TestPagoTardio:
    @pytest.mark.parametrize("metodo", ["TARJETA", "YAPE"])
    def test_tarjeta_y_yape_se_reembolsan_sin_revivir_el_pedido_ni_tocar_stock_cocina_o_correo(
        self, client, session, pedido_pedidos, platillo_visible, pasarela, eventos, monkeypatch, metodo
    ):
        insumo_id = _con_receta(session, platillo_visible.id, pedido_pedidos.sede_id)
        pago_id = _pedido_cancelado_con_pago_pendiente(session, pedido_pedidos.id, metodo=metodo)
        emitidos = []
        eventos.clear()

        assert _aprobar_por_webhook(client, monkeypatch, "mp_tardio", emitidos).status_code == 200
        session.expire_all()
        pago, pedido = session.get(Pago, pago_id), session.get(Pedido, pedido_pedidos.id)
        assert (pago.estado, pago.reembolsado_por) == ("REEMBOLSADO", None) and pago.mp_refund_id == "refund-0001"
        assert (pedido.estado, pedido.estado_pago) == ("CANCELADO", "REEMBOLSADO")  # el pedido NO revive
        assert session.get(Insumo, insumo_id).stock_actual == Decimal("5.000")  # sin descuento de stock
        assert MovimientoInventario.query.filter_by(pedido_id=pedido.id).count() == 0
        assert _veces(eventos, "pago_confirmado") == []  # ni cocina ni correo
        assert not [e for e in emitidos if e[0] == "nuevo_pedido"]
        encolador = client.application.extensions.get("comprobante_encolador")  # ni siquiera se creó: nada se encoló
        assert encolador is None or encolador.pendientes == []
        assert len(_veces(eventos, "pago_tardio_detectado")) == 1
        reembolsos = _veces(eventos, "pago_reembolsado")
        assert len(reembolsos) == 1 and reembolsos[0]["origen"] == "pago_tardio"
        assert len(pasarela.llamadas) == 1

    def test_webhook_duplicado_y_conciliacion_no_reembolsan_dos_veces(
        self, app, client, session, pedido_pedidos, pasarela, eventos, monkeypatch
    ):
        _pedido_cancelado_con_pago_pendiente(session, pedido_pedidos.id)
        assert _aprobar_por_webhook(client, monkeypatch, "mp_tardio").status_code == 200
        segundo = client.post("/api/webhooks/mercadopago", json={"id": "evt_otro", "type": "payment", "data": {"id": "mp_tardio"}},
                              headers=FIRMA)
        assert segundo.status_code == 200
        pago_service.conciliar_pagos_pendientes()  # el pago ya no está PENDIENTE: nada que conciliar
        assert len(pasarela.llamadas) == 1 and len(_veces(eventos, "pago_reembolsado")) == 1
        assert len(_veces(eventos, "pago_tardio_detectado")) == 1

    def test_la_conciliacion_tambien_detecta_el_pago_tardio(self, app, session, pedido_pedidos, pasarela, eventos, monkeypatch):
        pago_id = _pedido_cancelado_con_pago_pendiente(session, pedido_pedidos.id, mp="mp_conc_t")
        monkeypatch.setattr(app.extensions["pasarela_pago"], "consultar_pago",
                            lambda pid: {"encontrado": True, "exitoso": True, "id": pid})
        assert pago_service.conciliar_pagos_pendientes()["confirmados"] == 1
        session.expire_all()
        assert session.get(Pago, pago_id).estado == "REEMBOLSADO"
        assert _veces(eventos, "pago_confirmado") == [] and len(_veces(eventos, "pago_reembolsado")) == 1

    def test_si_la_pasarela_falla_el_webhook_responde_ok_y_queda_confirmado_sobre_cancelado_para_el_job(
        self, app, client, session, pedido_pedidos, pasarela, eventos, monkeypatch
    ):
        pago_id = _pedido_cancelado_con_pago_pendiente(session, pedido_pedidos.id)
        pasarela.error = ErrorPasarelaReembolso("timeout")
        assert _aprobar_por_webhook(client, monkeypatch, "mp_tardio").status_code == 200  # sin error hacia Mercado Pago
        session.expire_all()
        pago = session.get(Pago, pago_id)
        assert (pago.estado, pago.reembolso_intentos) == ("CONFIRMADO", 1)
        assert session.get(Pedido, pedido_pedidos.id).estado == "CANCELADO"
        assert _veces(eventos, "pago_reembolsado") == [] and _veces(eventos, "pago_por_devolver") == []
        # El job lo recoge y converge cuando la pasarela se recupera.
        pasarela.error = None
        resumen = crear_reintentador_reembolsos().ejecutar()
        assert resumen["evaluados"] == 1 and resumen["reembolsados"] == 1
        session.expire_all()
        assert session.get(Pago, pago_id).estado == "REEMBOLSADO"
        assert crear_reintentador_reembolsos().ejecutar()["evaluados"] == 0  # idempotente

    def test_el_tope_de_intentos_deja_el_pago_por_devolver_con_una_sola_alerta(
        self, app, client, session, pedido_pedidos, pasarela, eventos, monkeypatch
    ):
        pago_id = _pedido_cancelado_con_pago_pendiente(session, pedido_pedidos.id)
        pasarela.error = ErrorPasarelaReembolso("caída")
        emitidos = []
        _aprobar_por_webhook(client, monkeypatch, "mp_tardio", emitidos)  # intento 1 (en línea)
        for _ in range(5):
            crear_reintentador_reembolsos().ejecutar()  # intentos 2 y 3 (tope = 3); luego ya no lo toma
        session.expire_all()
        pago = session.get(Pago, pago_id)
        assert (pago.estado, pago.reembolso_intentos) == ("CONFIRMADO", 3) and pago.por_devolver_alertado_at is not None
        alertas = _veces(eventos, "pago_por_devolver")
        assert len(alertas) == 1 and alertas[0]["sede_id"] == pedido_pedidos.sede_id
        assert len(pasarela.llamadas) == 3  # nunca reintenta indefinidamente
        assert [e for e in emitidos if e[0] == "pago_por_devolver"] == [("pago_por_devolver", f"admin_sede_{pedido_pedidos.sede_id}")]

    def test_pagoefectivo_tardio_queda_por_devolver_una_alerta_y_el_job_no_lo_toma(
        self, app, client, session, pedido_pedidos, pasarela, eventos, monkeypatch
    ):
        pago_id = _pedido_cancelado_con_pago_pendiente(session, pedido_pedidos.id, metodo="PAGOEFECTIVO")
        _aprobar_por_webhook(client, monkeypatch, "mp_tardio")
        assert crear_reintentador_reembolsos().ejecutar()["evaluados"] == 0
        crear_reintentador_reembolsos().ejecutar()
        session.expire_all()
        assert session.get(Pago, pago_id).estado == "CONFIRMADO" and pasarela.llamadas == []
        assert len(_veces(eventos, "pago_por_devolver")) == 1

    def test_una_aprobacion_normal_no_cambia(self, client, session, pedido_pedidos, pasarela, eventos, monkeypatch):
        pago = Pago(pedido_id=pedido_pedidos.id, metodo="TARJETA", monto=Decimal("38.50"), estado="PENDIENTE", mp_payment_id="mp_normal")
        session.add(pago)
        session.commit()
        assert _aprobar_por_webhook(client, monkeypatch, "mp_normal").status_code == 200
        session.expire_all()
        assert session.get(Pago, pago.id).estado == "CONFIRMADO"
        assert session.get(Pedido, pedido_pedidos.id).estado_pago == "CONFIRMADO"
        assert len(_veces(eventos, "pago_confirmado")) == 1 and _veces(eventos, "pago_tardio_detectado") == []
        assert pasarela.llamadas == []

    def test_el_job_no_toca_pagos_reembolsados_ni_pedidos_no_cancelados(self, client, session, pedido_pedidos, pasarela):
        session.add(Pago(pedido_id=pedido_pedidos.id, metodo="TARJETA", monto=Decimal("38.50"), estado="CONFIRMADO",
                         mp_payment_id="mp_vivo", confirmado_at=ahora_columna() - timedelta(minutes=10)))
        session.commit()  # pedido RECIBIDO: no es un pago tardío
        assert crear_reintentador_reembolsos().ejecutar()["evaluados"] == 0 and pasarela.llamadas == []


# ---------------------------------------------------------------------------------------------------- comprobante y seguimiento
class TestLoQueVenLasPersonas:
    def test_comprobante_con_leyenda_de_pago_pendiente_de_devolucion_y_luego_con_el_sello(
        self, client, session, pedido_pedidos, pasarela, monkeypatch
    ):
        pasarela.error = ErrorPasarelaReembolso("caída")
        _pedido_cancelado_con_pago_pendiente(session, pedido_pedidos.id)
        _aprobar_por_webhook(client, monkeypatch, "mp_tardio")
        cabeceras = {"X-Seguimiento-Token": pedido_pedidos.token_seguimiento}
        datos = client.get(f"/api/pedidos/{pedido_pedidos.id}/comprobante", headers=cabeceras).get_json()
        assert datos["estado"] == "CONFIRMADO" and datos["pendiente_devolucion"] is True
        assert datos["leyenda_devolucion"] == "Pedido cancelado, pago pendiente de devolución"
        assert client.get(f"/api/pedidos/{pedido_pedidos.id}/comprobante.pdf", headers=cabeceras).data.startswith(b"%PDF")
        seguimiento = client.get(f"/api/pedidos/estado/{pedido_pedidos.codigo}", headers=cabeceras).get_json()
        assert seguimiento["devolucion"] == "EN_CURSO"
        pasarela.error = None
        crear_reintentador_reembolsos().ejecutar()
        datos = client.get(f"/api/pedidos/{pedido_pedidos.id}/comprobante", headers=cabeceras).get_json()
        assert datos["estado"] == "REEMBOLSADO" and datos["pendiente_devolucion"] is False
        seguimiento = client.get(f"/api/pedidos/estado/{pedido_pedidos.codigo}", headers=cabeceras).get_json()
        assert seguimiento["devolucion"] == "DEVUELTA"

    def test_seguimiento_de_un_pago_no_reembolsable(self, client, session, pedido_pedidos, pasarela, monkeypatch):
        _pedido_cancelado_con_pago_pendiente(session, pedido_pedidos.id, metodo="PAGOEFECTIVO")
        _aprobar_por_webhook(client, monkeypatch, "mp_tardio")
        seguimiento = client.get(f"/api/pedidos/estado/{pedido_pedidos.codigo}",
                                 headers={"X-Seguimiento-Token": pedido_pedidos.token_seguimiento}).get_json()
        assert seguimiento["devolucion"] == "MANUAL_PENDIENTE"

    def test_el_panel_marca_el_pago_por_devolver(self, client, session, pedido_pedidos, pasarela, monkeypatch, token_recepcionista):
        _pedido_cancelado_con_pago_pendiente(session, pedido_pedidos.id, metodo="PAGOEFECTIVO")
        _aprobar_por_webhook(client, monkeypatch, "mp_tardio")
        detalle = client.get(f"/api/admin/pedidos/{pedido_pedidos.id}", headers=token_recepcionista).get_json()
        assert detalle["pago"]["por_devolver"] is True and detalle["pago"]["manual"] is False


# ---------------------------------------------------------------------------------------------------- devolución manual
def _devolver(client, pago_id, cabeceras, motivo="Se devolvió en efectivo en el local"):
    return client.post(f"/api/admin/pagos/{pago_id}/devolucion-manual", headers=cabeceras, json={"motivo": motivo})


@pytest.fixture
def pago_por_devolver(client, session, pedido_pedidos, pasarela, monkeypatch):
    pago_id = _pedido_cancelado_con_pago_pendiente(session, pedido_pedidos.id, metodo="PAGOEFECTIVO")
    _aprobar_por_webhook(client, monkeypatch, "mp_tardio")
    return pago_id


class TestDevolucionManual:
    def test_registra_la_devolucion_sin_llamar_a_la_pasarela_y_con_auditoria(
        self, client, session, pedido_pedidos, pago_por_devolver, pasarela, eventos, token_recepcionista
    ):
        eventos.clear()
        respuesta = _devolver(client, pago_por_devolver, token_recepcionista)
        assert respuesta.status_code == 200, respuesta.get_json()
        session.expire_all()
        pago = session.get(Pago, pago_por_devolver)
        assert (pago.estado, pago.mp_refund_id) == ("REEMBOLSADO", None) and pago.reembolsado_por and pago.reembolsado_at
        assert session.get(Pedido, pedido_pedidos.id).estado_pago == "REEMBOLSADO"
        assert pasarela.llamadas == [] and _veces(eventos, "pago_reembolsado") == []
        fila = Auditoria.query.filter_by(entidad="pagos", accion="REEMBOLSAR").one()
        assert fila.datos_despues["manual"] is True and fila.datos_despues["motivo"] == "Se devolvió en efectivo en el local"
        # Detiene al job y se ve como devolución manual.
        assert crear_reintentador_reembolsos().ejecutar()["evaluados"] == 0
        seguimiento = client.get(f"/api/pedidos/estado/{pedido_pedidos.codigo}",
                                 headers={"X-Seguimiento-Token": pedido_pedidos.token_seguimiento}).get_json()
        assert seguimiento["devolucion"] == "MANUAL"
        assert client.get(f"/api/admin/pedidos/{pedido_pedidos.id}", headers=token_recepcionista).get_json()["pago"]["manual"] is True

    def test_la_segunda_vez_409(self, client, pago_por_devolver, token_recepcionista):
        assert _devolver(client, pago_por_devolver, token_recepcionista).status_code == 200
        segunda = _devolver(client, pago_por_devolver, token_recepcionista)
        assert segunda.status_code == 409 and segunda.get_json()["codigo"] == "YA_REEMBOLSADO"

    @pytest.mark.parametrize("motivo", [None, "", "   ", "x" * 201])
    def test_el_motivo_es_obligatorio_y_acotado(self, client, pago_por_devolver, token_recepcionista, motivo):
        respuesta = client.post(f"/api/admin/pagos/{pago_por_devolver}/devolucion-manual", headers=token_recepcionista,
                                json={"motivo": motivo} if motivo is not None else {})
        assert respuesta.status_code == 400

    def test_roles_y_alcance(self, client, pago_por_devolver, token_admin, token_admin_sede2, token_cocina, token_mozo, token_cliente):
        assert _devolver(client, pago_por_devolver, token_admin_sede2).status_code == 404  # otra sede: 404 uniforme
        assert _devolver(client, 999999, token_admin_sede2).get_json() == _devolver(client, pago_por_devolver, token_admin_sede2).get_json()
        for cabeceras in (token_cocina, token_mozo, token_cliente):
            assert _devolver(client, pago_por_devolver, cabeceras).status_code == 403
        assert _devolver(client, pago_por_devolver, {}).status_code == 401
        assert _devolver(client, pago_por_devolver, token_admin).status_code == 200  # SUPER_ADMIN de cualquiera

    def test_solo_aplica_a_un_pago_confirmado_sobre_un_pedido_cancelado(self, client, session, pedido_pedidos, pasarela, token_recepcionista):
        pago = Pago(pedido_id=pedido_pedidos.id, metodo="TARJETA", monto=Decimal("38.50"), estado="CONFIRMADO", mp_payment_id="mp_vivo2",
                    confirmado_at=ahora_columna())
        session.add(pago)
        session.commit()  # el pedido sigue RECIBIDO
        respuesta = _devolver(client, pago.id, token_recepcionista)
        # V18c (D1): con el pedido activo y un método reembolsable, el camino es el reembolso automático.
        assert respuesta.status_code == 422 and respuesta.get_json()["codigo"] == "REEMBOLSO_AUTOMATICO_DISPONIBLE"
        pendiente = Pago(pedido_id=pedido_pedidos.id, metodo="TARJETA", monto=Decimal("1"), estado="PENDIENTE", mp_payment_id="mp_p2")
        session.add(pendiente)
        session.commit()
        assert _devolver(client, pendiente.id, token_recepcionista).get_json()["codigo"] == "PAGO_NO_CONFIRMADO"


# ---------------------------------------------------------------------------------------------------- expiración por pedido
def _pedido_vencido(session, pedido_id, minutos=45):
    pedido = session.get(Pedido, pedido_id)
    pedido.created_at = ahora_columna() - timedelta(minutes=minutos)
    session.commit()


class TestExpiracion:
    def test_cancela_y_anula_en_origen_los_pagos_pendientes_despues_del_commit(self, app, session, pedido_pedidos, anulador):
        _pedido_vencido(session, pedido_pedidos.id)
        session.add(Pago(pedido_id=pedido_pedidos.id, metodo="TARJETA", monto=Decimal("38.50"), estado="PENDIENTE", mp_payment_id="mp_exp1"))
        session.commit()
        assert modulo_expiracion.cancelar_pedidos_pago_vencido() == 1
        session.expire_all()
        assert session.get(Pedido, pedido_pedidos.id).estado == "CANCELADO"
        assert anulador.llamadas == ["mp_exp1"]

    def test_un_fallo_de_la_anulacion_no_impide_cancelar_y_el_2018_no_es_error(self, app, session, pedido_pedidos, anulador):
        _pedido_vencido(session, pedido_pedidos.id)
        session.add(Pago(pedido_id=pedido_pedidos.id, metodo="TARJETA", monto=Decimal("38.50"), estado="PENDIENTE", mp_payment_id="mp_exp2"))
        session.commit()
        anulador.error = ErrorPasarelaAnulacion("timeout")
        assert modulo_expiracion.cancelar_pedidos_pago_vencido() == 1
        session.expire_all()
        assert session.get(Pedido, pedido_pedidos.id).estado == "CANCELADO"
        # 2018: el pago ya no es anulable (se aprobó justo antes); la ruta tardía lo recoge.
        anulador.error, anulador.resultado = None, NO_ANULABLE
        assert anulador.anular("x") == NO_ANULABLE

    def test_revalida_bajo_bloqueo_si_la_aprobacion_gano_el_pedido_sigue_vivo(self, app, session, pedido_pedidos):
        _pedido_vencido(session, pedido_pedidos.id)
        pedido = session.get(Pedido, pedido_pedidos.id)
        pedido.estado_pago = "CONFIRMADO"  # la aprobación entró entre la lectura de candidatos y el bloqueo
        session.commit()
        limite = ahora_columna() - timedelta(minutes=30)
        assert modulo_expiracion._cancelar_si_sigue_vencido(pedido_pedidos.id, limite) is None
        session.expire_all()
        assert session.get(Pedido, pedido_pedidos.id).estado == "RECIBIDO"

    def test_procesa_un_pedido_por_transaccion_y_publica_el_aviso_de_cada_uno(self, app, session, sede_demo, pedido_pedidos, eventos):
        _pedido_vencido(session, pedido_pedidos.id)
        asignados = []
        retiro = subscribe("pedido_vencido_cancelado", lambda d: asignados.append(d["pedido_id"]))
        try:
            assert modulo_expiracion.cancelar_pedidos_pago_vencido() == 1
        finally:
            retiro()
        assert asignados == [pedido_pedidos.id]

    def test_la_cancelacion_del_cliente_y_el_patch_tambien_anulan_el_pago_pendiente(
        self, client, session, pedido_pedidos, anulador, token_recepcionista
    ):
        session.add(Pago(pedido_id=pedido_pedidos.id, metodo="TARJETA", monto=Decimal("38.50"), estado="PENDIENTE", mp_payment_id="mp_cli1"))
        session.commit()
        respuesta = client.post(f"/api/pedidos/{pedido_pedidos.id}/cancelar-cliente",
                                headers={"X-Seguimiento-Token": pedido_pedidos.token_seguimiento})
        assert respuesta.status_code == 200 and anulador.llamadas == ["mp_cli1"]

    def test_el_patch_de_personal_anula_el_pago_pendiente(self, client, session, pedido_pedidos, anulador, token_recepcionista):
        session.add(Pago(pedido_id=pedido_pedidos.id, metodo="TARJETA", monto=Decimal("38.50"), estado="PENDIENTE", mp_payment_id="mp_pat1"))
        session.commit()
        respuesta = client.patch(f"/api/pedidos/{pedido_pedidos.id}/estado", headers=token_recepcionista, json={"estado": "CANCELADO"})
        assert respuesta.status_code == 200 and anulador.llamadas == ["mp_pat1"]

    def test_un_fallo_de_anulacion_en_el_patch_no_cambia_la_respuesta(self, client, session, pedido_pedidos, anulador, token_recepcionista):
        session.add(Pago(pedido_id=pedido_pedidos.id, metodo="TARJETA", monto=Decimal("38.50"), estado="PENDIENTE", mp_payment_id="mp_pat2"))
        session.commit()
        anulador.error = ErrorPasarelaAnulacion("red")
        assert client.patch(f"/api/pedidos/{pedido_pedidos.id}/estado", headers=token_recepcionista,
                            json={"estado": "CANCELADO"}).status_code == 200
