# =============================================================================
# backend/tests/unit/test_pedido_jobs.py
# Pruebas unitarias — job de cancelación automática por pago vencido
# (RN-03, HU-19 CA4). Prueba la lógica de forma aislada, sin RQ/RQ-Scheduler
# corriendo de verdad: el job real solo la envuelve en su propio app_context
# (`ejecutar_cancelacion_automatica`), así que basta con probar
# `cancelar_pedidos_pago_vencido` directamente dentro del app_context de test.
# Raíz Andina — IS-489 UNSCH 2026
# =============================================================================
from datetime import datetime, timedelta

from app.jobs.pedido_jobs import MOTIVO_CANCELACION, cancelar_pedidos_pago_vencido
from app.core.domain.tiempo import ahora_columna


def _crear_pedido(session, sede_id, *, estado="RECIBIDO", estado_pago="PENDIENTE", antiguedad_min=0):
    from app.models.pedido import Pedido

    pedido = Pedido(
        codigo=Pedido.generar_codigo(),
        sede_id=sede_id,
        invitado_nombre="Invitado",
        invitado_telefono="987000000",
        invitado_email="invitado@prueba.com",
        modalidad="RECOJO",
        estado=estado,
        estado_pago=estado_pago,
        subtotal=20.00,
        descuento=0,
        costo_delivery=0,
        total=20.00,
        estado_cambiado_at=ahora_columna(),
    )
    session.add(pedido)
    session.commit()
    if antiguedad_min:
        pedido.created_at = ahora_columna() - timedelta(minutes=antiguedad_min)
        session.commit()
    return pedido


class TestCancelarPedidosPagoVencido:
    def test_cancela_pedido_pendiente_vencido(self, app, session, sede_demo):
        with app.app_context():
            pedido = _crear_pedido(session, sede_demo.id, antiguedad_min=45)

            cancelados = cancelar_pedidos_pago_vencido()

            assert cancelados == 1
            from app.models.pedido import Pedido

            actualizado = Pedido.query.get(pedido.id)
            assert actualizado.estado == "CANCELADO"
            assert actualizado.cancelado_motivo == MOTIVO_CANCELACION

    def test_no_cancela_pedido_reciente(self, app, session, sede_demo):
        with app.app_context():
            pedido = _crear_pedido(session, sede_demo.id, antiguedad_min=5)

            cancelados = cancelar_pedidos_pago_vencido()

            assert cancelados == 0
            from app.models.pedido import Pedido

            actualizado = Pedido.query.get(pedido.id)
            assert actualizado.estado == "RECIBIDO"

    def test_no_cancela_pedido_con_pago_confirmado(self, app, session, sede_demo):
        with app.app_context():
            pedido = _crear_pedido(
                session, sede_demo.id, estado_pago="CONFIRMADO", antiguedad_min=45
            )

            cancelados = cancelar_pedidos_pago_vencido()

            assert cancelados == 0
            from app.models.pedido import Pedido

            actualizado = Pedido.query.get(pedido.id)
            assert actualizado.estado == "RECIBIDO"

    def test_no_toca_pedido_ya_cancelado(self, app, session, sede_demo):
        with app.app_context():
            _crear_pedido(session, sede_demo.id, estado="CANCELADO", antiguedad_min=45)

            cancelados = cancelar_pedidos_pago_vencido()

            assert cancelados == 0

    def test_registra_historial_de_la_cancelacion(self, app, session, sede_demo):
        with app.app_context():
            pedido = _crear_pedido(session, sede_demo.id, antiguedad_min=45)

            cancelar_pedidos_pago_vencido()

            from app.models.pedido_historial_estado import PedidoHistorialEstado

            historial = PedidoHistorialEstado.query.filter_by(pedido_id=pedido.id).all()
            assert len(historial) == 1
            assert historial[0].estado_anterior == "RECIBIDO"
            assert historial[0].estado_nuevo == "CANCELADO"
            assert historial[0].usuario_id is None

    def test_cancela_varios_pedidos_en_una_pasada(self, app, session, sede_demo, sede_otra):
        with app.app_context():
            _crear_pedido(session, sede_demo.id, antiguedad_min=45)
            _crear_pedido(session, sede_otra.id, antiguedad_min=60)
            _crear_pedido(session, sede_demo.id, antiguedad_min=5)  # no debe cancelarse

            cancelados = cancelar_pedidos_pago_vencido()

            assert cancelados == 2

    def test_respeta_el_parametro_configurable(self, app, session, sede_demo):
        """El límite de minutos sale de Parametro (`pedido_pago_expira_min`), no hardcodeado."""
        with app.app_context():
            from app.models.parametro import Parametro

            session.add(Parametro(sede_id=None, clave="pedido_pago_expira_min", valor="10"))
            session.commit()

            pedido = _crear_pedido(session, sede_demo.id, antiguedad_min=15)

            cancelados = cancelar_pedidos_pago_vencido()

            assert cancelados == 1
            from app.models.pedido import Pedido

            assert Pedido.query.get(pedido.id).estado == "CANCELADO"

    def test_emite_evento_socketio_por_cada_cancelado(self, app, session, sede_demo, monkeypatch):
        from app import sockets

        emitidos = []
        monkeypatch.setattr(sockets.socketio, "emit", lambda *a, **k: emitidos.append((a, k)))

        with app.app_context():
            _crear_pedido(session, sede_demo.id, antiguedad_min=45)
            cancelar_pedidos_pago_vencido()

        assert len(emitidos) == 1
        args, kwargs = emitidos[0]
        assert args[0] == "pedido_actualizado"
        assert args[1]["estado"] == "CANCELADO"
        assert kwargs["room"].startswith("pedido_")
