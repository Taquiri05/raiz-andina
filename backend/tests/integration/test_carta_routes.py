# =============================================================================
# backend/tests/integration/test_carta_routes.py
# Pruebas de integración — endpoints /api/categorias y /api/platillos
# Pollería Leña y Carbón — IS-489 UNSCH 2026
# =============================================================================

import io

import pytest


class TestCategoriasEndpoint:
    """Pruebas para /api/categorias."""

    def test_listar_categorias_publico(self, client, categoria_pollos):
        """Debe listar categorías sin autenticación."""
        respuesta = client.get("/api/categorias")
        assert respuesta.status_code == 200
        assert isinstance(respuesta.get_json(), list)

    def test_listar_categorias_vacio(self, client):
        """Debe retornar lista vacía si no hay categorías."""
        respuesta = client.get("/api/categorias")
        assert respuesta.status_code == 200
        assert respuesta.get_json() == []

    def test_crear_categoria_exitosa(self, client, token_admin, usuario_admin, sede_demo):
        """Admin debe poder crear categoría."""
        respuesta = client.post(
            "/api/categorias",
            headers=token_admin,
            json={"nombre": "Ensaladas", "descripcion": "Ensaladas frescas", "sede_id": sede_demo.id},
        )
        assert respuesta.status_code == 201
        assert respuesta.get_json()["nombre"] == "Ensaladas"

    def test_crear_categoria_sin_token(self, client):
        """Debe retornar 401 sin token."""
        respuesta = client.post("/api/categorias", json={"nombre": "Test"})
        assert respuesta.status_code == 401

    def test_crear_categoria_duplicada(
        self, client, token_admin, usuario_admin, sede_demo
    ):
        """Debe retornar 409 con nombre duplicado en la misma sede (sin distinguir mayúsculas)."""
        cuerpo = {"nombre": "Pollos a la Brasa", "sede_id": sede_demo.id}
        assert client.post("/api/categorias", headers=token_admin, json=cuerpo).status_code == 201
        respuesta = client.post(
            "/api/categorias", headers=token_admin, json={**cuerpo, "nombre": "pollos a la brasa"}
        )
        assert respuesta.status_code == 409
        assert respuesta.get_json()["codigo"] == "CATEGORIA_DUPLICADA"

    def test_actualizar_categoria_exitosa(
        self, client, token_admin, usuario_admin, categoria_pollos
    ):
        """Admin debe poder actualizar categoría."""
        with client.application.app_context():
            from app.models.categoria import Categoria

            cat = Categoria.query.filter_by(nombre="Pollos a la Brasa").first()
            respuesta = client.put(
                f"/api/categorias/{cat.id}",
                headers=token_admin,
                json={"nombre": "Pollos Especiales"},
            )
        assert respuesta.status_code == 200

    def test_eliminar_categoria_sin_platillos(
        self, client, token_admin, usuario_admin, session
    ):
        """Admin debe poder eliminar categoría vacía."""
        with client.application.app_context():
            from app.models.categoria import Categoria

            cat = Categoria(nombre="Temporal", descripcion="", activo=True)
            session.add(cat)
            session.commit()
            cat_id = cat.id
            respuesta = client.delete(f"/api/categorias/{cat_id}", headers=token_admin)
        assert respuesta.status_code == 200

    def test_eliminar_categoria_con_platillos(
        self, client, token_admin, usuario_admin, categoria_pollos, platillo_visible
    ):
        """Debe retornar 409 al eliminar categoría con platillos activos."""
        with client.application.app_context():
            from app.models.categoria import Categoria

            cat = Categoria.query.filter_by(nombre="Pollos a la Brasa").first()
            respuesta = client.delete(f"/api/categorias/{cat.id}", headers=token_admin)
        assert respuesta.status_code == 409


