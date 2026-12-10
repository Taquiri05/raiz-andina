"""Cancelación del cliente con reembolso automático (HU-24 CA2, RF-PED-10)."""
from decimal import Decimal

from app.models.auditoria import Auditoria
from app.models.insumo import Insumo
from app.models.movimiento_inventario import MovimientoInventario
from app.models.pago import Pago
from app.models.pedido import Pedido
from app.modules.pagos.application.reembolso import ErrorPasarelaReembolso
from app.models.fidelizacion import Cupon

from tests.integration.test_reembolso import (  # noqa: F401 - los fixtures se importan para usarlos aquí
    _con_cupon,
    _con_receta,
    _estado_pedido,
    _pago_confirmado,
    _veces,
    anulaciones,
    eventos,
    pasarela,
)


# ------------------------------------------------------------------------------------------------ cancelación del cliente
def _cancelar(client, pedido_id, cabeceras):
    return client.post(f"/api/pedidos/{pedido_id}/cancelar-cliente", headers=cabeceras)


class TestCancelacionDelCliente:
    def test_con_pago_online_reembolsa_y_cancela_una_sola_vez(
        self, client, session, pedido_pedidos_cliente, usuario_cliente, platillo_visible, pasarela, eventos, token_cliente
    ):
        pedido_id = pedido_pedidos_cliente.id
        insumo_id = _con_receta(session, platillo_visible.id, pedido_pedidos_cliente.sede_id)
        cupon_id = _con_cupon(session, pedido_id, usuario_cliente.id)
        pago_id = _pago_confirmado(session, pedido_id)
        eventos.clear()

        respuesta = _cancelar(client, pedido_id, token_cliente)
        assert respuesta.status_code == 200 and respuesta.get_json()["reembolsado"] is True
        session.expire_all()
        pago, pedido = session.get(Pago, pago_id), session.get(Pedido, pedido_id)
        assert (pago.estado, pago.reembolsado_por) == ("REEMBOLSADO", None)  # sin usuario administrador
        assert (pedido.estado, pedido.estado_pago) == ("CANCELADO", "REEMBOLSADO")
        assert session.get(Insumo, insumo_id).stock_actual == Decimal("5.000")
        assert MovimientoInventario.query.filter_by(pedido_id=pedido_id, tipo="REVERSION").count() == 1
        assert session.get(Cupon, cupon_id).estado == "DISPONIBLE"
        assert _veces(eventos, "pago_reembolsado")[0]["origen"] == "cancelacion_cliente"
        assert len(_veces(eventos, "pago_reembolsado")) == 1
        assert Auditoria.query.filter_by(accion="REEMBOLSAR").count() == 0  # RN-16: solo acciones A3/A4
        # Repetir no reembolsa ni cancela otra vez.
        segunda = _cancelar(client, pedido_id, token_cliente)
        assert segunda.status_code == 422 and len(pasarela.llamadas) == 1

    def test_el_invitado_con_su_token_puede_cancelar(self, client, session, pedido_pedidos, pasarela):
        _pago_confirmado(session, pedido_pedidos.id)
        respuesta = _cancelar(client, pedido_pedidos.id, {"X-Seguimiento-Token": pedido_pedidos.token_seguimiento})
        assert respuesta.status_code == 200 and respuesta.get_json()["reembolsado"] is True

    def test_ajeno_inexistente_sin_token_y_staff_reciben_el_mismo_404(
        self, client, session, pedido_pedidos, pedido_pedidos_cliente, pasarela, token_cliente2, token_recepcionista
    ):
        _pago_confirmado(session, pedido_pedidos_cliente.id)
        cuerpos = [
            _cancelar(client, pedido_pedidos_cliente.id, token_cliente2),
            _cancelar(client, pedido_pedidos.id, {"X-Seguimiento-Token": "invalido"}),
            _cancelar(client, pedido_pedidos.id, {}),
            _cancelar(client, 999999, {}),
            _cancelar(client, pedido_pedidos_cliente.id, token_recepcionista),  # el personal usa el reembolso del admin
        ]
        assert all(r.status_code == 404 for r in cuerpos)
        assert all(r.get_json() == cuerpos[0].get_json() for r in cuerpos) and pasarela.llamadas == []

    def test_sin_pago_o_con_pago_pendiente_cancela_como_hoy_sin_reembolso(
        self, client, session, pedido_pedidos, pasarela, eventos, anulaciones
    ):
        pendiente = Pago(pedido_id=pedido_pedidos.id, metodo="TARJETA", monto=Decimal("38.50"), estado="PENDIENTE",
                         mp_payment_id="mp_pend_c")
        session.add(pendiente)
        session.commit()
        respuesta = _cancelar(client, pedido_pedidos.id, {"X-Seguimiento-Token": pedido_pedidos.token_seguimiento})
        assert respuesta.status_code == 200 and respuesta.get_json()["reembolsado"] is False
        session.expire_all()
        assert session.get(Pedido, pedido_pedidos.id).estado == "CANCELADO"
        assert session.get(Pago, pendiente.id).estado == "PENDIENTE" and pasarela.llamadas == []
        assert anulaciones == ["mp_pend_c"]
        assert len(_veces(eventos, "pedido_estado_cambiado")) == 1 and _veces(eventos, "pago_reembolsado") == []

    def test_metodo_no_reembolsable_no_cancela_y_pide_contactar_al_restaurante(
        self, client, session, pedido_pedidos, pasarela
    ):
        pago_id = _pago_confirmado(session, pedido_pedidos.id, mp="mp_pe2", metodo="PAGOEFECTIVO")
        respuesta = _cancelar(client, pedido_pedidos.id, {"X-Seguimiento-Token": pedido_pedidos.token_seguimiento})
        assert respuesta.status_code == 422 and respuesta.get_json()["codigo"] == "METODO_NO_REEMBOLSABLE"
        assert "Contacta al restaurante" in respuesta.get_json()["error"]
        session.expire_all()
        assert session.get(Pedido, pedido_pedidos.id).estado == "RECIBIDO"
        assert session.get(Pago, pago_id).estado == "CONFIRMADO" and pasarela.llamadas == []

    def test_error_de_la_pasarela_502_no_cancela(self, client, session, pedido_pedidos, pasarela):
        pago_id = _pago_confirmado(session, pedido_pedidos.id)
        pasarela.error = ErrorPasarelaReembolso("timeout")
        respuesta = _cancelar(client, pedido_pedidos.id, {"X-Seguimiento-Token": pedido_pedidos.token_seguimiento})
        assert respuesta.status_code == 502 and respuesta.get_json()["codigo"] == "ERROR_PASARELA"
        assert "no se canceló" in respuesta.get_json()["error"]
        session.expire_all()
        assert session.get(Pedido, pedido_pedidos.id).estado == "RECIBIDO" and session.get(Pago, pago_id).estado == "CONFIRMADO"

    def test_en_preparacion_se_rechaza_como_hoy_sin_reembolsar(self, client, session, pedido_pedidos, pasarela):
        _pago_confirmado(session, pedido_pedidos.id)
        _estado_pedido(session, pedido_pedidos.id, "EN_PREPARACION")
        respuesta = _cancelar(client, pedido_pedidos.id, {"X-Seguimiento-Token": pedido_pedidos.token_seguimiento})
        assert respuesta.status_code == 422
        assert respuesta.get_json()["error"] == "Solo se puede cancelar un pedido en estado 'RECIBIDO'."
        assert pasarela.llamadas == []

    def test_un_pedido_en_mesa_queda_intacto(self, client, session, pedido_pedidos, mesa_familiar, pasarela):
        pedido = session.get(Pedido, pedido_pedidos.id)
        pedido.modalidad, pedido.mesa_id = "EN_MESA", mesa_familiar.id
        session.commit()
        respuesta = _cancelar(client, pedido_pedidos.id, {"X-Seguimiento-Token": pedido_pedidos.token_seguimiento})
        assert respuesta.status_code == 404 and pasarela.llamadas == []
        session.expire_all()
        assert session.get(Pedido, pedido_pedidos.id).estado == "RECIBIDO"

    def test_la_ruta_del_mozo_no_cambia(self, client, token_mozo, pedido_pedidos):
        # POST /api/pedidos/{id}/cancelar sigue siendo solo del Mozo (los demás roles reciben 403).
        assert client.post(f"/api/pedidos/{pedido_pedidos.id}/cancelar", headers={}).status_code == 401

    def test_con_un_pago_de_prueba_sin_venta_de_stock_la_reversion_es_un_no_op(
        self, client, session, pedido_pedidos, platillo_visible, token_cliente
    ):
        # Los pagos de la ruta de desarrollo no descuentan stock: revertir no debe inventar inventario.
        from app.models.pago import Pago as _Pago

        insumo_id = _con_receta(session, platillo_visible.id, pedido_pedidos.sede_id)
        client.post(f"/api/dev/pedidos/{pedido_pedidos.id}/confirmar-pago")
        assert _Pago.query.filter_by(pedido_id=pedido_pedidos.id).one().mp_payment_id.startswith("dev-")
        respuesta = client.post(
            f"/api/pedidos/{pedido_pedidos.id}/cancelar-cliente",
            headers={"X-Seguimiento-Token": pedido_pedidos.token_seguimiento},
        )
        assert respuesta.status_code == 200 and respuesta.get_json()["reembolsado"] is True
        session.expire_all()
        assert MovimientoInventario.query.filter_by(pedido_id=pedido_pedidos.id, tipo="REVERSION").count() == 0
        assert session.get(Insumo, insumo_id).stock_actual == Decimal("5.000")  # sin stock fantasma
