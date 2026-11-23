# =============================================================================
# backend/tests/unit/test_carta_service.py
# Pruebas unitarias del servicio de carta digital
# Pollería Leña y Carbón — IS-489 UNSCH 2026
# =============================================================================

import pytest
from app.services import carta_service
from app.services.carta_service import (
    listar_categorias_publicas,
    listar_categorias_admin,
    crear_categoria,
    actualizar_categoria,
    eliminar_categoria,
    listar_platillos_publicos,
    crear_platillo,
    actualizar_platillo,
    cambiar_visibilidad_platillo,
    marcar_agotado_manual,
    subir_imagen_platillo,
)
from app.utils.exceptions import ServiceError


class TestListarCategorias:
    """Pruebas para listar categorías."""

    def test_listar_categorias_publicas_vacio(self, app):
        """Debe retornar lista vacía si no hay categorías."""
        with app.app_context():
            resultado = listar_categorias_publicas()
            assert isinstance(resultado, list)
            assert len(resultado) == 0

    def test_listar_categorias_publicas_con_datos(self, app, categoria_pollos):
        """Debe retornar solo categorías activas."""
        with app.app_context():
            resultado = listar_categorias_publicas()
            assert len(resultado) >= 1

    def test_listar_categorias_admin(self, app, categoria_pollos):
        """Admin debe ver todas las categorías."""
        with app.app_context():
            resultado = listar_categorias_admin()
            assert len(resultado) >= 1


class TestCrearCategoria:
    """Pruebas para crear_categoria() (las categorías son por sede)."""

    def test_crear_categoria_exitosa(self, app, sede_demo):
        """Debe crear una categoría correctamente."""
        with app.app_context():
            datos = {"nombre": "Ensaladas", "descripcion": "Ensaladas frescas", "sede_id": sede_demo.id}
            resultado = crear_categoria(datos)
            assert resultado["nombre"] == "Ensaladas" and resultado["sede_id"] == sede_demo.id

    def test_crear_categoria_nombre_duplicado(self, app, sede_demo):
        """Debe lanzar ServiceError 409 con nombre duplicado en la misma sede."""
        with app.app_context():
            datos = {"nombre": "Pollos a la Brasa", "sede_id": sede_demo.id}
            crear_categoria(datos)
            with pytest.raises(ServiceError) as exc:
                crear_categoria(datos)
            assert exc.value.status_code == 409

    def test_crear_categoria_sin_descripcion(self, app, sede_demo):
        """Debe crear categoría sin descripción opcional."""
        with app.app_context():
            datos = {"nombre": "Postres", "sede_id": sede_demo.id}
            resultado = crear_categoria(datos)
            assert resultado["nombre"] == "Postres"


class TestActualizarCategoria:
    """Pruebas para actualizar_categoria()."""

    def test_actualizar_categoria_exitosa(self, app, categoria_pollos):
        """Debe actualizar el nombre de la categoría."""
        with app.app_context():
            from app.models.categoria import Categoria

            cat = Categoria.query.filter_by(nombre="Pollos a la Brasa").first()
            resultado = actualizar_categoria(cat.id, {"nombre": "Pollos Especiales"})
            assert resultado["nombre"] == "Pollos Especiales"

    def test_actualizar_categoria_inexistente(self, app):
        """Debe lanzar ServiceError 404 si no existe."""
        with app.app_context():
            with pytest.raises(ServiceError) as exc:
                actualizar_categoria(9999, {"nombre": "Test"})
            assert exc.value.status_code == 404

    def test_actualizar_categoria_nombre_duplicado(self, app, session):
        """Debe lanzar ServiceError 409 con nombre ya existente."""
        with app.app_context():
            from app.models.categoria import Categoria

            # Crear dos categorías
            cat1 = Categoria(nombre="Bebidas", descripcion="", activo=True)
            cat2 = Categoria(nombre="Postres", descripcion="", activo=True)
            session.add_all([cat1, cat2])
            session.commit()
            with pytest.raises(ServiceError) as exc:
                actualizar_categoria(cat2.id, {"nombre": "Bebidas"})
            assert exc.value.status_code == 409


