# =============================================================================
# backend/tests/unit/test_auth_service.py
# Pruebas unitarias del servicio de autenticación
# Pollería Leña y Carbón — IS-489 UNSCH 2026
# =============================================================================

import pytest
from flask_jwt_extended import decode_token

from app.services.auth_service import (
    autenticar_usuario,
    cambiar_password,
    crear_usuario,
    cambiar_estado_usuario,
    registrar_cliente,
    refrescar_token,
)
from app.utils.exceptions import ServiceError


class TestAutenticarUsuario:
    """Pruebas para la función autenticar_usuario()."""

    def test_login_exitoso_admin(self, app, usuario_admin):
        """Debe retornar token JWT y datos del usuario admin."""
        with app.app_context():
            resultado = autenticar_usuario("admin@prueba.com", "Admin123!")
            assert "access_token" in resultado
            assert resultado["usuario"]["email"] == "admin@prueba.com"
            assert resultado["usuario"]["rol"] == "SUPER_ADMIN"

    def test_login_exitoso_recepcionista(self, app, usuario_recepcionista):
        """Debe retornar token JWT para el recepcionista."""
        with app.app_context():
            resultado = autenticar_usuario("recep@prueba.com", "Recep123!")
            assert "access_token" in resultado
            assert resultado["usuario"]["rol"] == "ADMIN_SEDE"

    def test_login_password_incorrecto(self, app, usuario_admin):
        """Debe lanzar ServiceError 401 con password incorrecto."""
        with app.app_context():
            with pytest.raises(ServiceError) as exc:
                autenticar_usuario("admin@prueba.com", "passwordMalo")
            assert exc.value.status_code == 401

    def test_login_email_inexistente(self, app):
        """Debe lanzar ServiceError 401 con email inexistente."""
        with app.app_context():
            with pytest.raises(ServiceError) as exc:
                autenticar_usuario("noexiste@prueba.com", "cualquier")
            assert exc.value.status_code == 401

    def test_login_cuenta_inactiva(self, app, usuario_inactivo):
        """Debe lanzar ServiceError 403 con cuenta desactivada."""
        with app.app_context():
            with pytest.raises(ServiceError) as exc:
                autenticar_usuario("inactivo@prueba.com", "Pass123!")
            assert exc.value.status_code == 403

    def test_login_retorna_id_usuario(self, app, usuario_admin):
        """El resultado debe incluir el ID del usuario."""
        with app.app_context():
            resultado = autenticar_usuario("admin@prueba.com", "Admin123!")
            assert "id" in resultado["usuario"]
            assert isinstance(resultado["usuario"]["id"], int)


class TestCambiarPassword:
    """Pruebas para la función cambiar_password()."""

    def test_cambiar_password_exitoso(self, app, usuario_admin):
        """Debe cambiar la contraseña correctamente."""
        with app.app_context():
            # Obtener ID dentro del contexto
            from app.models.usuario import Usuario

            admin = Usuario.query.filter_by(email="admin@prueba.com").first()
            cambiar_password(admin.id, "Admin123!", "NuevoPass123!")
            # Verificar que la nueva contraseña funciona
            resultado = autenticar_usuario("admin@prueba.com", "NuevoPass123!")
            assert "access_token" in resultado

    def test_cambiar_password_actual_incorrecta(self, app, usuario_admin):
        """Debe lanzar ServiceError 400 si la contraseña actual es incorrecta."""
        with app.app_context():
            from app.models.usuario import Usuario

            admin = Usuario.query.filter_by(email="admin@prueba.com").first()
            with pytest.raises(ServiceError) as exc:
                cambiar_password(admin.id, "passwordMalo", "NuevoPass123!")
            assert exc.value.status_code == 400

    def test_cambiar_password_usuario_inexistente(self, app):
        """Debe lanzar ServiceError 404 si el usuario no existe."""
        with app.app_context():
            with pytest.raises(ServiceError) as exc:
                cambiar_password(9999, "cualquier", "nueva")
            assert exc.value.status_code == 404


