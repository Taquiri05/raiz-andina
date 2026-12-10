"""Reembolso de pagos (HU-30, RF-PAG-06) y cancelación del cliente con reembolso (HU-24 CA2)."""
from datetime import timedelta
from decimal import Decimal

import pytest

from app import sockets
from app.core.domain.tiempo import ahora_columna
from app.core.events import subscribe
from app.models.auditoria import Auditoria
from app.models.fidelizacion import CatalogoCupon, CuentaFidelizacion, Cupon, MovimientoPuntos
from app.models.insumo import Insumo
from app.models.movimiento_inventario import MovimientoInventario
from app.models.pago import Pago
from app.models.pedido import Pedido
from app.models.receta import Receta
from app.models.usuario import Usuario
from app.modules.pagos.application.anulacion import ANULADO
from app.modules.pagos.application.reembolso import ErrorPasarelaReembolso, RechazoPasarelaReembolso, ResultadoPasarela
from app.services import pago_service

FIRMA = {"x-signature": "ts=1704908010,v1=firma_de_prueba", "x-request-id": "req-1"}


# ------------------------------------------------------------------------------------------------ apoyos
class PasarelaFalsa:
    def __init__(self):
        self.llamadas = []
        self.error = None

    def reembolsar_total(self, mp_payment_id, monto, clave):
        self.llamadas.append((mp_payment_id, monto, clave))
        if self.error:
            raise self.error
        return ResultadoPasarela(f"refund-{len(self.llamadas):04d}", Decimal(str(monto)))


class SelectorFijo:
    def __init__(self, pasarela):
        self.pasarela = pasarela

    def para(self, mp_payment_id):
        return self.pasarela


@pytest.fixture
def pasarela(app):
    falsa = PasarelaFalsa()
    app.extensions["selector_reembolso"] = SelectorFijo(falsa)
    yield falsa
    app.extensions.pop("selector_reembolso", None)


@pytest.fixture
def anulaciones(app, monkeypatch):
    llamadas = []

    class AnulacionFalsa:
        def anular(self, mp_payment_id):
            llamadas.append(mp_payment_id)
            return ANULADO

    monkeypatch.setitem(app.extensions, "selector_anulacion", SelectorFijo(AnulacionFalsa()))
    return llamadas


@pytest.fixture
def eventos():
    recibidos = []
    nombres = ("pago_reembolsado", "pedido_estado_cambiado", "pago_confirmado")
    retiros = [subscribe(n, lambda d, n=n: recibidos.append((n, d))) for n in nombres]
    yield recibidos
    for retirar in retiros:
        retirar()


def _pago_confirmado(session, pedido_id, *, mp="mp_real_1", metodo="TARJETA"):
    """Un pago ONLINE confirmado por el mismo camino que el webhook (número de comprobante y stock incluidos)."""
    pago = Pago(pedido_id=pedido_id, metodo=metodo, monto=Decimal("38.50"), estado="PENDIENTE", mp_payment_id=mp)
    session.add(pago)
    session.commit()
    pago_id = pago.id
    pago_service._aplicar_estado_pago_verificado(mp, {"encontrado": True, "exitoso": True})
    session.expire_all()
    return pago_id


def _estado_pedido(session, pedido_id, estado):
    session.get(Pedido, pedido_id).estado = estado
    session.commit()


def _con_receta(session, producto_id, sede_id, stock="5", receta="2"):
    insumo = Insumo(sede_id=sede_id, nombre="Insumo reembolso", unidad="KG",
                    stock_actual=Decimal(stock), stock_minimo=Decimal("1"))
    session.add(insumo)
    session.flush()
    session.add(MovimientoInventario(insumo_id=insumo.id, tipo="ENTRADA", cantidad=Decimal(stock),
                                     stock_resultante=Decimal(stock), motivo="Stock inicial"))
    session.add(Receta(producto_id=producto_id, insumo_id=insumo.id, cantidad=Decimal(receta)))
    session.commit()
    return insumo.id


def _con_cupon(session, pedido_id, usuario_id):
    item = CatalogoCupon(nombre="S/ 10", puntos_requeridos=100, tipo_descuento="MONTO", valor=Decimal("10"),
                         monto_minimo_pedido=Decimal("30"), vigencia_dias=30, nivel_minimo="BRONCE", activo=True)
    session.add(item)
    session.flush()
    cupon = Cupon(codigo="CPREEMB001", catalogo_id=item.id, usuario_id=usuario_id, estado="USADO",
                  vence_at=ahora_columna() + timedelta(days=10))
    session.add(cupon)
    session.flush()
    session.get(Pedido, pedido_id).cupon_id = cupon.id
    session.commit()
    return cupon.id