class TestEliminarCategoria:
    """Pruebas para eliminar_categoria()."""

    def test_eliminar_categoria_sin_platillos(self, app, session):
        """Debe eliminar categoría vacía correctamente."""
        with app.app_context():
            from app.models.categoria import Categoria

            cat = Categoria(nombre="Temporal", descripcion="", activo=True)
            session.add(cat)
            session.commit()
            cat_id = cat.id
            eliminar_categoria(cat_id)
            assert session.get(Categoria, cat_id) is None

    def test_eliminar_categoria_con_platillos_activos(
        self, app, categoria_pollos, platillo_visible
    ):
        """Debe lanzar ServiceError 409 si tiene platillos activos (RN-09)."""
        with app.app_context():
            from app.models.categoria import Categoria

            cat = Categoria.query.filter_by(nombre="Pollos a la Brasa").first()
            with pytest.raises(ServiceError) as exc:
                eliminar_categoria(cat.id)
            assert exc.value.status_code == 409

    def test_eliminar_categoria_inexistente(self, app):
        """Debe lanzar ServiceError 404 si no existe."""
        with app.app_context():
            with pytest.raises(ServiceError) as exc:
                eliminar_categoria(9999)
            assert exc.value.status_code == 404


class TestCambiarVisibilidadPlatillo:
    """Pruebas para cambiar_visibilidad_platillo() — función crítica #8."""

    def test_desactivar_platillo_exitoso(self, app, platillo_visible):
        """Debe desactivar un platillo visible."""
        with app.app_context():
            from app.models.producto import Producto

            plat = Producto.query.get(platillo_visible.id)
            cambiar_visibilidad_platillo(plat.id, False)
            plat = Producto.query.get(platillo_visible.id)
            assert plat.activo is False

    def test_activar_platillo_exitoso(self, app, platillo_oculto):
        """Debe activar un platillo oculto."""
        with app.app_context():
            from app.models.producto import Producto

            plat = Producto.query.get(platillo_oculto.id)
            cambiar_visibilidad_platillo(plat.id, True)
            plat = Producto.query.get(platillo_oculto.id)
            assert plat.activo is True

    def test_cambiar_visibilidad_platillo_inexistente(self, app):
        """Debe lanzar ServiceError 404 si el platillo no existe."""
        with app.app_context():
            with pytest.raises(ServiceError) as exc:
                cambiar_visibilidad_platillo(9999, False)
            assert exc.value.status_code == 404

    def test_platillo_oculto_no_aparece_en_carta_publica(self, app, platillo_oculto):
        """Platillo desactivado no debe aparecer en carta pública."""
        with app.app_context():
            resultado = listar_platillos_publicos()
            nombres = [p["nombre"] for p in resultado]
            assert "Promoción Interna" not in nombres


class TestCrearPlatillo:
    """Pruebas para crear_platillo()."""

    def test_crear_platillo_exitoso(self, app, categoria_pollos):
        """Debe crear un platillo correctamente."""
        with app.app_context():
            from app.models.categoria import Categoria

            cat = Categoria.query.filter_by(nombre="Pollos a la Brasa").first()
            datos = {
                "nombre": "Pollo BBQ",
                "descripcion": "Pollo con salsa BBQ",
                "precio": 25.00,
                "categoria_id": cat.id,
            }
            resultado = crear_platillo(datos)
            assert resultado["nombre"] == "Pollo BBQ"
            assert resultado["precio"] == 25.00

    def test_crear_platillo_categoria_inexistente(self, app):
        """Debe lanzar ServiceError 404 con categoría inexistente."""
        with app.app_context():
            datos = {"nombre": "Platillo Test", "precio": 10.00, "categoria_id": 9999}
            with pytest.raises(ServiceError) as exc:
                crear_platillo(datos)
            assert exc.value.status_code == 404


class TestActualizarPlatillo:
    """Pruebas para actualizar_platillo()."""

    def test_actualizar_platillo_exitoso(self, app, platillo_visible):
        """Debe actualizar el precio del platillo."""
        with app.app_context():
            from app.models.producto import Producto

            plat = Producto.query.get(platillo_visible.id)
            resultado = actualizar_platillo(plat.id, {"precio": 45.00})
            assert resultado["precio"] == 45.00

    def test_actualizar_platillo_inexistente(self, app):
        """Debe lanzar ServiceError 404 si no existe."""
        with app.app_context():
            with pytest.raises(ServiceError) as exc:
                actualizar_platillo(9999, {"precio": 10.00})
            assert exc.value.status_code == 404