class TestCrearUsuario:
    """Pruebas para la función crear_usuario() — RF-AUT-08, HU-05."""

    def test_crear_usuario_exitoso(self, app, sede_demo):
        """Debe crear un ADMIN_SEDE correctamente cuando se indica sede_id."""
        with app.app_context():
            datos = {
                "nombre": "Nuevo Staff",
                "email": "nuevo@prueba.com",
                "password": "Pass123!",
                "rol": "ADMIN_SEDE",
                "sede_id": sede_demo.id,
            }
            resultado = crear_usuario(datos)
            assert resultado["email"] == "nuevo@prueba.com"
            assert resultado["rol"] == "ADMIN_SEDE"
            assert resultado["sede_id"] == sede_demo.id

    def test_crear_usuario_email_duplicado(self, app, usuario_admin):
        """Debe lanzar ServiceError 409 con email duplicado."""
        with app.app_context():
            datos = {
                "nombre": "Otro Admin",
                "email": "admin@prueba.com",
                "password": "Pass123!",
                "rol": "SUPER_ADMIN",
            }
            with pytest.raises(ServiceError) as exc:
                crear_usuario(datos)
            assert exc.value.status_code == 409

    def test_crear_admin_sede_sin_sede_falla(self, app):
        """HU-05 CA1: ADMIN_SEDE sin sede_id no se guarda."""
        with app.app_context():
            from app.models.usuario import Usuario

            datos = {
                "nombre": "Admin Sin Sede",
                "email": "sinsede@prueba.com",
                "password": "Pass123!",
                "rol": "ADMIN_SEDE",
            }
            with pytest.raises(ServiceError) as exc:
                crear_usuario(datos)
            assert exc.value.status_code == 400
            assert Usuario.query.filter_by(email="sinsede@prueba.com").first() is None

    def test_crear_cocina_sin_sede_falla(self, app):
        """HU-05 CA1: COCINA sin sede_id no se guarda."""
        with app.app_context():
            datos = {
                "nombre": "Cocina Sin Sede",
                "email": "cocinasinsede@prueba.com",
                "password": "Pass123!",
                "rol": "COCINA",
            }
            with pytest.raises(ServiceError) as exc:
                crear_usuario(datos)
            assert exc.value.status_code == 400

    def test_segunda_cocina_activa_misma_sede_falla_con_error_claro(self, app, sede_demo):
        """HU-05 CA3: una segunda cuenta COCINA activa en la misma sede se rechaza (no 500)."""
        with app.app_context():
            crear_usuario({
                "nombre": "Cocina Uno",
                "email": "cocina1@prueba.com",
                "password": "Pass123!",
                "rol": "COCINA",
                "sede_id": sede_demo.id,
            })

            with pytest.raises(ServiceError) as exc:
                crear_usuario({
                    "nombre": "Cocina Dos",
                    "email": "cocina2@prueba.com",
                    "password": "Pass123!",
                    "rol": "COCINA",
                    "sede_id": sede_demo.id,
                })
            assert exc.value.status_code == 409
            assert "cocina" in exc.value.message.lower()

    def test_cocina_en_otra_sede_no_falla(self, app, sede_demo, sede_otra):
        """Dos cuentas COCINA activas en sedes distintas sí son válidas."""
        with app.app_context():
            crear_usuario({
                "nombre": "Cocina Sede 1",
                "email": "cocina.sede1@prueba.com",
                "password": "Pass123!",
                "rol": "COCINA",
                "sede_id": sede_demo.id,
            })
            resultado = crear_usuario({
                "nombre": "Cocina Sede 2",
                "email": "cocina.sede2@prueba.com",
                "password": "Pass123!",
                "rol": "COCINA",
                "sede_id": sede_otra.id,
            })
            assert resultado["sede_id"] == sede_otra.id


