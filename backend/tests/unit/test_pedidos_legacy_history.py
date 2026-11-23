"""Regresión del historial para el endpoint heredado /api/takeaway."""
from app.models.pedido import Pedido
from app.models.pedido_historial_estado import PedidoHistorialEstado
from app.services.takeaway_service import actualizar_estado_pedido


def test_actualizar_estado_heredado_persiste_historial_con_su_transicion(
    app, pedido_takeaway
):
    with app.app_context():
        pedido = Pedido.query.filter_by(codigo="RA-TEST001").first()
        actualizar_estado_pedido(pedido.id, "EN_PREPARACION", actor_id=17)

        historial = PedidoHistorialEstado.query.filter_by(pedido_id=pedido.id).one()
        assert (historial.estado_anterior, historial.estado_nuevo, historial.usuario_id) == (
            "RECIBIDO", "EN_PREPARACION", 17
        )
