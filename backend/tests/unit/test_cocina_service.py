# =============================================================================
# backend/tests/unit/test_cocina_service.py
# Pruebas unitarias — tablero de cocina (RF-KDS-01, 02, 04)
# Raíz Andina — IS-489 UNSCH 2026
# =============================================================================
from datetime import datetime, timedelta

from app.services.takeaway_service import listar_pedidos_cocina
from app.core.domain.tiempo import ahora_columna


def _marcar_pagado(session, pedido_simple, pagado_at):
    from app.models.pedido import Pedido

    pedido = Pedido.query.get(pedido_simple.id)
    pedido.estado_pago = "CONFIRMADO"
    pedido.pagado_at = pagado_at
    session.commit()
    return pedido


class TestListarPedidosCocina:
    def test_incluye_pedidos_pagados_y_activos(self, app, session, pedido_pedidos):
        with app.app_context():
            _marcar_pagado(session, pedido_pedidos, ahora_columna())
            resultado = listar_pedidos_cocina(sede_id=pedido_pedidos.sede_id)
            assert len(resultado) == 1
            assert resultado[0]["id"] == pedido_pedidos.id

    def test_excluye_pago_pendiente(self, app, pedido_pedidos):
        """Un pedido sin pago confirmado no debe aparecer en el tablero (HU-27 CA4)."""
        with app.app_context():
            resultado = listar_pedidos_cocina(sede_id=pedido_pedidos.sede_id)
            assert resultado == []

    def test_excluye_entregado(self, app, session, pedido_pedidos):
        with app.app_context():
            pedido = _marcar_pagado(session, pedido_pedidos, ahora_columna())
            pedido.estado = "ENTREGADO"
            session.commit()
            resultado = listar_pedidos_cocina(sede_id=pedido_pedidos.sede_id)
            assert resultado == []

    def test_excluye_cancelado(self, app, session, pedido_pedidos):
        with app.app_context():
            pedido = _marcar_pagado(session, pedido_pedidos, ahora_columna())
            pedido.estado = "CANCELADO"
            session.commit()
            resultado = listar_pedidos_cocina(sede_id=pedido_pedidos.sede_id)
            assert resultado == []

    def test_incluye_recibido_en_preparacion_y_listo(self, app, session, sede_demo, categoria_pollos, platillo_visible):
        with app.app_context():
            from app.models.detalle_pedido import DetallePedido
            from app.models.pedido import Pedido

            ahora = ahora_columna()
            for i, estado in enumerate(("RECIBIDO", "EN_PREPARACION", "LISTO")):
                pedido = Pedido(
                    codigo=Pedido.generar_codigo(), sede_id=sede_demo.id,
                    invitado_nombre=f"Cliente {i}", invitado_telefono="987000000",
                    modalidad="RECOJO", estado=estado, estado_pago="CONFIRMADO",
                    subtotal=10, descuento=0, costo_delivery=0, total=10,
                    pagado_at=ahora, estado_cambiado_at=ahora,
                )
                session.add(pedido)
                session.flush()
                session.add(DetallePedido(
                    pedido_id=pedido.id, producto_id=platillo_visible.id,
                    nombre_producto=platillo_visible.nombre, cantidad=1, precio_unitario=10,
                ))
            session.commit()

            resultado = listar_pedidos_cocina(sede_id=sede_demo.id)
            estados = {r["estado"] for r in resultado}
            assert estados == {"RECIBIDO", "EN_PREPARACION", "LISTO"}

    def test_orden_por_pagado_at_ascendente(self, app, session, sede_demo, categoria_pollos, platillo_visible):
        with app.app_context():
            from app.models.detalle_pedido import DetallePedido
            from app.models.pedido import Pedido

            ahora = ahora_columna()

            def _crear(nombre, pagado_at):
                pedido = Pedido(
                    codigo=Pedido.generar_codigo(), sede_id=sede_demo.id,
                    invitado_nombre=nombre, invitado_telefono="987000000",
                    modalidad="RECOJO", estado="RECIBIDO", estado_pago="CONFIRMADO",
                    subtotal=10, descuento=0, costo_delivery=0, total=10,
                    pagado_at=pagado_at, estado_cambiado_at=ahora,
                )
                session.add(pedido)
                session.flush()
                session.add(DetallePedido(
                    pedido_id=pedido.id, producto_id=platillo_visible.id,
                    nombre_producto=platillo_visible.nombre, cantidad=1, precio_unitario=10,
                ))
                return pedido

            reciente = _crear("Reciente", ahora)
            antiguo = _crear("Antiguo", ahora - timedelta(minutes=20))
            medio = _crear("Medio", ahora - timedelta(minutes=5))
            session.commit()

            resultado = listar_pedidos_cocina(sede_id=sede_demo.id)
            assert [r["id"] for r in resultado] == [antiguo.id, medio.id, reciente.id]

    def test_items_incluyen_cantidad_y_nota_sin_precios(self, app, session, pedido_pedidos):
        with app.app_context():
            _marcar_pagado(session, pedido_pedidos, ahora_columna())
            resultado = listar_pedidos_cocina(sede_id=pedido_pedidos.sede_id)
            pedido_dict = resultado[0]
            assert "subtotal" not in pedido_dict
            assert "total" not in pedido_dict
            assert "costo_delivery" not in pedido_dict

            item = pedido_dict["items"][0]
            assert set(item.keys()) == {"nombre_producto", "cantidad", "nota"}

    def test_incluye_tiempo_transcurrido_desde_el_pago(self, app, session, pedido_pedidos):
        with app.app_context():
            _marcar_pagado(session, pedido_pedidos, ahora_columna() - timedelta(minutes=7))
            resultado = listar_pedidos_cocina(sede_id=pedido_pedidos.sede_id)
            assert resultado[0]["tiempo_transcurrido_min"] >= 7

    def test_restringido_a_sede(self, app, session, pedido_pedidos, pedido_pedidos_otra_sede, sede_demo):
        with app.app_context():
            _marcar_pagado(session, pedido_pedidos, ahora_columna())
            _marcar_pagado(session, pedido_pedidos_otra_sede, ahora_columna())

            resultado = listar_pedidos_cocina(sede_id=sede_demo.id)
            ids = [r["id"] for r in resultado]
            assert pedido_pedidos.id in ids
            assert pedido_pedidos_otra_sede.id not in ids

    def test_sin_sede_id_incluye_todas_las_sedes(
        self, app, session, pedido_pedidos, pedido_pedidos_otra_sede
    ):
        """SUPER_ADMIN (alcance_sede_actual() -> None) ve el tablero de todas las sedes."""
        with app.app_context():
            _marcar_pagado(session, pedido_pedidos, ahora_columna())
            _marcar_pagado(session, pedido_pedidos_otra_sede, ahora_columna())

            resultado = listar_pedidos_cocina(sede_id=None)
            ids = [r["id"] for r in resultado]
            assert pedido_pedidos.id in ids
            assert pedido_pedidos_otra_sede.id in ids
