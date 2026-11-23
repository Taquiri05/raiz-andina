# =============================================================================
# backend/tests/integration/test_rbac_sede.py
# Paso 2 — Autenticación y Seguridad: RBAC con aislamiento por sede (ESC-09)
# Raíz Andina — IS-489 UNSCH 2026
# =============================================================================
"""
Un ADMIN_SEDE de la Sede 1 nunca debe ver ni modificar datos de la Sede 2
(RF-AUT-05). El backend ignora cualquier `sede_id` enviado por el cliente y
usa siempre el del token (ESC-09).
"""


class TestAislamientoProductosPorSede:
    """PUT/PATCH /api/platillos/:id restringido a la sede del ADMIN_SEDE."""

    def test_admin_sede1_no_puede_editar_producto_de_sede2(
        self, client, token_recepcionista, usuario_recepcionista, platillo_otra_sede
    ):
        """ADMIN_SEDE de la sede 1 no puede editar un producto de la sede 2 (404)."""
        respuesta = client.put(
            f"/api/platillos/{platillo_otra_sede.id}",
            headers=token_recepcionista,
            json={"precio": 99.99},
        )
        assert respuesta.status_code == 404

    def test_admin_sede1_no_puede_desactivar_producto_de_sede2(
        self, client, token_recepcionista, usuario_recepcionista, platillo_otra_sede
    ):
        """ADMIN_SEDE de la sede 1 no puede cambiar la visibilidad de un producto de la sede 2."""
        respuesta = client.patch(
            f"/api/platillos/{platillo_otra_sede.id}/estado",
            headers=token_recepcionista,
            json={"activo": False},
        )
        assert respuesta.status_code == 404

    def test_admin_sede2_si_puede_editar_su_propio_producto(
        self, client, token_admin_sede2, usuario_admin_sede2, platillo_otra_sede
    ):
        """El ADMIN_SEDE dueño del producto sí puede editarlo (control positivo)."""
        respuesta = client.put(
            f"/api/platillos/{platillo_otra_sede.id}",
            headers=token_admin_sede2,
            json={"precio": 35.00},
        )
        assert respuesta.status_code == 200

    def test_super_admin_puede_editar_cualquier_producto(
        self, client, token_admin, usuario_admin, platillo_otra_sede
    ):
        """SUPER_ADMIN no tiene restricción de sede (control positivo)."""
        respuesta = client.put(
            f"/api/platillos/{platillo_otra_sede.id}",
            headers=token_admin,
            json={"precio": 40.00},
        )
        assert respuesta.status_code == 200

    def test_admin_sede1_no_puede_marcar_agotado_producto_de_sede2(
        self, client, token_recepcionista, usuario_recepcionista, platillo_otra_sede
    ):
        """RF-MEN-05: agotado manual también respeta el aislamiento por sede."""
        respuesta = client.patch(
            f"/api/platillos/{platillo_otra_sede.id}/agotado",
            headers=token_recepcionista,
            json={"agotado_manual": True},
        )
        assert respuesta.status_code == 404

    def test_admin_sede1_no_puede_subir_imagen_de_producto_de_sede2(
        self, client, token_recepcionista, usuario_recepcionista, platillo_otra_sede, monkeypatch
    ):
        """RF-MEN-04: subir foto también respeta el aislamiento por sede — ni
        siquiera debe llamarse a Cloudinary si la sede no coincide (ESC-09)."""
        import io

        def _fallar_si_se_llama(_self, archivo):
            raise AssertionError("No debía llamar a Cloudinary: la sede no coincide.")
        monkeypatch.setattr("app.modules.menu.infrastructure.cloudinary_storage.CloudinaryAlmacenamientoImagenes.subir_imagen", _fallar_si_se_llama)

        respuesta = client.post(
            f"/api/platillos/{platillo_otra_sede.id}/imagen",
            headers=token_recepcionista,
            data={"imagen": (io.BytesIO(b"x"), "foto.jpg", "image/jpeg")},
            content_type="multipart/form-data",
        )
        assert respuesta.status_code == 404

    def test_producto_creado_por_admin_sede_queda_en_su_propia_sede(
        self, client, token_recepcionista, usuario_recepcionista, categoria_pollos, sede_demo, sede_otra
    ):
        """
        Un ADMIN_SEDE que intenta crear un producto indicando sede_id de otra
        sede es ignorado: el producto queda en su propia sede (ESC-09).
        """
        respuesta = client.post(
            "/api/platillos",
            headers=token_recepcionista,
            json={
                "nombre": "Intento Cruzado",
                "precio": 20.00,
                "categoria_id": categoria_pollos.id,
                "sede_id": sede_otra.id,
            },
        )
        assert respuesta.status_code == 201
        with client.application.app_context():
            from app.models.producto import Producto

            creado = Producto.query.filter_by(nombre="Intento Cruzado").first()
            assert creado.sede_id == sede_demo.id
            assert creado.sede_id != sede_otra.id


