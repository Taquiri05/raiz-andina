# =============================================================================
# backend/tests/integration/test_pedido_routes.py
# Pruebas de integración — /api/pedidos y /api/admin/pedidos (RF-PED-01 a 07)
# Raíz Andina — IS-489 UNSCH 2026
# =============================================================================

from datetime import datetime, timedelta


def _datos_invitado():
    return {
        "invitado_nombre": "Juan Pérez",
        "invitado_telefono": "987654321",
        "invitado_email": "juan@prueba.com",
    }


def _crear_pedido_cliente(session, sede_id, usuario_id, codigo, created_at):
    from app.models.pedido import Pedido

    pedido = Pedido(
        codigo=codigo,
        sede_id=sede_id,
        usuario_id=usuario_id,
        modalidad="RECOJO",
        estado="RECIBIDO",
        estado_pago="PENDIENTE",
        subtotal=38.50,
        descuento=0,
        costo_delivery=0,
        total=38.50,
        tiempo_estimado_min=15,
        estado_cambiado_at=created_at,
        created_at=created_at,
    )
    session.add(pedido)
    session.commit()
    return pedido


class TestCrearPedidoEndpoint:
    """POST /api/pedidos (RF-PED-01 a 03)."""

    def test_crear_pedido_invitado_recojo(self, client, categoria_pollos, platillo_visible, sede_demo):
        respuesta = client.post(
            "/api/pedidos",
            json={
                "sede_id": sede_demo.id,
                "modalidad": "RECOJO",
                "items": [{"producto_id": platillo_visible.id, "cantidad": 2}],
                **_datos_invitado(),
            },
        )
        assert respuesta.status_code == 201
        datos = respuesta.get_json()
        assert datos["estado"] == "RECIBIDO"
        assert datos["usuario_id"] is None
        assert datos["invitado_nombre"] == "Juan Pérez"

    def test_crear_pedido_invitado_sin_datos_invitado_falla(
        self, client, categoria_pollos, platillo_visible, sede_demo
    ):
        respuesta = client.post(
            "/api/pedidos",
            json={
                "sede_id": sede_demo.id,
                "modalidad": "RECOJO",
                "items": [{"producto_id": platillo_visible.id, "cantidad": 1}],
            },
        )
        assert respuesta.status_code == 400

    def test_crear_pedido_autenticado_no_requiere_datos_invitado(
        self, client, categoria_pollos, platillo_visible, sede_demo, token_cliente, usuario_cliente
    ):
        respuesta = client.post(
            "/api/pedidos",
            headers=token_cliente,
            json={
                "sede_id": sede_demo.id,
                "modalidad": "RECOJO",
                "items": [{"producto_id": platillo_visible.id, "cantidad": 1}],
            },
        )
        assert respuesta.status_code == 201
        datos = respuesta.get_json()
        assert datos["usuario_id"] == usuario_cliente.id
        assert datos["invitado_nombre"] is None

    def test_crear_pedido_delivery_sin_direccion_falla(
        self, client, categoria_pollos, platillo_visible, sede_demo
    ):
        respuesta = client.post(
            "/api/pedidos",
            json={
                "sede_id": sede_demo.id,
                "modalidad": "DELIVERY",
                "items": [{"producto_id": platillo_visible.id, "cantidad": 1}],
                **_datos_invitado(),
            },
        )
        assert respuesta.status_code == 400

    def test_crear_pedido_delivery_con_direccion_exitoso(
        self, client, categoria_pollos, platillo_visible, sede_demo
    ):
        respuesta = client.post(
            "/api/pedidos",
            json={
                "sede_id": sede_demo.id,
                "modalidad": "DELIVERY",
                "direccion_entrega": "Jr. Test 456",
                "items": [{"producto_id": platillo_visible.id, "cantidad": 1}],
                **_datos_invitado(),
            },
        )
        assert respuesta.status_code == 201
        assert respuesta.get_json()["costo_delivery"] > 0

    def test_crear_pedido_producto_no_disponible_da_detalle(
        self, client, session, categoria_pollos, platillo_visible, sede_demo
    ):
        with client.application.app_context():
            from app.models.producto import Producto

            producto = Producto.query.get(platillo_visible.id)
            producto.agotado_manual = True
            session.commit()

        respuesta = client.post(
            "/api/pedidos",
            json={
                "sede_id": sede_demo.id,
                "modalidad": "RECOJO",
                "items": [{"producto_id": platillo_visible.id, "cantidad": 1}],
                **_datos_invitado(),
            },
        )
        assert respuesta.status_code == 422
        datos = respuesta.get_json()
        assert "detalles" in datos
        assert datos["detalles"][0]["producto_id"] == platillo_visible.id

    def test_crear_pedido_producto_de_otra_sede_falla(
        self, client, categoria_pollos, platillo_otra_sede, sede_demo
    ):
        respuesta = client.post(
            "/api/pedidos",
            json={
                "sede_id": sede_demo.id,
                "modalidad": "RECOJO",
                "items": [{"producto_id": platillo_otra_sede.id, "cantidad": 1}],
                **_datos_invitado(),
            },
        )
        assert respuesta.status_code == 422

    def test_crear_pedido_sin_items_falla(self, client, sede_demo):
        respuesta = client.post(
            "/api/pedidos",
            json={"sede_id": sede_demo.id, "modalidad": "RECOJO", "items": [], **_datos_invitado()},
        )
        assert respuesta.status_code == 400


