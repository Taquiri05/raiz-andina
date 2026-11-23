# =============================================================================
# backend/tests/unit/test_pedido_service.py
# Pruebas unitarias — módulo Pedidos (RF-PED-01 a 07)
# Raíz Andina — IS-489 UNSCH 2026
# =============================================================================
import re

import pytest

from app import sockets
from app.services import takeaway_service
from app.services.takeaway_service import (
    calcular_tiempo_estimado_min,
    cambiar_estado_pedido,
    crear_pedido,
)
from app.utils.exceptions import ServiceError


def _datos_invitado():
    return {
        "invitado_nombre": "Juan Pérez",
        "invitado_telefono": "987654321",
        "invitado_email": "juan@prueba.com",
    }


class TestCrearPedidoInvitado:
    """RF-PED-01 a 03: creación como invitado (RF-AUT-06)."""

    def test_crear_pedido_recojo_exitoso(self, app, categoria_pollos, platillo_visible, sede_demo):
        with app.app_context():
            datos = {
                "sede_id": sede_demo.id,
                "modalidad": "RECOJO",
                "items": [{"producto_id": platillo_visible.id, "cantidad": 2}],
                **_datos_invitado(),
            }
            resultado = crear_pedido(datos)

            assert resultado["estado"] == "RECIBIDO"
            assert resultado["estado_pago"] == "PENDIENTE"
            assert resultado["sede_id"] == sede_demo.id
            assert resultado["usuario_id"] is None
            assert resultado["invitado_nombre"] == "Juan Pérez"
            assert resultado["subtotal"] == 77.00
            assert resultado["costo_delivery"] == 0.00
            assert resultado["total"] == 77.00
            assert len(resultado["items"]) == 1
            assert resultado["items"][0]["nombre_producto"] == platillo_visible.nombre

    def test_crear_pedido_genera_codigo_formato_ra(self, app, categoria_pollos, platillo_visible, sede_demo):
        with app.app_context():
            datos = {
                "sede_id": sede_demo.id,
                "modalidad": "RECOJO",
                "items": [{"producto_id": platillo_visible.id, "cantidad": 1}],
                **_datos_invitado(),
            }
            resultado = crear_pedido(datos)
            assert re.match(r"^RAIZ-[A-HJKMNP-Z2-9]{6}$", resultado["codigo"])

    def test_crear_pedido_delivery_suma_costo_delivery(
        self, app, categoria_pollos, platillo_visible, sede_demo
    ):
        with app.app_context():
            datos = {
                "sede_id": sede_demo.id,
                "modalidad": "DELIVERY",
                "direccion_entrega": "Jr. Test 456",
                "items": [{"producto_id": platillo_visible.id, "cantidad": 1}],
                **_datos_invitado(),
            }
            resultado = crear_pedido(datos)
            # costo_delivery_fijo por defecto = 5.00 (no sembrado en la BD de prueba).
            assert resultado["costo_delivery"] == 5.00
            assert resultado["total"] == 38.50 + 5.00

    def test_crear_pedido_recojo_no_suma_delivery(
        self, app, categoria_pollos, platillo_visible, sede_demo
    ):
        with app.app_context():
            datos = {
                "sede_id": sede_demo.id,
                "modalidad": "RECOJO",
                "items": [{"producto_id": platillo_visible.id, "cantidad": 1}],
                **_datos_invitado(),
            }
            resultado = crear_pedido(datos)
            assert resultado["costo_delivery"] == 0.00
            assert resultado["total"] == 38.50

    def test_crear_pedido_congela_precio_y_nombre(
        self, app, session, categoria_pollos, platillo_visible, sede_demo
    ):
        """RN-04: cambios posteriores de precio no afectan pedidos existentes."""
        with app.app_context():
            from app.models.producto import Producto

            datos = {
                "sede_id": sede_demo.id,
                "modalidad": "RECOJO",
                "items": [{"producto_id": platillo_visible.id, "cantidad": 1, "nota": "sin ají"}],
                **_datos_invitado(),
            }
            resultado = crear_pedido(datos)
            assert resultado["items"][0]["precio_unitario"] == 38.50
            assert resultado["items"][0]["nota"] == "sin ají"

            producto = Producto.query.get(platillo_visible.id)
            producto.precio = 99.99
            session.commit()

            from app.models.pedido import Pedido

            pedido = Pedido.query.get(resultado["id"])
            assert float(pedido.detalles[0].precio_unitario) == 38.50

    def test_crear_pedido_registra_historial_inicial(
        self, app, categoria_pollos, platillo_visible, sede_demo
    ):
        with app.app_context():
            from app.models.pedido_historial_estado import PedidoHistorialEstado

            datos = {
                "sede_id": sede_demo.id,
                "modalidad": "RECOJO",
                "items": [{"producto_id": platillo_visible.id, "cantidad": 1}],
                **_datos_invitado(),
            }
            resultado = crear_pedido(datos)
            historial = PedidoHistorialEstado.query.filter_by(pedido_id=resultado["id"]).all()
            assert len(historial) == 1
            assert historial[0].estado_anterior is None
            assert historial[0].estado_nuevo == "RECIBIDO"

    def test_crear_pedido_calcula_tiempo_estimado(
        self, app, categoria_pollos, platillo_visible, sede_demo
    ):
        with app.app_context():
            datos = {
                "sede_id": sede_demo.id,
                "modalidad": "RECOJO",
                "items": [{"producto_id": platillo_visible.id, "cantidad": 1}],
                **_datos_invitado(),
            }
            resultado = crear_pedido(datos)
            assert resultado["tiempo_estimado_min"] == 15  # tiempo_prep_promedio_min por defecto