class TestPlatillosEndpoint:
    """Pruebas para /api/platillos."""

    def test_listar_platillos_publico(self, client, platillo_visible):
        """Debe listar platillos sin autenticación."""
        respuesta = client.get("/api/platillos")
        assert respuesta.status_code == 200
        assert isinstance(respuesta.get_json(), list)

    def test_listar_solo_activos_publico(
        self, client, platillo_visible, platillo_oculto
    ):
        """Carta pública solo debe mostrar platillos activos."""
        respuesta = client.get("/api/platillos")
        assert respuesta.status_code == 200
        nombres = [p["nombre"] for p in respuesta.get_json()]
        assert "1/4 Pollo a la Brasa" in nombres
        assert "Promoción Interna" not in nombres

    def test_crear_platillo_exitoso(
        self, client, token_admin, usuario_admin, categoria_pollos
    ):
        """Admin debe poder crear platillo."""
        with client.application.app_context():
            from app.models.categoria import Categoria

            cat = Categoria.query.filter_by(nombre="Pollos a la Brasa").first()
            respuesta = client.post(
                "/api/platillos",
                headers=token_admin,
                json={
                    "nombre": "Pollo BBQ",
                    "descripcion": "Pollo con salsa BBQ",
                    "precio": 25.00,
                    "categoria_id": cat.id,
                },
            )
        assert respuesta.status_code == 201
        assert respuesta.get_json()["nombre"] == "Pollo BBQ"

    def test_crear_platillo_sin_token(self, client, categoria_pollos):
        """Debe retornar 401 sin token."""
        respuesta = client.post(
            "/api/platillos",
            json={
                "nombre": "Test",
                "precio": 10.00,
                "categoria_id": categoria_pollos.id,
            },
        )
        assert respuesta.status_code == 401

    def test_desactivar_platillo(
        self, client, token_admin, usuario_admin, platillo_visible
    ):
        """Admin debe poder desactivar platillo."""
        with client.application.app_context():
            from app.models.producto import Producto

            plat = Producto.query.get(platillo_visible.id)
            respuesta = client.patch(
                f"/api/platillos/{plat.id}/estado",
                headers=token_admin,
                json={"activo": False},
            )
        assert respuesta.status_code == 200

    def test_desactivar_platillo_sin_token(self, client):
        """Debe retornar 401 sin token."""
        respuesta = client.patch("/api/platillos/1/estado", json={"activo": False})
        assert respuesta.status_code == 401

    def test_actualizar_platillo_exitoso(
        self, client, token_admin, usuario_admin, platillo_visible
    ):
        """Admin debe poder actualizar precio del platillo."""
        with client.application.app_context():
            from app.models.producto import Producto

            plat = Producto.query.get(platillo_visible.id)
            respuesta = client.put(
                f"/api/platillos/{plat.id}", headers=token_admin, json={"precio": 45.00}
            )
        assert respuesta.status_code == 200

    def test_crear_platillo_nombre_duplicado_misma_sede(
        self, client, token_admin, usuario_admin, categoria_pollos, platillo_visible, sede_demo
    ):
        """RF-MEN-03: nombre duplicado en la misma sede -> 409, no 500."""
        respuesta = client.post(
            "/api/platillos",
            headers=token_admin,
            json={
                "nombre": platillo_visible.nombre,
                "precio": 20.00,
                "categoria_id": categoria_pollos.id,
                "sede_id": sede_demo.id,
            },
        )
        assert respuesta.status_code == 409


class TestCartaPorSede:
    """RF-MEN-00/01/02: selección de sede y carta agrupada por categoría."""

    def test_categorias_filtra_carta_por_sede(
        self, client, categoria_pollos, platillo_visible, platillo_otra_sede, sede_demo
    ):
        respuesta = client.get(f"/api/categorias?sede_id={sede_demo.id}")
        assert respuesta.status_code == 200
        nombres = [p["nombre"] for c in respuesta.get_json() for p in c["platillos"]]
        assert "1/4 Pollo a la Brasa" in nombres
        assert "Especialidad Sede 2" not in nombres

    def test_producto_en_carta_incluye_disponibilidad(
        self, client, categoria_pollos, platillo_visible, sede_demo
    ):
        respuesta = client.get(f"/api/categorias?sede_id={sede_demo.id}")
        producto = respuesta.get_json()[0]["platillos"][0]
        assert producto["disponible"] is True
        assert "agotado_manual" in producto
        assert "agotado_auto" in producto

    def test_platillos_filtra_por_sede(
        self, client, categoria_pollos, platillo_visible, platillo_otra_sede, sede_otra
    ):
        respuesta = client.get(f"/api/platillos?sede_id={sede_otra.id}")
        nombres = [p["nombre"] for p in respuesta.get_json()]
        assert nombres == ["Especialidad Sede 2"]

    def test_metricas_cache_requieren_rol_administrativo(
        self, client, token_admin, categoria_pollos, platillo_visible, sede_demo
    ):
        assert client.get("/api/carta/cache-metricas").status_code == 401
        client.get(f"/api/categorias?sede_id={sede_demo.id}")
        respuesta = client.get("/api/carta/cache-metricas", headers=token_admin)
        assert respuesta.status_code == 200
        assert respuesta.get_json()["fallos"] == 1