def _reembolsar(client, pago_id, cabeceras, motivo=None):
    cuerpo = {"motivo": motivo} if motivo is not None else None
    return client.post(f"/api/admin/pagos/{pago_id}/reembolso", headers=cabeceras, json=cuerpo)


def _veces(eventos, nombre):
    return [d for n, d in eventos if n == nombre]


# ------------------------------------------------------------------------------------------------ autorización
class TestAutorizacion:
    def test_admin_de_la_sede_y_super_admin_pueden(self, client, session, pedido_pedidos, pasarela, token_recepcionista):
        pago_id = _pago_confirmado(session, pedido_pedidos.id)
        assert _reembolsar(client, pago_id, token_recepcionista).status_code == 200

    def test_super_admin_puede_con_cualquier_sede(self, client, session, pedido_pedidos_otra_sede, pasarela, token_admin):
        pago_id = _pago_confirmado(session, pedido_pedidos_otra_sede.id)
        assert _reembolsar(client, pago_id, token_admin).status_code == 200

    def test_pago_de_otra_sede_da_404_uniforme_y_no_toca_la_pasarela(
        self, client, session, pedido_pedidos, pasarela, token_admin_sede2
    ):
        pago_id = _pago_confirmado(session, pedido_pedidos.id)
        respuesta = _reembolsar(client, pago_id, token_admin_sede2)
        inexistente = _reembolsar(client, 999999, token_admin_sede2)
        assert respuesta.status_code == inexistente.status_code == 404
        assert respuesta.get_json() == inexistente.get_json() and pasarela.llamadas == []

    @pytest.mark.parametrize("token", ["token_cocina", "token_mozo", "token_cliente"])
    def test_otros_roles_reciben_403(self, client, session, pedido_pedidos, pasarela, request, token):
        pago_id = _pago_confirmado(session, pedido_pedidos.id)
        assert _reembolsar(client, pago_id, request.getfixturevalue(token)).status_code == 403
        assert pasarela.llamadas == []

    def test_sin_token_401(self, client, session, pedido_pedidos, pasarela):
        pago_id = _pago_confirmado(session, pedido_pedidos.id)
        assert _reembolsar(client, pago_id, {}).status_code == 401 and pasarela.llamadas == []

    def test_motivo_demasiado_largo_400(self, client, session, pedido_pedidos, pasarela, token_recepcionista):
        pago_id = _pago_confirmado(session, pedido_pedidos.id)
        respuesta = _reembolsar(client, pago_id, token_recepcionista, "x" * 201)
        assert respuesta.status_code == 400 and respuesta.get_json()["codigo"] == "MOTIVO_INVALIDO"