class TestCrearPedidoAutenticado:
    def test_usuario_id_se_asocia_y_no_hay_datos_de_invitado(
        self, app, categoria_pollos, platillo_visible, sede_demo, usuario_cliente
    ):
        with app.app_context():
            datos = {
                "sede_id": sede_demo.id,
                "modalidad": "RECOJO",
                "items": [{"producto_id": platillo_visible.id, "cantidad": 1}],
            }
            resultado = crear_pedido(datos, usuario_id=usuario_cliente.id)
            assert resultado["usuario_id"] == usuario_cliente.id
            assert resultado["invitado_nombre"] is None
            assert resultado["invitado_telefono"] is None
            assert resultado["invitado_email"] is None


class TestValidacionDisponibilidadAlConfirmar:
    """RF-PED-01: valida existencia, sede y disponibilidad de una sola vez."""

    def test_producto_inexistente_rechaza_con_detalle(self, app, sede_demo):
        with app.app_context():
            datos = {
                "sede_id": sede_demo.id,
                "modalidad": "RECOJO",
                "items": [{"producto_id": 9999, "cantidad": 1}],
                **_datos_invitado(),
            }
            with pytest.raises(ServiceError) as exc:
                crear_pedido(datos)
            assert exc.value.status_code == 422
            assert exc.value.detalles[0]["producto_id"] == 9999
            assert "no encontrado" in exc.value.detalles[0]["motivo"].lower()

    def test_producto_de_otra_sede_rechaza_con_detalle(
        self, app, categoria_pollos, platillo_otra_sede, sede_demo
    ):
        with app.app_context():
            datos = {
                "sede_id": sede_demo.id,
                "modalidad": "RECOJO",
                "items": [{"producto_id": platillo_otra_sede.id, "cantidad": 1}],
                **_datos_invitado(),
            }
            with pytest.raises(ServiceError) as exc:
                crear_pedido(datos)
            assert exc.value.status_code == 422
            assert "sede" in exc.value.detalles[0]["motivo"].lower()

    def test_producto_agotado_manual_rechaza_con_detalle(
        self, app, session, categoria_pollos, platillo_visible, sede_demo
    ):
        with app.app_context():
            from app.models.producto import Producto

            producto = Producto.query.get(platillo_visible.id)
            producto.agotado_manual = True
            session.commit()

            datos = {
                "sede_id": sede_demo.id,
                "modalidad": "RECOJO",
                "items": [{"producto_id": platillo_visible.id, "cantidad": 1}],
                **_datos_invitado(),
            }
            with pytest.raises(ServiceError) as exc:
                crear_pedido(datos)
            assert exc.value.status_code == 422
            assert "no está disponible" in exc.value.detalles[0]["motivo"]

    def test_producto_inactivo_rechaza(
        self, app, categoria_pollos, platillo_oculto, sede_demo
    ):
        with app.app_context():
            datos = {
                "sede_id": sede_demo.id,
                "modalidad": "RECOJO",
                "items": [{"producto_id": platillo_oculto.id, "cantidad": 1}],
                **_datos_invitado(),
            }
            with pytest.raises(ServiceError) as exc:
                crear_pedido(datos)
            assert exc.value.status_code == 422

    def test_varios_problemas_se_reportan_todos_juntos(
        self, app, categoria_pollos, platillo_otra_sede, sede_demo
    ):
        with app.app_context():
            datos = {
                "sede_id": sede_demo.id,
                "modalidad": "RECOJO",
                "items": [
                    {"producto_id": 9999, "cantidad": 1},
                    {"producto_id": platillo_otra_sede.id, "cantidad": 1},
                ],
                **_datos_invitado(),
            }
            with pytest.raises(ServiceError) as exc:
                crear_pedido(datos)
            assert len(exc.value.detalles) == 2

    def test_nada_se_guarda_si_la_validacion_falla(self, app, sede_demo):
        with app.app_context():
            from app.models.pedido import Pedido

            datos = {
                "sede_id": sede_demo.id,
                "modalidad": "RECOJO",
                "items": [{"producto_id": 9999, "cantidad": 1}],
                **_datos_invitado(),
            }
            with pytest.raises(ServiceError):
                crear_pedido(datos)
            assert Pedido.query.count() == 0