class TestCambiarEstadoUsuario:
    """Pruebas para activar y desactivar usuarios."""

    def test_desactivar_usuario(self, app, usuario_recepcionista):
        """Debe desactivar un usuario correctamente."""
        with app.app_context():
            from app.models.usuario import Usuario

            recep = Usuario.query.filter_by(email="recep@prueba.com").first()
            cambiar_estado_usuario(recep.id, False, confirmar_sin_admin=True)  # único administrador de su sede
            with pytest.raises(ServiceError) as exc:
                autenticar_usuario("recep@prueba.com", "Recep123!")
            assert exc.value.status_code == 403

    def test_activar_usuario(self, app, usuario_inactivo):
        """Debe activar un usuario inactivo correctamente."""
        with app.app_context():
            from app.models.usuario import Usuario

            inactivo = Usuario.query.filter_by(email="inactivo@prueba.com").first()
            cambiar_estado_usuario(inactivo.id, True)
            resultado = autenticar_usuario("inactivo@prueba.com", "Pass123!")
            assert "access_token" in resultado


class TestObtenerPerfil:
    """Pruebas para obtener_perfil() — líneas 72-73."""

    def test_obtener_perfil_exitoso(self, app, usuario_admin):
        """Debe retornar perfil del usuario."""
        with app.app_context():
            from app.models.usuario import Usuario
            from app.services.auth_service import obtener_perfil

            admin = Usuario.query.filter_by(email="admin@prueba.com").first()
            resultado = obtener_perfil(admin.id)
            assert resultado["email"] == "admin@prueba.com"
            assert resultado["rol"] == "SUPER_ADMIN"

    def test_obtener_perfil_inexistente(self, app):
        """Debe lanzar ServiceError 404 si no existe."""
        with app.app_context():
            from app.services.auth_service import obtener_perfil

            with pytest.raises(ServiceError) as exc:
                obtener_perfil(9999)
            assert exc.value.status_code == 404


class TestListarUsuarios:
    """Pruebas para listar_usuarios() — líneas 116-129."""

    def test_listar_usuarios_vacio(self, app):
        """Debe retornar lista vacía si no hay usuarios."""
        with app.app_context():
            from app.services.auth_service import listar_usuarios

            resultado = listar_usuarios()
            assert isinstance(resultado, list)

    def test_listar_usuarios_con_datos(self, app, usuario_admin, usuario_recepcionista):
        """Debe retornar lista con usuarios."""
        with app.app_context():
            from app.services.auth_service import listar_usuarios

            resultado = listar_usuarios()
            assert len(resultado) >= 2

    def test_actualizar_usuario_exitoso(self, app, usuario_admin):
        """Debe actualizar nombre del usuario."""
        with app.app_context():
            from app.models.usuario import Usuario
            from app.services.auth_service import actualizar_usuario

            admin = Usuario.query.filter_by(email="admin@prueba.com").first()
            resultado = actualizar_usuario(admin.id, {"nombre": "Admin Actualizado"})
            assert resultado["nombre"] == "Admin Actualizado"

    def test_actualizar_usuario_inexistente(self, app):
        """Debe lanzar ServiceError 404 si no existe."""
        with app.app_context():
            from app.services.auth_service import actualizar_usuario

            with pytest.raises(ServiceError) as exc:
                actualizar_usuario(9999, {"nombre": "Test"})
            assert exc.value.status_code == 404