class TestAgotadoEndpoint:
    """RF-MEN-05: marcar/desmarcar producto como agotado manualmente."""

    def test_marcar_agotado_exitoso(self, client, token_admin, usuario_admin, platillo_visible):
        respuesta = client.patch(
            f"/api/platillos/{platillo_visible.id}/agotado",
            headers=token_admin,
            json={"agotado_manual": True},
        )
        assert respuesta.status_code == 200
        assert respuesta.get_json()["agotado_manual"] is True
        assert respuesta.get_json()["disponible"] is False

    def test_marcar_agotado_sin_token(self, client, platillo_visible):
        respuesta = client.patch(
            f"/api/platillos/{platillo_visible.id}/agotado", json={"agotado_manual": True}
        )
        assert respuesta.status_code == 401

    def test_marcar_agotado_datos_invalidos(self, client, token_admin, usuario_admin, platillo_visible):
        respuesta = client.patch(
            f"/api/platillos/{platillo_visible.id}/agotado", headers=token_admin, json={}
        )
        assert respuesta.status_code == 400


class TestSubirImagenEndpoint:
    """RF-MEN-04: subida de foto a Cloudinary (mockeado — no sube imágenes reales)."""

    def test_subir_imagen_exitosa(
        self, client, token_admin, usuario_admin, platillo_visible, monkeypatch
    ):
        monkeypatch.setattr(
            "app.modules.menu.infrastructure.cloudinary_storage.CloudinaryAlmacenamientoImagenes.subir_imagen",
            lambda _self, archivo: ("https://cloudinary.test/foto.jpg", "raiz-andina/productos/abc123"),
        )
        respuesta = client.post(
            f"/api/platillos/{platillo_visible.id}/imagen",
            headers=token_admin,
            data={"imagen": (io.BytesIO(b"contenido-falso"), "foto.jpg", "image/jpeg")},
            content_type="multipart/form-data",
        )
        assert respuesta.status_code == 200
        datos = respuesta.get_json()
        assert datos["imagen_url"] == "https://cloudinary.test/foto.jpg"
        assert datos["imagen_public_id"] == "raiz-andina/productos/abc123"

    def test_subir_imagen_tipo_invalido_no_llama_cloudinary(
        self, client, token_admin, usuario_admin, platillo_visible, monkeypatch
    ):
        """
        La validación de tipo ocurre antes de llamar a Cloudinary. No se
        mockea `cloudinary_service.subir_imagen` aquí a propósito: hacerlo
        reemplazaría también la validación que corre dentro de esa función.
        """
        respuesta = client.post(
            f"/api/platillos/{platillo_visible.id}/imagen",
            headers=token_admin,
            data={"imagen": (io.BytesIO(b"no-es-una-imagen"), "archivo.txt", "text/plain")},
            content_type="multipart/form-data",
        )
        assert respuesta.status_code == 400

    def test_subir_imagen_demasiado_grande(
        self, client, token_admin, usuario_admin, platillo_visible, monkeypatch
    ):
        from app.services.cloudinary_service import TAMANO_MAXIMO_BYTES

        contenido = b"0" * (TAMANO_MAXIMO_BYTES + 1)
        respuesta = client.post(
            f"/api/platillos/{platillo_visible.id}/imagen",
            headers=token_admin,
            data={"imagen": (io.BytesIO(contenido), "foto.jpg", "image/jpeg")},
            content_type="multipart/form-data",
        )
        assert respuesta.status_code == 400

    def test_subir_imagen_sin_token(self, client, platillo_visible):
        respuesta = client.post(
            f"/api/platillos/{platillo_visible.id}/imagen",
            data={"imagen": (io.BytesIO(b"x"), "foto.jpg", "image/jpeg")},
            content_type="multipart/form-data",
        )
        assert respuesta.status_code == 401