class TestCalcularTiempoEstimado:
    """RF-PED-06: tiempo base por modalidad + incremento por cola."""

    def test_recojo_usa_solo_tiempo_de_preparacion(self, app, sede_demo):
        with app.app_context():
            assert calcular_tiempo_estimado_min(sede_demo.id, "RECOJO") == 15

    def test_delivery_suma_tiempo_de_envio(self, app, sede_demo):
        with app.app_context():
            assert calcular_tiempo_estimado_min(sede_demo.id, "DELIVERY") == 15 + 20

    def test_incrementa_por_pedidos_en_cola(
        self, app, categoria_pollos, platillo_visible, sede_demo
    ):
        with app.app_context():
            datos = {
                "sede_id": sede_demo.id,
                "modalidad": "RECOJO",
                "items": [{"producto_id": platillo_visible.id, "cantidad": 1}],
                **_datos_invitado(),
            }
            crear_pedido(datos)
            crear_pedido(datos)

            # 15 base + 3 (incremento por defecto) x 2 pedidos ya en cola.
            assert calcular_tiempo_estimado_min(sede_demo.id, "RECOJO") == 15 + 3 * 2

    def test_pedidos_entregados_no_cuentan_para_la_cola(
        self, app, session, categoria_pollos, platillo_visible, sede_demo
    ):
        with app.app_context():
            from app.models.pedido import Pedido

            datos = {
                "sede_id": sede_demo.id,
                "modalidad": "RECOJO",
                "items": [{"producto_id": platillo_visible.id, "cantidad": 1}],
                **_datos_invitado(),
            }
            resultado = crear_pedido(datos)
            pedido = Pedido.query.get(resultado["id"])
            pedido.estado = "ENTREGADO"
            session.commit()

            assert calcular_tiempo_estimado_min(sede_demo.id, "RECOJO") == 15


