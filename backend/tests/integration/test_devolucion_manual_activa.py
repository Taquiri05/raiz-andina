"""V18c: la devolución manual también cancela el pedido ACTIVO (métodos no reembolsables) y cubre ENTREGADO."""
import logging
from decimal import Decimal

import pytest

from app.models.auditoria import Auditoria
from app.models.fidelizacion import CuentaFidelizacion, Cupon, MovimientoPuntos
from app.models.insumo import Insumo
from app.models.movimiento_inventario import MovimientoInventario
from app.models.pago import Pago
from app.models.pedido import Pedido
from app.modules.pagos.reembolso_bootstrap import crear_reintentador_reembolsos

from tests.integration.test_reembolso import (  # noqa: F401 - fixtures importados
    _con_cupon,
    _con_receta,
    _estado_pedido,
    _pago_confirmado,
    _veces,
    eventos,
    pasarela,
)

MOTIVO = "Devuelto en efectivo en el local"


def _devolver(client, pago_id, cabeceras, motivo=MOTIVO):
    return client.post(f"/api/admin/pagos/{pago_id}/devolucion-manual", headers=cabeceras,
                       json={"motivo": motivo} if motivo is not None else {})


def _efectivo(session, pedido_id):
    return _pago_confirmado(session, pedido_id, mp="mp_pe_c", metodo="PAGOEFECTIVO")


class TestPedidoRecibido:
    def test_cancela_revierte_stock_una_vez_devuelve_cupon_audita_y_no_llama_a_la_pasarela(
        self, client, session, pedido_pedidos_cliente, usuario_cliente, platillo_visible, pasarela, eventos,
        token_recepcionista, caplog
    ):
        pedido_id = pedido_pedidos_cliente.id
        insumo_id = _con_receta(session, platillo_visible.id, pedido_pedidos_cliente.sede_id)
        cupon_id = _con_cupon(session, pedido_id, usuario_cliente.id)
        pago_id = _efectivo(session, pedido_id)
        assert session.get(Insumo, insumo_id).stock_actual == Decimal("3.000")
        eventos.clear()
        with caplog.at_level(logging.DEBUG):
            respuesta = _devolver(client, pago_id, token_recepcionista)
        assert respuesta.status_code == 200, respuesta.get_json()
        cuerpo = respuesta.get_json()
        assert cuerpo["pedido_cancelado"] is True and cuerpo["pedido"]["estado"] == "CANCELADO"
        assert cuerpo["pago"]["estado"] == "REEMBOLSADO" and cuerpo["pago"]["manual"] is True
        session.expire_all()
        pago = session.get(Pago, pago_id)
        assert (pago.estado, pago.mp_refund_id) == ("REEMBOLSADO", None) and pago.reembolsado_por and pago.reembolsado_at
        pedido = session.get(Pedido, pedido_id)
        assert (pedido.estado, pedido.estado_pago) == ("CANCELADO", "REEMBOLSADO")
        assert MovimientoInventario.query.filter_by(pedido_id=pedido_id, tipo="REVERSION").count() == 1
        assert session.get(Insumo, insumo_id).stock_actual == Decimal("5.000")
        assert session.get(Cupon, cupon_id).estado == "DISPONIBLE"
        assert pasarela.llamadas == []
        assert _veces(eventos, "pago_reembolsado") == []  # D3
        assert [d["estado"] for d in _veces(eventos, "pedido_estado_cambiado")] == ["CANCELADO"]
        fila = Auditoria.query.filter_by(entidad="pagos", accion="REEMBOLSAR").one()
        assert fila.datos_despues["motivo"] == MOTIVO and fila.datos_despues["manual"] is True
        assert fila.datos_despues["estado_pedido_previo"] == "RECIBIDO" and fila.datos_despues["pedido_cancelado"] is True
        assert "mp_pe_c" not in str(fila.datos_despues) and "mp_pe_c" not in caplog.text

    def test_la_segunda_peticion_409_sin_segundo_efecto(
        self, client, session, pedido_pedidos, platillo_visible, pasarela, eventos, token_recepcionista
    ):
        insumo_id = _con_receta(session, platillo_visible.id, pedido_pedidos.sede_id)
        pago_id = _efectivo(session, pedido_pedidos.id)
        assert _devolver(client, pago_id, token_recepcionista).status_code == 200
        eventos.clear()
        segunda = _devolver(client, pago_id, token_recepcionista)
        assert segunda.status_code == 409 and segunda.get_json()["codigo"] == "YA_REEMBOLSADO"
        assert eventos == []
        session.expire_all()
        assert MovimientoInventario.query.filter_by(pedido_id=pedido_pedidos.id, tipo="REVERSION").count() == 1
        assert session.get(Insumo, insumo_id).stock_actual == Decimal("5.000")