class TestCambiarEstadoPedidoEndpoint:
    """PATCH /api/pedidos/:id/estado (RF-PED-04)."""

    def test_admin_sede_avanza_estado_con_pago_confirmado(
        self, client, session, token_recepcionista, usuario_recepcionista, pedido_pedidos
    ):
        with client.application.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

        respuesta = client.patch(
            f"/api/pedidos/{pedido_pedidos.id}/estado",
            headers=token_recepcionista,
            json={"estado": "EN_PREPARACION"},
        )
        assert respuesta.status_code == 200
        assert respuesta.get_json()["estado"] == "EN_PREPARACION"

    def test_cocina_puede_avanzar_estado(
        self, client, session, token_cocina, usuario_cocina, pedido_pedidos
    ):
        with client.application.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

        respuesta = client.patch(
            f"/api/pedidos/{pedido_pedidos.id}/estado",
            headers=token_cocina,
            json={"estado": "EN_PREPARACION"},
        )
        assert respuesta.status_code == 200

    def test_cocina_no_puede_marcar_entregado(
        self, client, session, token_cocina, usuario_cocina, pedido_pedidos
    ):
        """RF-KDS-06 / HU-33: la entrega la registra el administrador de sede, no cocina."""
        with client.application.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado = "LISTO"
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

        respuesta = client.patch(
            f"/api/pedidos/{pedido_pedidos.id}/estado",
            headers=token_cocina,
            json={"estado": "ENTREGADO"},
        )
        assert respuesta.status_code == 403

    def test_admin_sede_puede_marcar_entregado(
        self, client, session, token_recepcionista, usuario_recepcionista, pedido_pedidos
    ):
        with client.application.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado = "LISTO"
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

        respuesta = client.patch(
            f"/api/pedidos/{pedido_pedidos.id}/estado",
            headers=token_recepcionista,
            json={"estado": "ENTREGADO"},
        )
        assert respuesta.status_code == 200
        assert respuesta.get_json()["estado"] == "ENTREGADO"

    def test_super_admin_puede_marcar_entregado(
        self, client, session, token_admin, usuario_admin, pedido_pedidos
    ):
        with client.application.app_context():
            from app.models.pedido import Pedido

            pedido = Pedido.query.get(pedido_pedidos.id)
            pedido.estado = "LISTO"
            pedido.estado_pago = "CONFIRMADO"
            session.commit()

        respuesta = client.patch(
            f"/api/pedidos/{pedido_pedidos.id}/estado",
            headers=token_admin,
            json={"estado": "ENTREGADO"},
        )
        assert respuesta.status_code == 200

    def test_sin_pago_confirmado_da_409(
        self, client, token_recepcionista, usuario_recepcionista, pedido_pedidos
    ):
        respuesta = client.patch(
            f"/api/pedidos/{pedido_pedidos.id}/estado",
            headers=token_recepcionista,
            json={"estado": "EN_PREPARACION"},
        )
        assert respuesta.status_code == 409

    def test_transicion_invalida_da_400(
        self, client, token_recepcionista, usuario_recepcionista, pedido_pedidos
    ):
        respuesta = client.patch(
            f"/api/pedidos/{pedido_pedidos.id}/estado",
            headers=token_recepcionista,
            json={"estado": "LISTO"},
        )
        assert respuesta.status_code == 400

    def test_cliente_no_puede_cambiar_estado(
        self, client, token_cliente, usuario_cliente, pedido_pedidos
    ):
        respuesta = client.patch(
            f"/api/pedidos/{pedido_pedidos.id}/estado",
            headers=token_cliente,
            json={"estado": "EN_PREPARACION"},
        )
        assert respuesta.status_code == 403

    def test_sin_token_401(self, client, pedido_pedidos):
        respuesta = client.patch(
            f"/api/pedidos/{pedido_pedidos.id}/estado", json={"estado": "EN_PREPARACION"}
        )
        assert respuesta.status_code == 401

    def test_admin_sede_no_puede_cambiar_pedido_de_otra_sede(
        self, client, token_recepcionista, usuario_recepcionista, pedido_pedidos_otra_sede
    ):
        respuesta = client.patch(
            f"/api/pedidos/{pedido_pedidos_otra_sede.id}/estado",
            headers=token_recepcionista,
            json={"estado": "CANCELADO"},
        )
        assert respuesta.status_code == 404

    def test_super_admin_puede_cambiar_cualquier_sede(
        self, client, session, token_admin, usuario_admin, pedido_pedidos_otra_sede
    ):
        respuesta = client.patch(
            f"/api/pedidos/{pedido_pedidos_otra_sede.id}/estado",
            headers=token_admin,
            json={"estado": "CANCELADO"},
        )
        assert respuesta.status_code == 200