# ------------------------------------------------------------------------------------------------ efectos por estado
class TestEfectosPorEstado:
    def test_recibido_cancela_revierte_stock_devuelve_cupon_audita_y_comprobante(
        self, client, session, pedido_pedidos_cliente, usuario_cliente, platillo_visible, pasarela, eventos,
        token_recepcionista, token_cliente
    ):
        pedido_id = pedido_pedidos_cliente.id
        insumo_id = _con_receta(session, platillo_visible.id, pedido_pedidos_cliente.sede_id)
        cupon_id = _con_cupon(session, pedido_id, usuario_cliente.id)
        pago_id = _pago_confirmado(session, pedido_id)
        assert session.get(Insumo, insumo_id).stock_actual == Decimal("3.000")
        eventos.clear()

        respuesta = _reembolsar(client, pago_id, token_recepcionista, "Cliente se equivocó de sede")
        assert respuesta.status_code == 200, respuesta.get_json()
        cuerpo = respuesta.get_json()
        assert cuerpo["pago"]["estado"] == "REEMBOLSADO" and cuerpo["pedido"]["estado"] == "CANCELADO"
        assert cuerpo["pedido"]["estado_pago"] == "REEMBOLSADO" and cuerpo["origen"] == "admin"
        assert cuerpo["pago"]["reembolso_id"] == "***0001"  # enmascarado

        session.expire_all()
        pago, pedido = session.get(Pago, pago_id), session.get(Pedido, pedido_id)
        admin = Usuario.query.filter_by(email="recep@prueba.com").one()
        assert (pago.estado, pago.mp_refund_id, pago.reembolsado_por) == ("REEMBOLSADO", "refund-0001", admin.id)
        assert pago.reembolsado_at is not None
        assert (pedido.estado, pedido.estado_pago) == ("CANCELADO", "REEMBOLSADO")
        # Stock: exactamente una reversión y el inventario vuelve a 5.
        assert MovimientoInventario.query.filter_by(pedido_id=pedido_id, tipo="REVERSION").count() == 1
        assert session.get(Insumo, insumo_id).stock_actual == Decimal("5.000")
        # Cupón devuelto por el evento de cancelación.
        assert session.get(Cupon, cupon_id).estado == "DISPONIBLE"
        # Eventos: pago_reembolsado UNA vez, con origen, y pedido CANCELADO.
        reembolsos = _veces(eventos, "pago_reembolsado")
        assert len(reembolsos) == 1 and reembolsos[0]["origen"] == "admin" and reembolsos[0]["pedido_id"] == pedido_id
        assert [d["estado"] for d in _veces(eventos, "pedido_estado_cambiado")] == ["CANCELADO"]
        # Auditoría (entidad pagos, acción REEMBOLSAR) con usuario y detalle, sin el id real del reembolso.
        fila = Auditoria.query.filter_by(entidad="pagos", accion="REEMBOLSAR").one()
        assert fila.usuario_id == admin.id and fila.entidad_id == pago_id
        assert fila.datos_despues["motivo"] == "Cliente se equivocó de sede"
        assert fila.datos_despues["estado_pedido_previo"] == "RECIBIDO" and fila.datos_despues["reembolso_id"] == "***0001"
        assert "refund-0001" not in str(fila.datos_despues)
        # El comprobante del cliente muestra REEMBOLSADO con la fecha.
        comprobante = client.get(f"/api/pedidos/{pedido_id}/comprobante", headers=token_cliente).get_json()
        assert comprobante["estado"] == "REEMBOLSADO" and comprobante["fecha_reembolso"]

    @pytest.mark.parametrize("estado", ["EN_PREPARACION", "LISTO"])
    def test_en_preparacion_y_listo_se_cancelan_sin_revertir_stock_y_devuelven_el_cupon(
        self, client, session, pedido_pedidos_cliente, usuario_cliente, platillo_visible, pasarela, eventos,
        token_recepcionista, estado
    ):
        pedido_id = pedido_pedidos_cliente.id
        insumo_id = _con_receta(session, platillo_visible.id, pedido_pedidos_cliente.sede_id)
        cupon_id = _con_cupon(session, pedido_id, usuario_cliente.id)
        pago_id = _pago_confirmado(session, pedido_id)
        _estado_pedido(session, pedido_id, estado)

        assert _reembolsar(client, pago_id, token_recepcionista).status_code == 200
        session.expire_all()
        assert session.get(Pedido, pedido_id).estado == "CANCELADO"
        assert MovimientoInventario.query.filter_by(pedido_id=pedido_id, tipo="REVERSION").count() == 0
        assert session.get(Insumo, insumo_id).stock_actual == Decimal("3.000")  # lo ya preparado no vuelve
        assert session.get(Cupon, cupon_id).estado == "DISPONIBLE"
        assert len(_veces(eventos, "pago_reembolsado")) == 1

    def test_entregado_no_cambia_el_pedido_ni_devuelve_cupon_ni_stock_pero_revierte_puntos(
        self, client, session, pedido_pedidos_cliente, usuario_cliente, platillo_visible, token_cocina,
        token_recepcionista, eventos
    ):
        pedido_id = pedido_pedidos_cliente.id
        insumo_id = _con_receta(session, platillo_visible.id, pedido_pedidos_cliente.sede_id)
        cupon_id = _con_cupon(session, pedido_id, usuario_cliente.id)
        # Flujo real hasta ENTREGADO con el pago de la ruta de desarrollo (id «dev-», reembolso simulado).
        client.post(f"/api/dev/pedidos/{pedido_id}/confirmar-pago")
        url = f"/api/pedidos/{pedido_id}/estado"
        for estado, token in (("EN_PREPARACION", token_cocina), ("LISTO", token_cocina), ("ENTREGADO", token_recepcionista)):
            assert client.patch(url, headers=token, json={"estado": estado}).status_code == 200
        session.expire_all()
        pago = Pago.query.filter_by(pedido_id=pedido_id).one()
        assert MovimientoPuntos.query.filter_by(tipo="GANADO").count() == 1
        eventos.clear()

        respuesta = _reembolsar(client, pago.id, token_recepcionista, "Reclamo posterior")
        assert respuesta.status_code == 200, respuesta.get_json()
        session.expire_all()
        pedido = session.get(Pedido, pedido_id)
        assert (pedido.estado, pedido.estado_pago) == ("ENTREGADO", "REEMBOLSADO")
        assert session.get(Pago, pago.id).mp_refund_id.startswith("dev-refund-")
        assert session.get(Cupon, cupon_id).estado == "USADO"  # no se devuelve: el pedido no se canceló
        assert MovimientoInventario.query.filter_by(pedido_id=pedido_id, tipo="REVERSION").count() == 0
        assert session.get(Insumo, insumo_id).stock_actual == Decimal("5.000")  # nunca se descontó (pago dev)
        # Puntos: revertidos UNA vez.
        assert [m.tipo for m in MovimientoPuntos.query.order_by(MovimientoPuntos.id)] == ["GANADO", "REVERTIDO"]
        cuenta = session.get(CuentaFidelizacion, usuario_cliente.id)
        assert cuenta.saldo_puntos == 0
        assert _veces(eventos, "pedido_estado_cambiado") == [] and len(_veces(eventos, "pago_reembolsado")) == 1

    def test_pedido_ya_cancelado_con_pago_confirmado_reembolsa_sin_tocar_el_pedido(
        self, client, session, pedido_pedidos, pasarela, token_recepcionista, eventos
    ):
        pago_id = _pago_confirmado(session, pedido_pedidos.id)
        _estado_pedido(session, pedido_pedidos.id, "CANCELADO")
        eventos.clear()
        assert _reembolsar(client, pago_id, token_recepcionista).status_code == 200
        session.expire_all()
        pedido = session.get(Pedido, pedido_pedidos.id)
        assert (pedido.estado, pedido.estado_pago) == ("CANCELADO", "REEMBOLSADO")
        assert _veces(eventos, "pedido_estado_cambiado") == [] and len(_veces(eventos, "pago_reembolsado")) == 1

    def test_cocina_y_seguimiento_reaccionan_al_cancelar_desde_en_preparacion(
        self, client, session, pedido_pedidos, pasarela, token_cocina, token_recepcionista
    ):
        pago_id = _pago_confirmado(session, pedido_pedidos.id)
        _estado_pedido(session, pedido_pedidos.id, "EN_PREPARACION")
        ids = lambda: [p["id"] for p in client.get("/api/cocina/pedidos", headers=token_cocina).get_json()]
        assert pedido_pedidos.id in ids()
        assert _reembolsar(client, pago_id, token_recepcionista).status_code == 200
        assert pedido_pedidos.id not in ids()  # desaparece del tablero de cocina
        seguimiento = client.get(f"/api/pedidos/estado/{pedido_pedidos.codigo}",
                                 headers={"X-Seguimiento-Token": pedido_pedidos.token_seguimiento}).get_json()
        assert (seguimiento["estado"], seguimiento["estado_pago"]) == ("CANCELADO", "REEMBOLSADO")