class TestJWTIncluyeSedeId:
    """Paso 2 — el access token debe incluir `rol` y `sede_id` (RF-AUT-02)."""

    def test_login_super_admin_sede_id_nulo(self, app, usuario_admin):
        """SUPER_ADMIN no tiene sede: sede_id debe ser None en la respuesta y en el JWT."""
        with app.app_context():
            resultado = autenticar_usuario("admin@prueba.com", "Admin123!")
            assert resultado["usuario"]["sede_id"] is None

            claims = decode_token(resultado["access_token"])
            assert claims["rol"] == "SUPER_ADMIN"
            assert claims["sede_id"] is None

    def test_login_admin_sede_incluye_su_sede(self, app, usuario_recepcionista, sede_demo):
        """ADMIN_SEDE debe llevar su sede_id tanto en la respuesta como en el JWT."""
        with app.app_context():
            resultado = autenticar_usuario("recep@prueba.com", "Recep123!")
            assert resultado["usuario"]["sede_id"] == sede_demo.id

            claims = decode_token(resultado["access_token"])
            assert claims["rol"] == "ADMIN_SEDE"
            assert claims["sede_id"] == sede_demo.id

    def test_login_incluye_refresh_token(self, app, usuario_admin):
        """RF-AUT-03: la respuesta de login debe incluir un refresh_token."""
        with app.app_context():
            resultado = autenticar_usuario("admin@prueba.com", "Admin123!")
            assert "refresh_token" in resultado

            claims = decode_token(resultado["refresh_token"])
            assert claims["type"] == "refresh"
            assert claims["rol"] == "SUPER_ADMIN"


class TestRegistrarCliente:
    """Paso 3 — registrar_cliente() (RF-AUT-01, HU-01)."""

    def test_registro_exitoso_crea_cliente_con_sesion(self, app):
        """CA1: se crea la cuenta con rol CLIENTE y queda con sesión iniciada."""
        with app.app_context():
            datos = {
                "nombre": "Cliente Nuevo",
                "email": "cliente@prueba.com",
                "telefono": "987000111",
                "password": "Cliente123!",
            }
            resultado = registrar_cliente(datos)
            assert "access_token" in resultado
            assert "refresh_token" in resultado
            assert resultado["usuario"]["rol"] == "CLIENTE"
            assert resultado["usuario"]["sede_id"] is None
            assert resultado["usuario"]["email"] == "cliente@prueba.com"

    def test_registro_email_duplicado_no_crea_cuenta(self, app, usuario_admin):
        """CA2: correo ya registrado -> error, no se crea la cuenta."""
        with app.app_context():
            from app.models.usuario import Usuario

            total_antes = Usuario.query.count()
            datos = {
                "nombre": "Impostor",
                "email": "admin@prueba.com",
                "password": "Cliente123!",
            }
            with pytest.raises(ServiceError) as exc:
                registrar_cliente(datos)
            assert exc.value.status_code == 409
            assert Usuario.query.count() == total_antes

    def test_registro_nuevo_cliente_no_puede_elegir_rol_ni_sede(self, app, sede_demo):
        """El registro público siempre crea CLIENTE, sin importar qué envíe el cliente."""
        with app.app_context():
            datos = {
                "nombre": "Cliente Malicioso",
                "email": "malicioso@prueba.com",
                "password": "Cliente123!",
                "rol": "SUPER_ADMIN",
                "sede_id": sede_demo.id,
            }
            resultado = registrar_cliente(datos)
            assert resultado["usuario"]["rol"] == "CLIENTE"
            assert resultado["usuario"]["sede_id"] is None


class TestRefrescarToken:
    """Paso 3 — refrescar_token() (RF-AUT-03, HU-03 CA1)."""

    def test_refrescar_token_usuario_activo(self, app, usuario_admin):
        with app.app_context():
            from app.models.usuario import Usuario

            admin = Usuario.query.filter_by(email="admin@prueba.com").first()
            resultado = refrescar_token(admin.id)
            assert "access_token" in resultado

            claims = decode_token(resultado["access_token"])
            assert claims["type"] == "access"
            assert claims["rol"] == "SUPER_ADMIN"

    def test_refrescar_token_usuario_desactivado_falla(self, app, usuario_recepcionista):
        """Si la cuenta se desactivó después de emitido el refresh token, se niega el acceso."""
        with app.app_context():
            from app.models.usuario import Usuario

            recep = Usuario.query.filter_by(email="recep@prueba.com").first()
            cambiar_estado_usuario(recep.id, False, confirmar_sin_admin=True)  # único administrador de su sede

            with pytest.raises(ServiceError) as exc:
                refrescar_token(recep.id)
            assert exc.value.status_code == 403
