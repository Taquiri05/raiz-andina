"""V18b: PATCH /api/pedidos/{id}/estado a CANCELADO por el personal con un pago ONLINE confirmado = reembolso + cancelación."""
from decimal import Decimal

import pytest

from app.models.auditoria import Auditoria
from app.models.fidelizacion import Cupon
from app.models.insumo import Insumo
from app.models.movimiento_inventario import MovimientoInventario
from app.models.pago import Pago
from app.models.pedido import Pedido
from app.modules.pagos.application.reembolso import ErrorPasarelaReembolso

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


def _cancelar(client, pedido_id, cabeceras):
    return client.patch(f"/api/pedidos/{pedido_id}/estado", headers=cabeceras, json={"estado": "CANCELADO"})


class TestAdminCancelaUnPedidoPagado:
    def test_recibido_reembolsa_cancela_revierte_stock_una_vez_devuelve_cupon_y_audita(
        self, client, session, pedido_pedidos_cliente, usuario_cliente, platillo_visible, pasarela, eventos, token_recepcionista
    ):
        pedido_id = pedido_pedidos_cliente.id
        insumo_id = _con_receta(session, platillo_visible.id, pedido_pedidos_cliente.sede_id)
        cupon_id = _con_cupon(session, pedido_id, usuario_cliente.id)
        pago_id = _pago_confirmado(session, pedido_id)
        assert session.get(Insumo, insumo_id).stock_actual == Decimal("3.000")
        eventos.clear()

        respuesta = _cancelar(client, pedido_id, token_recepcionista)
        assert respuesta.status_code == 200, respuesta.get_json()
        cuerpo = respuesta.get_json()
        assert cuerpo["estado"] == "CANCELADO" and cuerpo["estado_pago"] == "REEMBOLSADO" and cuerpo["reembolsado"] is True
        session.expire_all()
        assert session.get(Pago, pago_id).estado == "REEMBOLSADO" and session.get(Pedido, pedido_id).estado == "CANCELADO"
        assert MovimientoInventario.query.filter_by(pedido_id=pedido_id, tipo="REVERSION").count() == 1
        assert session.get(Insumo, insumo_id).stock_actual == Decimal("5.000")
        assert session.get(Cupon, cupon_id).estado == "DISPONIBLE"
        assert len(_veces(eventos, "pago_reembolsado")) == 1 and len(pasarela.llamadas) == 1
        assert [d["estado"] for d in _veces(eventos, "pedido_estado_cambiado")] == ["CANCELADO"]
        fila = Auditoria.query.filter_by(entidad="pagos", accion="REEMBOLSAR").one()
        assert fila.datos_despues["motivo"] == "Cancelado por el personal" and fila.datos_despues["estado_pedido_previo"] == "RECIBIDO"
        # Repetir no reembolsa dos veces: el pedido ya está cancelado (transición inválida) y no hay más pagos confirmados.
        assert _cancelar(client, pedido_id, token_recepcionista).status_code == 400 and len(pasarela.llamadas) == 1

    def test_en_preparacion_reembolsa_y_cancela_sin_revertir_stock(
        self, client, session, pedido_pedidos, platillo_visible, pasarela, token_recepcionista
    ):
        insumo_id = _con_receta(session, platillo_visible.id, pedido_pedidos.sede_id)
        _pago_confirmado(session, pedido_pedidos.id)
        _estado_pedido(session, pedido_pedidos.id, "EN_PREPARACION")
        assert _cancelar(client, pedido_pedidos.id, token_recepcionista).status_code == 200
        session.expire_all()
        assert session.get(Pedido, pedido_pedidos.id).estado == "CANCELADO"
        assert MovimientoInventario.query.filter_by(pedido_id=pedido_pedidos.id, tipo="REVERSION").count() == 0
        assert session.get(Insumo, insumo_id).stock_actual == Decimal("3.000")

    def test_super_admin_puede_con_cualquier_sede(self, client, session, pedido_pedidos_otra_sede, pasarela, token_admin):
        _pago_confirmado(session, pedido_pedidos_otra_sede.id)
        assert _cancelar(client, pedido_pedidos_otra_sede.id, token_admin).status_code == 200

    def test_el_admin_de_otra_sede_y_el_mozo_no_pueden(
        self, client, session, pedido_pedidos, pasarela, token_admin_sede2, token_mozo
    ):
        _pago_confirmado(session, pedido_pedidos.id)
        assert _cancelar(client, pedido_pedidos.id, token_admin_sede2).status_code == 404
        assert _cancelar(client, pedido_pedidos.id, token_mozo).status_code == 403
        assert pasarela.llamadas == []