@pytest.mark.parametrize("estado", ["EN_PREPARACION", "LISTO"])
class TestPedidoEnCocina:
    def test_cancela_sin_revertir_stock_devuelve_cupon_y_sale_de_cocina(
        self, client, session, pedido_pedidos_cliente, usuario_cliente, platillo_visible, pasarela, eventos,
        token_recepcionista, token_cocina, estado
    ):
        pedido_id = pedido_pedidos_cliente.id
        insumo_id = _con_receta(session, platillo_visible.id, pedido_pedidos_cliente.sede_id)
        cupon_id = _con_cupon(session, pedido_id, usuario_cliente.id)
        pago_id = _efectivo(session, pedido_id)
        _estado_pedido(session, pedido_id, estado)

        def ids():
            return [p["id"] for p in client.get("/api/cocina/pedidos", headers=token_cocina).get_json()]

        assert pedido_id in ids()
        eventos.clear()
        assert _devolver(client, pago_id, token_recepcionista).status_code == 200
        session.expire_all()
        assert session.get(Pedido, pedido_id).estado == "CANCELADO"
        assert MovimientoInventario.query.filter_by(pedido_id=pedido_id, tipo="REVERSION").count() == 0
        assert session.get(Insumo, insumo_id).stock_actual == Decimal("3.000")
        assert session.get(Cupon, cupon_id).estado == "DISPONIBLE"
        assert _veces(eventos, "pago_reembolsado") == [] and len(_veces(eventos, "pedido_estado_cambiado")) == 1
        assert pedido_id not in ids()  # desaparece del tablero de cocina
        # Cocina ya no puede avanzarlo: transición inválida, sin pérdida de actualización.
        siguiente = "LISTO" if estado == "EN_PREPARACION" else "ENTREGADO"
        assert client.patch(f"/api/pedidos/{pedido_id}/estado", headers=token_cocina,
                            json={"estado": siguiente}).status_code in (400, 403)
        session.expire_all()
        assert session.get(Pedido, pedido_id).estado == "CANCELADO"


class TestPedidoEntregado:
    def test_no_cambia_el_pedido_publica_pago_reembolsado_una_vez_y_revierte_los_puntos(
        self, client, session, pedido_pedidos_cliente, usuario_cliente, platillo_visible, pasarela, eventos,
        token_recepcionista, token_cocina
    ):
        pedido_id = pedido_pedidos_cliente.id
        insumo_id = _con_receta(session, platillo_visible.id, pedido_pedidos_cliente.sede_id)
        cupon_id = _con_cupon(session, pedido_id, usuario_cliente.id)
        pago_id = _efectivo(session, pedido_id)
        url = f"/api/pedidos/{pedido_id}/estado"
        for estado, token in (("EN_PREPARACION", token_cocina), ("LISTO", token_cocina), ("ENTREGADO", token_recepcionista)):
            assert client.patch(url, headers=token, json={"estado": estado}).status_code == 200
        session.expire_all()
        assert MovimientoPuntos.query.filter_by(tipo="GANADO").count() == 1
        stock = session.get(Insumo, insumo_id).stock_actual
        eventos.clear()
        respuesta = _devolver(client, pago_id, token_recepcionista)
        assert respuesta.status_code == 200, respuesta.get_json()
        assert respuesta.get_json()["pedido_cancelado"] is False
        session.expire_all()
        pedido = session.get(Pedido, pedido_id)
        assert (pedido.estado, pedido.estado_pago) == ("ENTREGADO", "REEMBOLSADO")
        assert session.get(Cupon, cupon_id).estado == "USADO" and session.get(Insumo, insumo_id).stock_actual == stock
        assert MovimientoInventario.query.filter_by(pedido_id=pedido_id, tipo="REVERSION").count() == 0
        assert pasarela.llamadas == []
        reembolsos = _veces(eventos, "pago_reembolsado")
        assert len(reembolsos) == 1 and reembolsos[0]["origen"] == "devolucion_manual" and reembolsos[0]["pedido_id"] == pedido_id
        assert _veces(eventos, "pedido_estado_cambiado") == []
        assert [m.tipo for m in MovimientoPuntos.query.order_by(MovimientoPuntos.id)] == ["GANADO", "REVERTIDO"]
        assert session.get(CuentaFidelizacion, usuario_cliente.id).saldo_puntos == 0
        assert Auditoria.query.filter_by(entidad="pagos", accion="REEMBOLSAR").one().datos_despues["pedido_cancelado"] is False
        assert _devolver(client, pago_id, token_recepcionista).status_code == 409

    def test_sin_puntos_acreditados_es_un_no_op(self, client, session, pedido_pedidos, pasarela, token_recepcionista):
        pago_id = _efectivo(session, pedido_pedidos.id)  # pedido de invitado: no acumula puntos
        _estado_pedido(session, pedido_pedidos.id, "ENTREGADO")
        assert _devolver(client, pago_id, token_recepcionista).status_code == 200
        assert MovimientoPuntos.query.count() == 0


