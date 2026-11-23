# =============================================================================
# backend/tests/integration/test_cocina_routes.py
# Pruebas de integración — GET /api/cocina/pedidos (RF-KDS-01, 02, 04)
# Raíz Andina — IS-489 UNSCH 2026
# =============================================================================
from datetime import datetime
from app.core.domain.tiempo import ahora_columna


def _marcar_pagado(client, session, pedido_simple):
    with client.application.app_context():
        from app.models.pedido import Pedido

        pedido = Pedido.query.get(pedido_simple.id)
        pedido.estado_pago = "CONFIRMADO"
        pedido.pagado_at = ahora_columna()
        session.commit()


class TestNombreDelClienteEnElTablero:
    def test_invitado_aparece_con_nombre_corto_y_sin_datos_de_contacto(
        self, client, session, token_cocina, usuario_cocina, pedido_pedidos
    ):
        _marcar_pagado(client, session, pedido_pedidos)  # invitado_nombre = "Invitado Prueba"
        fila = client.get("/api/cocina/pedidos", headers=token_cocina).get_json()[0]
        assert fila["cliente_nombre_corto"] == "Invitado P."
        texto = str(fila)
        for dato in ("invitado@prueba.com", "987000000", "invitado_email", "invitado_telefono", "direccion_entrega"):
            assert dato not in texto

    def test_usuario_registrado_aparece_con_nombre_corto_sin_correo(
        self, client, session, token_cocina, usuario_cocina, pedido_pedidos_cliente
    ):
        _marcar_pagado(client, session, pedido_pedidos_cliente)  # usuario "Cliente Prueba"
        fila = client.get("/api/cocina/pedidos", headers=token_cocina).get_json()[0]
        assert fila["cliente_nombre_corto"] == "Cliente P."
        assert "cliente@prueba.com" not in str(fila)

    def test_los_nombres_de_un_lote_se_resuelven_con_una_consulta(
        self, client, session, token_cocina, usuario_cocina, pedido_pedidos_cliente, pedido_pedidos
    ):
        from sqlalchemy import event

        from app.extensions import db

        _marcar_pagado(client, session, pedido_pedidos_cliente)
        _marcar_pagado(client, session, pedido_pedidos)
        consultas = []

        def contar(conn, cursor, statement, *args):
            if "FROM usuarios" in statement or "FROM usuario" in statement:
                consultas.append(statement)

        with client.application.app_context():
            event.listen(db.engine, "before_cursor_execute", contar)
            try:
                respuesta = client.get("/api/cocina/pedidos", headers=token_cocina)
            finally:
                event.remove(db.engine, "before_cursor_execute", contar)
        nombres = {p["cliente_nombre_corto"] for p in respuesta.get_json()}
        assert nombres == {"Cliente P.", "Invitado P."}
        # una consulta de lote para los usuarios registrados (más, quizá, la del usuario autenticado)
        assert len([c for c in consultas if " IN (" in c]) == 1


class TestNombreCortoCliente:
    def test_formatos(self):
        from app.modules.pedidos.domain.nombre_corto import nombre_corto_cliente as corto

        assert corto("Juan Pérez") == "Juan P."
        assert corto("juan carlos pérez díaz") == "Juan P."
        assert corto("Ana") == "Ana"
        assert corto("  ") is None and corto(None) is None


class TestListarPedidosCocinaEndpoint:
    def test_cocina_ve_pedidos_pagados_de_su_sede(
        self, client, session, token_cocina, usuario_cocina, pedido_pedidos
    ):
        _marcar_pagado(client, session, pedido_pedidos)
        respuesta = client.get("/api/cocina/pedidos", headers=token_cocina)
        assert respuesta.status_code == 200
        ids = [p["id"] for p in respuesta.get_json()]
        assert pedido_pedidos.id in ids

    def test_admin_sede_tambien_puede_ver_el_tablero(
        self, client, session, token_recepcionista, usuario_recepcionista, pedido_pedidos
    ):
        _marcar_pagado(client, session, pedido_pedidos)
        respuesta = client.get("/api/cocina/pedidos", headers=token_recepcionista)
        assert respuesta.status_code == 200
        ids = [p["id"] for p in respuesta.get_json()]
        assert pedido_pedidos.id in ids

    def test_super_admin_ve_pedidos_de_cualquier_sede(
        self, client, session, token_admin, usuario_admin, pedido_pedidos, pedido_pedidos_otra_sede
    ):
        _marcar_pagado(client, session, pedido_pedidos)
        _marcar_pagado(client, session, pedido_pedidos_otra_sede)
        respuesta = client.get("/api/cocina/pedidos", headers=token_admin)
        ids = [p["id"] for p in respuesta.get_json()]
        assert pedido_pedidos.id in ids
        assert pedido_pedidos_otra_sede.id in ids

    def test_cocina_no_ve_pedidos_de_otra_sede(
        self, client, session, token_cocina, usuario_cocina, pedido_pedidos_otra_sede
    ):
        _marcar_pagado(client, session, pedido_pedidos_otra_sede)
        respuesta = client.get("/api/cocina/pedidos", headers=token_cocina)
        ids = [p["id"] for p in respuesta.get_json()]
        assert pedido_pedidos_otra_sede.id not in ids

    def test_no_incluye_pedidos_con_pago_pendiente(
        self, client, token_cocina, usuario_cocina, pedido_pedidos
    ):
        respuesta = client.get("/api/cocina/pedidos", headers=token_cocina)
        assert respuesta.status_code == 200
        assert respuesta.get_json() == []

    def test_orden_por_hora_de_pago(self, client, session, token_cocina, usuario_cocina, sede_demo, categoria_pollos, platillo_visible):
        with client.application.app_context():
            from datetime import timedelta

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
            antiguo = _crear("Antiguo", ahora - timedelta(minutes=15))
            session.commit()
            reciente_id, antiguo_id = reciente.id, antiguo.id

        respuesta = client.get("/api/cocina/pedidos", headers=token_cocina)
        ids = [p["id"] for p in respuesta.get_json()]
        assert ids.index(antiguo_id) < ids.index(reciente_id)

    def test_respuesta_no_incluye_precios_ni_pagos(
        self, client, session, token_cocina, usuario_cocina, pedido_pedidos
    ):
        """HU-31 CA5 / RN-15: cocina no ve precios ni datos de pago."""
        _marcar_pagado(client, session, pedido_pedidos)
        respuesta = client.get("/api/cocina/pedidos", headers=token_cocina)
        pedido_dict = respuesta.get_json()[0]
        claves_prohibidas = {"total", "subtotal", "costo_delivery", "estado_pago", "pagado_at"}
        assert claves_prohibidas.isdisjoint(pedido_dict.keys())

    def test_incluye_codigo_productos_modalidad_y_tiempo(
        self, client, session, token_cocina, usuario_cocina, pedido_pedidos
    ):
        _marcar_pagado(client, session, pedido_pedidos)
        respuesta = client.get("/api/cocina/pedidos", headers=token_cocina)
        pedido_dict = respuesta.get_json()[0]
        assert "codigo" in pedido_dict
        assert "modalidad" in pedido_dict
        assert "tiempo_transcurrido_min" in pedido_dict
        assert "items" in pedido_dict

    def test_cliente_no_puede_ver_el_tablero(self, client, token_cliente, usuario_cliente):
        respuesta = client.get("/api/cocina/pedidos", headers=token_cliente)
        assert respuesta.status_code == 403

    def test_sin_token_401(self, client):
        respuesta = client.get("/api/cocina/pedidos")
        assert respuesta.status_code == 401