class TestCartaPorSede:
    """RF-MEN-01/02: carta agrupada por sede, con disponibilidad calculada."""

    def test_listar_categorias_filtra_productos_por_sede(
        self, app, categoria_pollos, platillo_visible, platillo_otra_sede, sede_demo, sede_otra
    ):
        with app.app_context():
            resultado = listar_categorias_publicas(sede_id=sede_demo.id)
            nombres = [p["nombre"] for c in resultado for p in c["platillos"]]
            assert "1/4 Pollo a la Brasa" in nombres
            assert "Especialidad Sede 2" not in nombres

    def test_listar_categorias_sin_sede_incluye_todas(
        self, app, categoria_pollos, platillo_visible, platillo_otra_sede
    ):
        with app.app_context():
            resultado = listar_categorias_publicas()
            nombres = [p["nombre"] for c in resultado for p in c["platillos"]]
            assert "1/4 Pollo a la Brasa" in nombres
            assert "Especialidad Sede 2" in nombres

    def test_producto_disponible_por_defecto(self, app, platillo_visible):
        with app.app_context():
            resultado = listar_categorias_publicas()
            producto = next(
                p for c in resultado for p in c["platillos"] if p["nombre"] == platillo_visible.nombre
            )
            assert producto["disponible"] is True

    def test_producto_agotado_manual_no_disponible(self, app, session, categoria_pollos, sede_demo):
        with app.app_context():
            from app.models.producto import Producto

            platillo = Producto(
                sede_id=sede_demo.id,
                nombre="Agotado Hoy",
                precio=15.00,
                activo=True,
                agotado_manual=True,
                categoria_id=categoria_pollos.id,
            )
            session.add(platillo)
            session.commit()

            resultado = listar_categorias_publicas(sede_id=sede_demo.id)
            producto = next(p for c in resultado for p in c["platillos"] if p["nombre"] == "Agotado Hoy")
            assert producto["agotado_manual"] is True
            assert producto["disponible"] is False


class TestNombreUnicoPorSede:
    """RF-MEN-03: UQ(sede_id, nombre) validado con un error claro, no un 500."""

    def test_crear_platillo_nombre_duplicado_misma_sede_falla(
        self, app, categoria_pollos, platillo_visible, sede_demo
    ):
        with app.app_context():
            datos = {
                "nombre": platillo_visible.nombre,
                "precio": 20.00,
                "categoria_id": categoria_pollos.id,
            }
            with pytest.raises(ServiceError) as exc:
                crear_platillo(datos, sede_id=sede_demo.id)
            assert exc.value.status_code == 409
            assert exc.value.campo == "nombre"

    def test_crear_platillo_mismo_nombre_en_otra_sede_ok(
        self, app, categoria_pollos, platillo_visible, sede_otra
    ):
        with app.app_context():
            datos = {
                "nombre": platillo_visible.nombre,
                "precio": 20.00,
                "categoria_id": categoria_pollos.id,
            }
            resultado = crear_platillo(datos, sede_id=sede_otra.id)
            assert resultado["sede_id"] == sede_otra.id

    def test_actualizar_platillo_nombre_duplicado_misma_sede_falla(
        self, app, session, categoria_pollos, sede_demo
    ):
        with app.app_context():
            from app.models.producto import Producto

            uno = Producto(
                sede_id=sede_demo.id, nombre="Producto Uno", precio=10.00,
                activo=True, categoria_id=categoria_pollos.id,
            )
            dos = Producto(
                sede_id=sede_demo.id, nombre="Producto Dos", precio=12.00,
                activo=True, categoria_id=categoria_pollos.id,
            )
            session.add_all([uno, dos])
            session.commit()

            with pytest.raises(ServiceError) as exc:
                actualizar_platillo(dos.id, {"nombre": "Producto Uno"})
            assert exc.value.status_code == 409