class TestCambiarEstadoPedido:
    """RF-PED-04: transiciones de estado, pago confirmado, historial y Socket.IO."""

    def test_transicion_valida_recibido_a_en_preparacion_con_pago_confirmado(
        self, app, session, pedido_pedidos, monkeypatch
    ):
        emitidos = []
        monkeypatch.setattr(sockets.socketio, "emit", lambda *a, **k: emitidos.append((a, k)))
        with app.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

            resultado = cambiar_estado_pedido(pedido_pedidos.id, "EN_PREPARACION")
            assert resultado["estado"] == "EN_PREPARACION"
        # Un cambio de estado emite dos veces: al cliente (room del pedido)
        # y al tablero de cocina de la sede (RF-KDS-05).
        assert len(emitidos) == 2

    def test_recibido_a_en_preparacion_sin_pago_confirmado_falla_409(self, app, pedido_pedidos):
        with app.app_context():
            with pytest.raises(ServiceError) as exc:
                cambiar_estado_pedido(pedido_pedidos.id, "EN_PREPARACION")
            assert exc.value.status_code == 409

    def test_transicion_hacia_atras_falla_400(self, app, session, pedido_pedidos):
        with app.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado_pago = "CONFIRMADO"
            pedido.estado = "LISTO"
            session.commit()

            with pytest.raises(ServiceError) as exc:
                cambiar_estado_pedido(pedido_pedidos.id, "EN_PREPARACION")
            assert exc.value.status_code == 400

    def test_salto_de_estado_falla_400(self, app, session, pedido_pedidos):
        with app.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

            with pytest.raises(ServiceError) as exc:
                cambiar_estado_pedido(pedido_pedidos.id, "LISTO")
            assert exc.value.status_code == 400

    def test_cancelar_desde_en_preparacion_permitido(self, app, session, pedido_pedidos):
        with app.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado = "EN_PREPARACION"
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

            resultado = cambiar_estado_pedido(pedido_pedidos.id, "CANCELADO")
            assert resultado["estado"] == "CANCELADO"

    def test_cancelar_desde_listo_permitido(self, app, session, pedido_pedidos):
        with app.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado = "LISTO"
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

            resultado = cambiar_estado_pedido(pedido_pedidos.id, "CANCELADO")
            assert resultado["estado"] == "CANCELADO"

    def test_cancelar_desde_entregado_falla_400(self, app, session, pedido_pedidos):
        with app.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado = "ENTREGADO"
            session.commit()

            with pytest.raises(ServiceError) as exc:
                cambiar_estado_pedido(pedido_pedidos.id, "CANCELADO")
            assert exc.value.status_code == 400

    def test_entregado_setea_entregado_at(self, app, session, pedido_pedidos):
        with app.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado = "LISTO"
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

            cambiar_estado_pedido(pedido_pedidos.id, "ENTREGADO")
            pedido = Pedido.query.get(pedido_pedidos.id)
            assert pedido.entregado_at is not None

    def test_cocina_no_puede_marcar_entregado(self, app, session, pedido_pedidos):
        """RF-KDS-06 / HU-33: la entrega la registra el administrador de sede, no cocina."""
        with app.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado = "LISTO"
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

            with pytest.raises(ServiceError) as exc:
                cambiar_estado_pedido(pedido_pedidos.id, "ENTREGADO", rol="COCINA")
            assert exc.value.status_code == 403

            pedido = Pedido.query.get(pedido_pedidos.id)
            assert pedido.estado == "LISTO"
            assert pedido.entregado_at is None

    def test_cocina_puede_avanzar_hasta_listo(self, app, session, pedido_pedidos):
        with app.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

            cambiar_estado_pedido(pedido_pedidos.id, "EN_PREPARACION", rol="COCINA")
            resultado = cambiar_estado_pedido(pedido_pedidos.id, "LISTO", rol="COCINA")
            assert resultado["estado"] == "LISTO"

    def test_admin_sede_puede_marcar_entregado(self, app, session, pedido_pedidos):
        with app.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado = "LISTO"
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

            resultado = cambiar_estado_pedido(pedido_pedidos.id, "ENTREGADO", rol="ADMIN_SEDE")
            assert resultado["estado"] == "ENTREGADO"

    def test_super_admin_puede_marcar_entregado(self, app, session, pedido_pedidos):
        with app.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado = "LISTO"
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

            resultado = cambiar_estado_pedido(pedido_pedidos.id, "ENTREGADO", rol="SUPER_ADMIN")
            assert resultado["estado"] == "ENTREGADO"

    def test_registra_fila_de_historial_por_cambio(self, app, session, pedido_pedidos):
        with app.app_context():
            from app.models.pedido import Pedido
            from app.models.pedido_historial_estado import PedidoHistorialEstado

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

            cambiar_estado_pedido(pedido_pedidos.id, "EN_PREPARACION", usuario_id=1)
            historial = PedidoHistorialEstado.query.filter_by(pedido_id=pedido_pedidos.id).all()
            assert len(historial) == 2
            assert historial[-1].estado_anterior == "RECIBIDO"
            assert historial[-1].estado_nuevo == "EN_PREPARACION"
            assert historial[-1].usuario_id == 1

    def test_pedido_inexistente_404(self, app):
        with app.app_context():
            with pytest.raises(ServiceError) as exc:
                cambiar_estado_pedido(9999, "EN_PREPARACION")
            assert exc.value.status_code == 404

    def test_restringido_a_sede_ajena_404(self, app, pedido_pedidos_otra_sede, sede_demo):
        """ESC-09: un ADMIN_SEDE/COCINA de otra sede no puede tocar este pedido."""
        with app.app_context():
            with pytest.raises(ServiceError) as exc:
                cambiar_estado_pedido(
                    pedido_pedidos_otra_sede.id, "EN_PREPARACION", sede_id=sede_demo.id
                )
            assert exc.value.status_code == 404

    def test_emite_evento_socketio_con_room_del_pedido(self, app, session, pedido_pedidos, monkeypatch):
        emitidos = []
        monkeypatch.setattr(sockets.socketio, "emit", lambda *a, **k: emitidos.append((a, k)))
        with app.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

            cambiar_estado_pedido(pedido_pedidos.id, "EN_PREPARACION")

        # RF-PED-05: al cliente (room del pedido). RF-KDS-05: también al
        # tablero de cocina de la sede.
        assert len(emitidos) == 2
        rooms_emitidos = {kwargs["room"] for _, kwargs in emitidos}
        assert rooms_emitidos == {f"pedido_{pedido_pedidos.id}", f"kds_sede_{pedido_pedidos.sede_id}"}
        for args, _ in emitidos:
            assert args[0] == "pedido_actualizado"
            assert args[1]["estado"] == "EN_PREPARACION"