class TestCocina:
    def test_cocina_recibe_403_con_pago_confirmado_y_el_pedido_queda_intacto(
        self, client, session, pedido_pedidos, pasarela, token_cocina
    ):
        pago_id = _pago_confirmado(session, pedido_pedidos.id)
        respuesta = _cancelar(client, pedido_pedidos.id, token_cocina)
        assert respuesta.status_code == 403 and respuesta.get_json()["codigo"] == "PEDIDO_PAGADO_SOLO_ADMIN"
        assert "administrador" in respuesta.get_json()["error"]
        session.expire_all()
        assert session.get(Pedido, pedido_pedidos.id).estado == "RECIBIDO" and session.get(Pago, pago_id).estado == "CONFIRMADO"
        assert pasarela.llamadas == []

    def test_cocina_conserva_su_permiso_para_pedidos_sin_pago_confirmado(self, client, session, pedido_pedidos, token_cocina):
        assert _cancelar(client, pedido_pedidos.id, token_cocina).status_code == 200
        session.expire_all()
        assert session.get(Pedido, pedido_pedidos.id).estado == "CANCELADO"

    def test_cocina_tambien_puede_con_un_pago_pendiente(self, client, session, pedido_pedidos, token_cocina, anulaciones):
        session.add(Pago(pedido_id=pedido_pedidos.id, metodo="TARJETA", monto=Decimal("38.50"), estado="PENDIENTE", mp_payment_id="mp_pend_k"))
        session.commit()
        assert _cancelar(client, pedido_pedidos.id, token_cocina).status_code == 200
        assert anulaciones == ["mp_pend_k"]


class TestErrores:
    def test_metodo_no_reembolsable_422_con_el_pedido_intacto(self, client, session, pedido_pedidos, pasarela, token_recepcionista):
        pago_id = _pago_confirmado(session, pedido_pedidos.id, mp="mp_pe_p", metodo="PAGOEFECTIVO")
        respuesta = _cancelar(client, pedido_pedidos.id, token_recepcionista)
        assert respuesta.status_code == 422 and respuesta.get_json()["codigo"] == "METODO_NO_REEMBOLSABLE"
        assert "no se canceló" in respuesta.get_json()["error"]
        session.expire_all()
        assert session.get(Pedido, pedido_pedidos.id).estado == "RECIBIDO" and session.get(Pago, pago_id).estado == "CONFIRMADO"
        assert pasarela.llamadas == []

    def test_error_de_la_pasarela_502_sin_cambios_en_el_pedido(self, client, session, pedido_pedidos, pasarela, eventos, token_recepcionista):
        pago_id = _pago_confirmado(session, pedido_pedidos.id)
        eventos.clear()
        pasarela.error = ErrorPasarelaReembolso("timeout")
        respuesta = _cancelar(client, pedido_pedidos.id, token_recepcionista)
        assert respuesta.status_code == 502 and respuesta.get_json()["codigo"] == "ERROR_PASARELA"
        session.expire_all()
        assert session.get(Pedido, pedido_pedidos.id).estado == "RECIBIDO" and session.get(Pago, pago_id).estado == "CONFIRMADO"
        assert eventos == []

    def test_un_pedido_entregado_no_se_reembolsa_por_esta_via(self, client, session, pedido_pedidos, pasarela, token_recepcionista):
        pago_id = _pago_confirmado(session, pedido_pedidos.id)
        _estado_pedido(session, pedido_pedidos.id, "ENTREGADO")
        respuesta = _cancelar(client, pedido_pedidos.id, token_recepcionista)
        assert respuesta.status_code == 400 and "inválida" in respuesta.get_json()["error"]
        session.expire_all()
        assert session.get(Pago, pago_id).estado == "CONFIRMADO" and pasarela.llamadas == []


class TestSinCambios:
    def test_sin_pago_se_comporta_como_hoy(self, client, session, pedido_pedidos, pasarela, token_recepcionista):
        respuesta = _cancelar(client, pedido_pedidos.id, token_recepcionista)
        assert respuesta.status_code == 200 and "reembolsado" not in respuesta.get_json() and pasarela.llamadas == []

    def test_las_demas_transiciones_no_cambian(self, client, session, pedido_pedidos, pasarela, token_cocina):
        _pago_confirmado(session, pedido_pedidos.id)
        assert client.patch(f"/api/pedidos/{pedido_pedidos.id}/estado", headers=token_cocina,
                            json={"estado": "EN_PREPARACION"}).status_code == 200
        assert pasarela.llamadas == []

    def test_un_pedido_inexistente_da_404(self, client, token_recepcionista):
        assert _cancelar(client, 999999, token_recepcionista).status_code == 404