# ------------------------------------------------------------------------------------------------ errores
class TestErrores:
    def test_segundo_reembolso_409_sin_segundo_evento_ni_segunda_llamada(
        self, client, session, pedido_pedidos, pasarela, token_recepcionista, eventos
    ):
        pago_id = _pago_confirmado(session, pedido_pedidos.id)
        assert _reembolsar(client, pago_id, token_recepcionista).status_code == 200
        segundo = _reembolsar(client, pago_id, token_recepcionista)
        assert segundo.status_code == 409 and segundo.get_json()["codigo"] == "YA_REEMBOLSADO"
        assert len(pasarela.llamadas) == 1 and len(_veces(eventos, "pago_reembolsado")) == 1

    def test_fallo_de_la_pasarela_502_sin_cambios_ni_evento_y_es_reintentable(
        self, client, session, pedido_pedidos, pasarela, token_recepcionista, eventos
    ):
        pago_id = _pago_confirmado(session, pedido_pedidos.id)
        eventos.clear()
        pasarela.error = ErrorPasarelaReembolso("timeout")
        respuesta = _reembolsar(client, pago_id, token_recepcionista)
        assert respuesta.status_code == 502 and respuesta.get_json()["codigo"] == "ERROR_PASARELA"
        session.expire_all()
        assert session.get(Pago, pago_id).estado == "CONFIRMADO" and session.get(Pedido, pedido_pedidos.id).estado == "RECIBIDO"
        assert session.get(Pedido, pedido_pedidos.id).estado_pago == "CONFIRMADO"
        assert eventos == [] and Auditoria.query.filter_by(accion="REEMBOLSAR").count() == 0
        pasarela.error = None  # la pasarela se recupera: el reintento funciona
        assert _reembolsar(client, pago_id, token_recepcionista).status_code == 200

    def test_rechazo_de_la_pasarela_422_sin_cambios(self, client, session, pedido_pedidos, pasarela, token_recepcionista, eventos):
        pago_id = _pago_confirmado(session, pedido_pedidos.id)
        eventos.clear()
        pasarela.error = RechazoPasarelaReembolso("no admite")
        respuesta = _reembolsar(client, pago_id, token_recepcionista)
        assert respuesta.status_code == 422 and respuesta.get_json()["codigo"] == "REEMBOLSO_RECHAZADO"
        session.expire_all()
        assert session.get(Pago, pago_id).estado == "CONFIRMADO" and eventos == []

    def test_metodo_no_reembolsable_y_pago_presencial_422(self, client, session, pedido_pedidos, pasarela, token_recepcionista):
        efectivo = _pago_confirmado(session, pedido_pedidos.id, mp="mp_pe1", metodo="PAGOEFECTIVO")
        presencial = Pago(pedido_id=pedido_pedidos.id, metodo="EFECTIVO", canal="PRESENCIAL", cuenta_id=1,
                          monto=Decimal("38.50"), estado="CONFIRMADO", confirmado_at=ahora_columna())
        session.add(presencial)
        session.commit()
        for pago_id in (efectivo, presencial.id):
            respuesta = _reembolsar(client, pago_id, token_recepcionista)
            assert respuesta.status_code == 422 and respuesta.get_json()["codigo"] == "METODO_NO_REEMBOLSABLE"
        assert pasarela.llamadas == []

    def test_pago_no_confirmado_409(self, client, session, pedido_pedidos, pasarela, token_recepcionista):
        pendiente = Pago(pedido_id=pedido_pedidos.id, metodo="TARJETA", monto=Decimal("38.50"), estado="PENDIENTE",
                         mp_payment_id="mp_pend")
        session.add(pendiente)
        session.commit()
        respuesta = _reembolsar(client, pendiente.id, token_recepcionista)
        assert respuesta.status_code == 409 and respuesta.get_json()["codigo"] == "PAGO_NO_CONFIRMADO"

    def test_con_configuracion_de_produccion_un_id_dev_es_un_error_y_ningun_adaptador_se_invoca(
        self, app, client, session, pedido_pedidos, token_recepcionista, monkeypatch
    ):
        client.post(f"/api/dev/pedidos/{pedido_pedidos.id}/confirmar-pago")
        pago = Pago.query.filter_by(pedido_id=pedido_pedidos.id).one()
        assert pago.mp_payment_id.startswith("dev-")
        llamadas = []
        from app.modules.pagos.infrastructure import reembolso_gateway as modulo

        monkeypatch.setattr(modulo.ReembolsoSimulado, "reembolsar_total", lambda *a, **k: llamadas.append("simulado"))
        monkeypatch.setattr(modulo.ReembolsoMercadoPago, "reembolsar_total", lambda *a, **k: llamadas.append("mp"))
        monkeypatch.setitem(app.config, "ENTORNO", "production")
        respuesta = _reembolsar(client, pago.id, token_recepcionista)
        assert respuesta.status_code == 409 and respuesta.get_json()["codigo"] == "PAGO_DE_PRUEBA_EN_PRODUCCION"
        assert llamadas == []
        session.expire_all()
        assert session.get(Pago, pago.id).estado == "CONFIRMADO"