class TestMisPedidosEndpoint:
    """GET /api/pedidos/mis-pedidos (historial privado del CLIENTE)."""

    def test_cliente_no_ve_pedidos_de_otro_cliente(
        self,
        client,
        session,
        sede_demo,
        usuario_cliente,
        token_cliente,
        pedido_pedidos_cliente,
    ):
        from app.models.usuario import Usuario

        with client.application.app_context():
            otro_cliente = Usuario(
                nombre="Otro Cliente",
                email="otro.cliente@prueba.com",
                rol="CLIENTE",
                activo=True,
            )
            otro_cliente.set_password("Cliente123!")
            session.add(otro_cliente)
            session.commit()
            pedido_ajeno = _crear_pedido_cliente(
                session,
                sede_demo.id,
                otro_cliente.id,
                "RA-AJENO01",
                datetime(2026, 1, 2, 12, 0),
            )
            codigo_ajeno = pedido_ajeno.codigo

        respuesta = client.get("/api/pedidos/mis-pedidos", headers=token_cliente)

        assert respuesta.status_code == 200
        datos = respuesta.get_json()
        codigos = [pedido["codigo"] for pedido in datos["pedidos"]]
        assert pedido_pedidos_cliente.codigo in codigos
        assert codigo_ajeno not in codigos
        assert all(
            "seguimiento_token_hash" not in pedido and "token_seguimiento" not in pedido
            for pedido in datos["pedidos"]
        )

    def test_sin_jwt_responde_401(self, client):
        respuesta = client.get("/api/pedidos/mis-pedidos")

        assert respuesta.status_code == 401

    def test_rol_distinto_de_cliente_responde_403(self, client, token_admin):
        respuesta = client.get("/api/pedidos/mis-pedidos", headers=token_admin)

        assert respuesta.status_code == 403

    def test_paginacion_ordenada_de_mas_reciente_a_mas_antigua(
        self, client, session, sede_demo, usuario_cliente, token_cliente
    ):
        fecha_base = datetime(2026, 1, 1, 12, 0)
        _crear_pedido_cliente(
            session, sede_demo.id, usuario_cliente.id, "RA-ORD0001", fecha_base
        )
        _crear_pedido_cliente(
            session,
            sede_demo.id,
            usuario_cliente.id,
            "RA-ORD0002",
            fecha_base + timedelta(minutes=1),
        )
        _crear_pedido_cliente(
            session,
            sede_demo.id,
            usuario_cliente.id,
            "RA-ORD0003",
            fecha_base + timedelta(minutes=2),
        )

        primera_pagina = client.get(
            "/api/pedidos/mis-pedidos?pagina=1&por_pagina=2", headers=token_cliente
        )
        segunda_pagina = client.get(
            "/api/pedidos/mis-pedidos?pagina=2&por_pagina=2", headers=token_cliente
        )

        assert primera_pagina.status_code == 200
        assert [pedido["codigo"] for pedido in primera_pagina.get_json()["pedidos"]] == [
            "RA-ORD0003",
            "RA-ORD0002",
        ]
        assert segunda_pagina.status_code == 200
        assert [pedido["codigo"] for pedido in segunda_pagina.get_json()["pedidos"]] == [
            "RA-ORD0001"
        ]
        assert primera_pagina.get_json()["paginacion"] == {
            "pagina": 1,
            "por_pagina": 2,
            "total": 3,
            "total_paginas": 2,
        }