class TestGestionCuentasSoloSuperAdmin:
    """
    RF-AUT-08 / HU-05: la gestión de cuentas de personal (`/api/usuarios`) es
    exclusiva del SUPER_ADMIN. Ni ADMIN_SEDE ni COCINA pueden usarla, ni
    siquiera para cuentas de su propia sede (a diferencia de productos, que
    sí gestiona el ADMIN_SEDE — ver `TestAislamientoProductosPorSede`).
    """

    def test_admin_sede_no_puede_listar_usuarios(
        self, client, token_recepcionista, usuario_recepcionista
    ):
        respuesta = client.get("/api/usuarios", headers=token_recepcionista)
        assert respuesta.status_code == 403

    def test_admin_sede_no_puede_crear_usuarios(
        self, client, token_recepcionista, usuario_recepcionista, sede_demo
    ):
        respuesta = client.post(
            "/api/usuarios",
            headers=token_recepcionista,
            json={
                "nombre": "Intento",
                "email": "intento@prueba.com",
                "password": "Pass123!",
                "rol": "COCINA",
                "sede_id": sede_demo.id,
            },
        )
        assert respuesta.status_code == 403

    def test_admin_sede_no_puede_ver_usuario(
        self, client, token_recepcionista, usuario_recepcionista, usuario_admin_sede2
    ):
        respuesta = client.get(
            f"/api/usuarios/{usuario_admin_sede2.id}", headers=token_recepcionista
        )
        assert respuesta.status_code == 403

    def test_admin_sede_no_puede_editar_usuario(
        self, client, token_recepcionista, usuario_recepcionista, usuario_admin_sede2
    ):
        respuesta = client.put(
            f"/api/usuarios/{usuario_admin_sede2.id}",
            headers=token_recepcionista,
            json={"nombre": "Hackeado"},
        )
        assert respuesta.status_code == 403

    def test_admin_sede_no_puede_desactivar_usuario(
        self, client, token_recepcionista, usuario_recepcionista, usuario_admin_sede2
    ):
        respuesta = client.patch(
            f"/api/usuarios/{usuario_admin_sede2.id}/estado",
            headers=token_recepcionista,
            json={"activo": False},
        )
        assert respuesta.status_code == 403

    def test_cocina_no_puede_listar_usuarios(self, client, token_cocina, usuario_cocina):
        respuesta = client.get("/api/usuarios", headers=token_cocina)
        assert respuesta.status_code == 403

    def test_super_admin_si_puede_gestionar_usuarios_de_cualquier_sede(
        self, client, token_admin, usuario_admin, usuario_recepcionista, usuario_admin_sede2
    ):
        """Control positivo: SUPER_ADMIN no tiene esta restricción."""
        respuesta = client.get("/api/usuarios", headers=token_admin)
        assert respuesta.status_code == 200
        correos = [u["email"] for u in respuesta.get_json()]
        assert "recep@prueba.com" in correos
        assert "admin.sede2@prueba.com" in correos

    def test_super_admin_ve_usuarios_de_todas_las_sedes(
        self, client, token_admin, usuario_admin, usuario_recepcionista, usuario_admin_sede2
    ):
        """SUPER_ADMIN no tiene restricción de sede (control positivo)."""
        respuesta = client.get("/api/usuarios", headers=token_admin)
        assert respuesta.status_code == 200
        correos = [u["email"] for u in respuesta.get_json()]
        assert "recep@prueba.com" in correos
        assert "admin.sede2@prueba.com" in correos


class TestAislamientoPedidosPorSede:
    """
    RF-PED-04/07: un ADMIN_SEDE/COCINA no puede cambiar el estado ni ver el
    detalle de un pedido de otra sede (ESC-09). Cobertura adicional a la de
    `test_pedido_routes.py`, agrupada aquí por convención del proyecto.
    """

    def test_admin_sede1_no_puede_cambiar_estado_de_pedido_de_sede2(
        self, client, token_recepcionista, usuario_recepcionista, pedido_pedidos_otra_sede
    ):
        respuesta = client.patch(
            f"/api/pedidos/{pedido_pedidos_otra_sede.id}/estado",
            headers=token_recepcionista,
            json={"estado": "CANCELADO"},
        )
        assert respuesta.status_code == 404

    def test_admin_sede1_no_ve_pedidos_de_sede2_en_el_panel(
        self,
        client,
        token_recepcionista,
        usuario_recepcionista,
        pedido_pedidos,
        pedido_pedidos_otra_sede,
    ):
        respuesta = client.get("/api/admin/pedidos", headers=token_recepcionista)
        ids = [p["id"] for p in respuesta.get_json()]
        assert pedido_pedidos_otra_sede.id not in ids

    def test_super_admin_ve_pedidos_de_cualquier_sede(
        self, client, token_admin, usuario_admin, pedido_pedidos, pedido_pedidos_otra_sede
    ):
        respuesta = client.get("/api/admin/pedidos", headers=token_admin)
        ids = [p["id"] for p in respuesta.get_json()]
        assert pedido_pedidos.id in ids
        assert pedido_pedidos_otra_sede.id in ids


class TestAislamientoDashboardYConfiguracion:
    """GET /api/admin/dashboard y /api/admin/configuracion respetan la sede."""

    def test_dashboard_admin_sede_no_lanza_error(
        self, client, token_recepcionista, usuario_recepcionista
    ):
        """El dashboard filtrado por sede debe responder 200 (no debe fallar)."""
        respuesta = client.get("/api/admin/dashboard", headers=token_recepcionista)
        assert respuesta.status_code == 200

    def test_configuracion_admin_sede_no_pisa_la_global(
        self, client, token_admin, usuario_admin, token_recepcionista, usuario_recepcionista
    ):
        """
        Un override de configuración guardado por un ADMIN_SEDE no debe
        afectar el valor global que ve el SUPER_ADMIN.
        """
        respuesta = client.put(
            "/api/admin/configuracion",
            headers=token_recepcionista,
            json={"clave": "moneda", "valor": "USD"},
        )
        assert respuesta.status_code == 200

        respuesta_sede = client.get("/api/admin/configuracion", headers=token_recepcionista)
        assert respuesta_sede.get_json().get("moneda") == "USD"

        respuesta_global = client.get("/api/admin/configuracion", headers=token_admin)
        assert respuesta_global.get_json().get("moneda") != "USD"