# ------------------------------------------------------------------------------------------------ webhook (V2)
class TestWebhookTrasElReembolso:
    def test_un_aviso_tardio_no_devuelve_el_pago_a_confirmado_ni_publica_otro_evento(
        self, client, session, pedido_pedidos, pasarela, token_recepcionista, eventos, monkeypatch
    ):
        pago_id = _pago_confirmado(session, pedido_pedidos.id, mp="mp_wh_r")
        assert _reembolsar(client, pago_id, token_recepcionista).status_code == 200
        eventos.clear()
        gateway = client.application.extensions["pasarela_pago"]
        monkeypatch.setattr(gateway, "verificar_webhook", lambda **kw: True)
        # Peor caso: Mercado Pago todavía informa «approved» (p. ej. un reembolso parcial en su lado).
        monkeypatch.setattr(gateway, "consultar_pago",
                            lambda pid: {"encontrado": True, "exitoso": True, "id": pid, "codigo_error": None})
        monkeypatch.setattr(sockets.socketio, "emit", lambda *a, **k: None)
        respuesta = client.post("/api/webhooks/mercadopago",
                                json={"id": "evt_tardio", "type": "payment", "data": {"id": "mp_wh_r"}}, headers=FIRMA)
        assert respuesta.status_code == 200
        session.expire_all()
        assert session.get(Pago, pago_id).estado == "REEMBOLSADO"
        assert session.get(Pedido, pedido_pedidos.id).estado_pago == "REEMBOLSADO"
        assert _veces(eventos, "pago_confirmado") == []