class TestAdminPedidosEndpoint:
    """GET /api/admin/pedidos y /api/admin/pedidos/:id (RF-PED-07, HU-21)."""

    def test_listar_pedidos_admin_sede(
        self, client, token_recepcionista, usuario_recepcionista, pedido_pedidos
    ):
        respuesta = client.get("/api/admin/pedidos", headers=token_recepcionista)
        assert respuesta.status_code == 200
        ids = [p["id"] for p in respuesta.get_json()]
        assert pedido_pedidos.id in ids

    def test_admin_sede_no_ve_pedidos_de_otra_sede(
        self,
        client,
        token_recepcionista,
        usuario_recepcionista,
        pedido_pedidos,
        pedido_pedidos_otra_sede,
    ):
        respuesta = client.get("/api/admin/pedidos", headers=token_recepcionista)
        ids = [p["id"] for p in respuesta.get_json()]
        assert pedido_pedidos.id in ids
        assert pedido_pedidos_otra_sede.id not in ids

    def test_paginacion_conserva_filtros_y_alcance_de_sede(
        self, client, session, sede_demo, sede_otra, token_recepcionista, usuario_recepcionista
    ):
        from app.models.pedido import Pedido

        def crear(sede_id, estado):
            session.add(Pedido(
                codigo=Pedido.generar_codigo(), sede_id=sede_id, invitado_nombre="Invitado",
                invitado_telefono="987000000", invitado_email="i@prueba.com", modalidad="RECOJO",
                estado=estado, estado_pago="PENDIENTE", subtotal=10, descuento=0,
                costo_delivery=0, total=10,
            ))

        for _ in range(5):
            crear(sede_demo.id, "RECIBIDO")
        crear(sede_demo.id, "CANCELADO")
        crear(sede_otra.id, "RECIBIDO")
        session.commit()

        url = "/api/admin/pedidos?estado=RECIBIDO&page_size=2"
        primera = client.get(f"{url}&page=1", headers=token_recepcionista).get_json()
        ultima = client.get(f"{url}&page=3", headers=token_recepcionista).get_json()
        assert (primera["total"], primera["page"], primera["page_size"], primera["pages"]) == (5, 1, 2, 3)
        assert len(primera["items"]) == 2 and len(ultima["items"]) == 1
        assert {p["estado"] for p in primera["items"] + ultima["items"]} == {"RECIBIDO"}
        assert {p["sede_id"] for p in primera["items"] + ultima["items"]} == {sede_demo.id}

    def test_paginacion_defecto_veinte_y_maximo_cien(self, client, token_recepcionista, usuario_recepcionista):
        defecto = client.get("/api/admin/pedidos?page=1", headers=token_recepcionista).get_json()
        assert defecto["page_size"] == 20
        grande = client.get("/api/admin/pedidos?page_size=1000", headers=token_recepcionista).get_json()
        assert grande["page_size"] == 100 and isinstance(grande["items"], list)

    def test_filtrar_por_estado(self, client, token_recepcionista, usuario_recepcionista, pedido_pedidos):
        respuesta = client.get("/api/admin/pedidos?estado=RECIBIDO", headers=token_recepcionista)
        assert respuesta.status_code == 200
        assert all(p["estado"] == "RECIBIDO" for p in respuesta.get_json())

    def test_filtrar_por_estado_pago(
        self, client, token_recepcionista, usuario_recepcionista, pedido_pedidos
    ):
        respuesta = client.get(
            "/api/admin/pedidos?estado_pago=PENDIENTE", headers=token_recepcionista
        )
        assert respuesta.status_code == 200
        assert all(p["estado_pago"] == "PENDIENTE" for p in respuesta.get_json())

    def test_sin_token_401(self, client):
        respuesta = client.get("/api/admin/pedidos")
        assert respuesta.status_code == 401

    def test_cliente_no_puede_ver_panel_admin(self, client, token_cliente, usuario_cliente):
        respuesta = client.get("/api/admin/pedidos", headers=token_cliente)
        assert respuesta.status_code == 403

    def test_obtener_detalle_incluye_historial(
        self, client, token_recepcionista, usuario_recepcionista, pedido_pedidos
    ):
        respuesta = client.get(
            f"/api/admin/pedidos/{pedido_pedidos.id}", headers=token_recepcionista
        )
        assert respuesta.status_code == 200
        datos = respuesta.get_json()
        assert "items" in datos
        assert "historial_estados" in datos
        assert len(datos["historial_estados"]) == 1

    def test_admin_sede_no_ve_detalle_de_otra_sede(
        self, client, token_recepcionista, usuario_recepcionista, pedido_pedidos_otra_sede
    ):
        respuesta = client.get(
            f"/api/admin/pedidos/{pedido_pedidos_otra_sede.id}", headers=token_recepcionista
        )
        assert respuesta.status_code == 404