class TestPedidoYaCancelado:
    def test_cualquier_metodo_online_sin_evento(self, client, session, pedido_pedidos, pasarela, eventos, token_recepcionista):
        pago_id = _pago_confirmado(session, pedido_pedidos.id)  # TARJETA: reembolso hecho por fuera
        _estado_pedido(session, pedido_pedidos.id, "CANCELADO")
        eventos.clear()
        respuesta = _devolver(client, pago_id, token_recepcionista)
        assert respuesta.status_code == 200 and respuesta.get_json()["pedido_cancelado"] is False
        assert eventos == [] and pasarela.llamadas == []


class TestReglasYErrores:
    @pytest.mark.parametrize("metodo,mp", [("TARJETA", "mp_t1"), ("YAPE", "mp_y1")])
    @pytest.mark.parametrize("estado", ["RECIBIDO", "ENTREGADO"])
    def test_metodo_reembolsable_sobre_pedido_activo_o_entregado_se_rechaza_sin_cambios(
        self, client, session, pedido_pedidos, pasarela, eventos, token_recepcionista, metodo, mp, estado
    ):
        pago_id = _pago_confirmado(session, pedido_pedidos.id, mp=mp, metodo=metodo)
        if estado != "RECIBIDO":
            _estado_pedido(session, pedido_pedidos.id, estado)
        eventos.clear()
        respuesta = _devolver(client, pago_id, token_recepcionista)
        assert respuesta.status_code == 422 and respuesta.get_json()["codigo"] == "REEMBOLSO_AUTOMATICO_DISPONIBLE"
        assert "usa Reembolsar" in respuesta.get_json()["error"]
        session.expire_all()
        assert session.get(Pago, pago_id).estado == "CONFIRMADO" and session.get(Pedido, pedido_pedidos.id).estado == estado
        assert eventos == [] and pasarela.llamadas == []

    @pytest.mark.parametrize("motivo", [None, "", "   ", "x" * 201])
    def test_motivo_obligatorio_y_sin_cambios(self, client, session, pedido_pedidos, pasarela, token_recepcionista, motivo):
        pago_id = _efectivo(session, pedido_pedidos.id)
        assert _devolver(client, pago_id, token_recepcionista, motivo).status_code == 400
        session.expire_all()
        assert session.get(Pedido, pedido_pedidos.id).estado == "RECIBIDO"

    def test_roles_y_alcance(self, client, session, pedido_pedidos, pasarela, token_admin, token_admin_sede2,
                             token_cocina, token_mozo, token_cliente):
        pago_id = _efectivo(session, pedido_pedidos.id)
        assert _devolver(client, pago_id, token_admin_sede2).status_code == 404
        for cabeceras in (token_cocina, token_mozo, token_cliente):
            assert _devolver(client, pago_id, cabeceras).status_code == 403
        assert _devolver(client, pago_id, {}).status_code == 401
        session.expire_all()
        assert session.get(Pedido, pedido_pedidos.id).estado == "RECIBIDO"
        assert _devolver(client, pago_id, token_admin).status_code == 200

    def test_pago_no_confirmado_se_rechaza(self, client, session, pedido_pedidos, token_recepcionista):
        pendiente = Pago(pedido_id=pedido_pedidos.id, metodo="PAGOEFECTIVO", monto=Decimal("1"), estado="PENDIENTE",
                         mp_payment_id="mp_pp")
        session.add(pendiente)
        session.commit()
        assert _devolver(client, pendiente.id, token_recepcionista).get_json()["codigo"] == "PAGO_NO_CONFIRMADO"


class TestLoQueVenLasPersonas:
    def test_el_job_no_lo_toma_y_el_seguimiento_y_el_panel_muestran_el_estado(
        self, client, session, pedido_pedidos, pasarela, token_recepcionista
    ):
        pago_id = _efectivo(session, pedido_pedidos.id)
        detalle = client.get(f"/api/admin/pedidos/{pedido_pedidos.id}", headers=token_recepcionista).get_json()["pago"]
        assert detalle["devolucion_manual_disponible"] is True and detalle["reembolsable"] is False
        assert _devolver(client, pago_id, token_recepcionista).status_code == 200
        assert crear_reintentador_reembolsos().ejecutar()["evaluados"] == 0
        seguimiento = client.get(f"/api/pedidos/estado/{pedido_pedidos.codigo}",
                                 headers={"X-Seguimiento-Token": pedido_pedidos.token_seguimiento}).get_json()
        assert (seguimiento["estado"], seguimiento["devolucion"]) == ("CANCELADO", "MANUAL")
        detalle = client.get(f"/api/admin/pedidos/{pedido_pedidos.id}", headers=token_recepcionista).get_json()["pago"]
        assert detalle["devolucion_manual_disponible"] is False and detalle["manual"] is True

    def test_el_detalle_no_ofrece_la_devolucion_manual_para_tarjeta_activa(
        self, client, session, pedido_pedidos, token_recepcionista
    ):
        _pago_confirmado(session, pedido_pedidos.id)
        detalle = client.get(f"/api/admin/pedidos/{pedido_pedidos.id}", headers=token_recepcionista).get_json()["pago"]
        assert detalle["devolucion_manual_disponible"] is False and detalle["reembolsable"] is True