class TestMarcarAgotadoManual:
    """RF-MEN-05: marcar/desmarcar producto como agotado manualmente."""

    def test_marcar_agotado(self, app, platillo_visible):
        with app.app_context():
            resultado = marcar_agotado_manual(platillo_visible.id, True)
            assert resultado["agotado_manual"] is True
            assert resultado["disponible"] is False

    def test_desmarcar_agotado(self, app, session, categoria_pollos, sede_demo):
        with app.app_context():
            from app.models.producto import Producto

            platillo = Producto(
                sede_id=sede_demo.id, nombre="Ya Agotado", precio=10.00,
                activo=True, agotado_manual=True, categoria_id=categoria_pollos.id,
            )
            session.add(platillo)
            session.commit()
            plat_id = platillo.id

            resultado = marcar_agotado_manual(plat_id, False)
            assert resultado["agotado_manual"] is False
            assert resultado["disponible"] is True

    def test_marcar_agotado_platillo_inexistente(self, app):
        with app.app_context():
            with pytest.raises(ServiceError) as exc:
                marcar_agotado_manual(9999, True)
            assert exc.value.status_code == 404

    def test_marcar_agotado_restringido_a_sede_ajena_falla(self, app, platillo_otra_sede, sede_demo):
        """Un ADMIN_SEDE de sede_demo no puede tocar un producto de sede_otra (ESC-09)."""
        with app.app_context():
            with pytest.raises(ServiceError) as exc:
                marcar_agotado_manual(platillo_otra_sede.id, True, sede_id=sede_demo.id)
            assert exc.value.status_code == 404


class TestSubirImagenPlatillo:
    """RF-MEN-04: subida de foto a Cloudinary (mockeado — no sube imágenes reales)."""

    def test_subir_imagen_exitosa(self, app, platillo_visible, monkeypatch):
        monkeypatch.setattr(
            carta_service.cloudinary_service,
            "subir_imagen",
            lambda archivo: ("https://cloudinary.test/nueva.jpg", "pub_nuevo"),
        )
        with app.app_context():
            resultado = subir_imagen_platillo(platillo_visible.id, archivo=object())
            assert resultado["imagen_url"] == "https://cloudinary.test/nueva.jpg"
            assert resultado["imagen_public_id"] == "pub_nuevo"

    def test_subir_imagen_reemplaza_elimina_la_anterior(self, app, session, platillo_visible, monkeypatch):
        with app.app_context():
            from app.models.producto import Producto

            platillo = Producto.query.get(platillo_visible.id)
            platillo.imagen_public_id = "pub_viejo"
            session.commit()

        monkeypatch.setattr(
            carta_service.cloudinary_service,
            "subir_imagen",
            lambda archivo: ("https://cloudinary.test/nueva.jpg", "pub_nuevo"),
        )
        eliminados = []
        monkeypatch.setattr(
            carta_service.cloudinary_service, "eliminar_imagen", lambda public_id: eliminados.append(public_id)
        )

        with app.app_context():
            subir_imagen_platillo(platillo_visible.id, archivo=object())
            assert eliminados == ["pub_viejo"]

    def test_subir_imagen_platillo_inexistente(self, app, monkeypatch):
        monkeypatch.setattr(
            carta_service.cloudinary_service, "subir_imagen", lambda archivo: ("x", "y")
        )
        with app.app_context():
            with pytest.raises(ServiceError) as exc:
                subir_imagen_platillo(9999, archivo=object())
            assert exc.value.status_code == 404

    def test_subir_imagen_restringido_a_sede_ajena_no_llama_cloudinary(
        self, app, platillo_otra_sede, sede_demo, monkeypatch
    ):
        """ESC-09: si la sede no coincide, ni siquiera se debe llamar a Cloudinary."""

        def _fallar_si_se_llama(archivo):
            raise AssertionError("No debía subir la imagen: la sede no coincide.")

        monkeypatch.setattr(carta_service.cloudinary_service, "subir_imagen", _fallar_si_se_llama)
        with app.app_context():
            with pytest.raises(ServiceError) as exc:
                subir_imagen_platillo(platillo_otra_sede.id, archivo=object(), sede_id=sede_demo.id)
            assert exc.value.status_code == 404

    def test_validar_archivo_tipo_invalido(self, app):
        """La validación de tipo/tamaño ocurre antes de llamar a Cloudinary."""
        from app.services.cloudinary_service import _validar_archivo

        archivo = type("Archivo", (), {"filename": "foto.gif", "mimetype": "image/gif"})()
        with pytest.raises(ServiceError) as exc:
            _validar_archivo(archivo)
        assert exc.value.status_code == 400

    def test_validar_archivo_demasiado_grande(self, app):
        import io

        from app.services.cloudinary_service import _validar_archivo, TAMANO_MAXIMO_BYTES

        contenido = io.BytesIO(b"0" * (TAMANO_MAXIMO_BYTES + 1))
        archivo = type(
            "Archivo", (), {"filename": "foto.jpg", "mimetype": "image/jpeg", "stream": contenido}
        )()
        with pytest.raises(ServiceError) as exc:
            _validar_archivo(archivo)
        assert exc.value.status_code == 400