def test_checkout_repetido_devuelve_el_pedido_y_token_original(client, session, sede_demo, platillo_visible):
    from uuid import uuid4
    from app.models.pedido import Pedido

    headers = {"Idempotency-Key": str(uuid4())}
    datos = {
        "sede_id": sede_demo.id, "modalidad": "RECOJO",
        "items": [{"producto_id": platillo_visible.id, "cantidad": 1}],
        "invitado_nombre": "Cliente de prueba", "invitado_telefono": "987654321",
        "invitado_email": "invitado@prueba.com",
    }
    primero = client.post("/api/pedidos", json=datos, headers=headers)
    repetido = client.post("/api/pedidos", json=datos, headers=headers)
    assert primero.status_code == repetido.status_code == 201
    assert primero.get_json()["codigo"] == repetido.get_json()["codigo"]
    assert primero.get_json()["token_seguimiento"] == repetido.get_json()["token_seguimiento"]
    distinto = client.post("/api/pedidos", json={**datos, "modalidad": "DELIVERY", "direccion_entrega": "Calle de prueba"},
                            headers=headers)
    assert distinto.status_code == 409
    assert distinto.get_json()["codigo"] == "CHECKOUT_CLAVE_REUTILIZADA"
    with client.application.app_context():
        assert session.query(Pedido).count() == 1