class TestListarYObtenerPedidosAdmin:
    """RF-PED-07 / HU-21."""

    def test_listar_filtra_por_estado(self, app, session, pedido_pedidos):
        with app.app_context():
            resultado = takeaway_service.listar_pedidos_admin(estado="RECIBIDO")
            assert any(p["id"] == pedido_pedidos.id for p in resultado)

            resultado_vacio = takeaway_service.listar_pedidos_admin(estado="ENTREGADO")
            assert not any(p["id"] == pedido_pedidos.id for p in resultado_vacio)

    def test_listar_filtra_por_estado_pago(self, app, session, pedido_pedidos):
        with app.app_context():
            resultado = takeaway_service.listar_pedidos_admin(estado_pago="PENDIENTE")
            assert any(p["id"] == pedido_pedidos.id for p in resultado)

    def test_listar_restringido_a_sede(
        self, app, pedido_pedidos, pedido_pedidos_otra_sede, sede_demo
    ):
        with app.app_context():
            resultado = takeaway_service.listar_pedidos_admin(sede_id=sede_demo.id)
            ids = [p["id"] for p in resultado]
            assert pedido_pedidos.id in ids
            assert pedido_pedidos_otra_sede.id not in ids

    def test_obtener_detalle_incluye_items_e_historial(self, app, pedido_pedidos):
        with app.app_context():
            detalle = takeaway_service.obtener_pedido_admin(pedido_pedidos.id)
            assert len(detalle["items"]) == 1
            assert len(detalle["historial_estados"]) == 1
            assert detalle["historial_estados"][0]["estado_nuevo"] == "RECIBIDO"

    def test_obtener_restringido_a_sede_ajena_404(
        self, app, pedido_pedidos_otra_sede, sede_demo
    ):
        with app.app_context():
            with pytest.raises(ServiceError) as exc:
                takeaway_service.obtener_pedido_admin(pedido_pedidos_otra_sede.id, sede_id=sede_demo.id)
            assert exc.value.status_code == 404

    def test_obtener_inexistente_404(self, app):
        with app.app_context():
            with pytest.raises(ServiceError) as exc:
                takeaway_service.obtener_pedido_admin(9999)
            assert exc.value.status_code == 404
