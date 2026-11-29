# =============================================================================
# backend/tests/integration/test_auth_routes.py
# Pruebas de integración — endpoints /api/auth
# Pollería Leña y Carbón — IS-489 UNSCH 2026
# =============================================================================

import pytest


class TestRegistroEndpoint:
    """Pruebas de integración para POST /api/auth/registro (RF-AUT-01, HU-01)."""

    def test_registro_exitoso(self, client):
        """CA1: crea la cuenta CLIENTE y queda con sesión iniciada."""
        respuesta = client.post(
            "/api/auth/registro",
            json={
                "nombre": "Cliente Nuevo",
                "email": "clientenuevo@prueba.com",
                "telefono": "987222333",
                "password": "Cliente123!",
            },
        )
        assert respuesta.status_code == 201
        datos = respuesta.get_json()
        assert "access_token" in datos
        assert "refresh_token" in datos
        assert datos["usuario"]["rol"] == "CLIENTE"

    def test_registro_email_duplicado(self, client, usuario_admin):
        """CA2: correo ya registrado -> error, sin crear la cuenta."""
        respuesta = client.post(
            "/api/auth/registro",
            json={
                "nombre": "Impostor",
                "email": "admin@prueba.com",
                "password": "Cliente123!",
            },
        )
        assert respuesta.status_code == 409
        assert "error" in respuesta.get_json()

    def test_registro_password_corta(self, client):
        """CA3: contraseña de menos de 8 caracteres se rechaza con mensaje claro."""
        respuesta = client.post(
            "/api/auth/registro",
            json={
                "nombre": "Cliente Corto",
                "email": "corto@prueba.com",
                "password": "abc123",
            },
        )
        assert respuesta.status_code == 400
        assert "detalles" in respuesta.get_json()

    def test_registro_datos_faltantes(self, client):
        """Debe retornar 400 con body incompleto."""
        respuesta = client.post("/api/auth/registro", json={"nombre": "Solo Nombre"})
        assert respuesta.status_code == 400


class TestRefreshEndpoint:
    """Pruebas de integración para POST /api/auth/refresh (RF-AUT-03, HU-03 CA1)."""

    def test_refresh_con_token_valido(self, client, usuario_admin):
        login = client.post(
            "/api/auth/login",
            json={"email": "admin@prueba.com", "password": "Admin123!"},
        )
        refresh_token = login.get_json()["refresh_token"]

        respuesta = client.post(
            "/api/auth/refresh",
            headers={"Authorization": f"Bearer {refresh_token}"},
        )
        assert respuesta.status_code == 200
        assert "access_token" in respuesta.get_json()

    def test_refresh_con_access_token_falla(self, client, token_admin):
        """Un access token no debe servir en /refresh (solo refresh tokens)."""
        respuesta = client.post("/api/auth/refresh", headers=token_admin)
        assert respuesta.status_code == 401

    def test_refresh_sin_token(self, client):
        respuesta = client.post("/api/auth/refresh")
        assert respuesta.status_code == 401

    def test_refresh_con_token_revocado_falla(self, client, usuario_admin):
        """Al cerrar sesión indicando el refresh_token, este también queda revocado."""
        login = client.post(
            "/api/auth/login",
            json={"email": "admin@prueba.com", "password": "Admin123!"},
        )
        datos_login = login.get_json()
        access_token = datos_login["access_token"]
        refresh_token = datos_login["refresh_token"]

        respuesta_logout = client.post(
            "/api/auth/logout",
            headers={"Authorization": f"Bearer {access_token}"},
            json={"refresh_token": refresh_token},
        )
        assert respuesta_logout.status_code == 200

        respuesta = client.post(
            "/api/auth/refresh",
            headers={"Authorization": f"Bearer {refresh_token}"},
        )
        assert respuesta.status_code == 401


    def test_logout_no_revoca_refresh_de_otra_cuenta(self, client, token_admin, usuario_recepcionista):
        login = client.post("/api/auth/login", json={"email": "recep@prueba.com", "password": "Recep123!"})
        assert login.status_code == 200
        refresh_ajeno = login.get_json()["refresh_token"]
        respuesta = client.post("/api/auth/logout", headers=token_admin, json={"refresh_token": refresh_ajeno})

        assert respuesta.status_code == 200
        assert client.get("/api/auth/perfil", headers=token_admin).status_code == 401
        assert client.post("/api/auth/refresh", headers={"Authorization": f"Bearer {refresh_ajeno}"}).status_code == 200

    def test_login_y_refresh_no_permiten_cache(self, client, usuario_admin):
        login = client.post("/api/auth/login", json={"email": "admin@prueba.com", "password": "Admin123!"})
        assert login.status_code == 200
        assert login.headers["Cache-Control"] == "no-store"
        refresh = login.get_json()["refresh_token"]
        respuesta = client.post("/api/auth/refresh", headers={"Authorization": f"Bearer {refresh}"})
        assert respuesta.status_code == 200
        assert respuesta.headers["Cache-Control"] == "no-store"

    def test_error_jwt_no_expone_detalles_del_decodificador(self, client):
        respuesta = client.post("/api/auth/refresh", headers={"Authorization": "Bearer token-ficticio"})
        assert respuesta.status_code == 401
        assert respuesta.get_json() == {"error": "Token inválido."}


class TestLoginEndpoint:
    """Pruebas de integración para POST /api/auth/login."""

    def test_login_exitoso_admin(self, client, usuario_admin):
        """Debe retornar token JWT con credenciales válidas."""
        respuesta = client.post(
            "/api/auth/login",
            json={"email": "admin@prueba.com", "password": "Admin123!"},
        )
        assert respuesta.status_code == 200
        datos = respuesta.get_json()
        assert "access_token" in datos
        assert datos["usuario"]["rol"] == "SUPER_ADMIN"

    def test_login_exitoso_recepcionista(self, client, usuario_recepcionista):
        """Recepcionista debe poder iniciar sesión."""
        respuesta = client.post(
            "/api/auth/login",
            json={"email": "recep@prueba.com", "password": "Recep123!"},
        )
        assert respuesta.status_code == 200
        datos = respuesta.get_json()
        assert datos["usuario"]["rol"] == "ADMIN_SEDE"

    def test_login_credenciales_invalidas(self, client, usuario_admin):
        """Debe retornar 401 con credenciales incorrectas."""
        respuesta = client.post(
            "/api/auth/login",
            json={"email": "admin@prueba.com", "password": "wrongpassword"},
        )
        assert respuesta.status_code == 401
        assert "error" in respuesta.get_json()

    def test_login_email_inexistente(self, client):
        """Debe retornar 401 con email que no existe."""
        respuesta = client.post(
            "/api/auth/login",
            json={"email": "noexiste@prueba.com", "password": "cualquier"},
        )
        assert respuesta.status_code == 401

    def test_login_cuenta_inactiva(self, client, usuario_inactivo):
        """Debe retornar 403 con cuenta desactivada."""
        respuesta = client.post(
            "/api/auth/login",
            json={"email": "inactivo@prueba.com", "password": "Pass123!"},
        )
        assert respuesta.status_code == 403

    def test_login_datos_faltantes(self, client):
        """Debe retornar 400 con body vacío."""
        respuesta = client.post("/api/auth/login", json={})
        assert respuesta.status_code == 400


class TestLogoutEndpoint:
    """Pruebas de integración para POST /api/auth/logout."""

    def test_logout_exitoso(self, client, token_admin):
        """Debe cerrar sesión con token válido."""
        respuesta = client.post("/api/auth/logout", headers=token_admin)
        assert respuesta.status_code == 200
        assert "message" in respuesta.get_json()

    def test_logout_sin_token(self, client):
        """Debe retornar 401 sin token."""
        respuesta = client.post("/api/auth/logout")
        assert respuesta.status_code == 401

    def test_token_revocado_no_sirve_tras_logout(self, client, token_admin):
        """
        Paso 2: la revocación ahora vive en Redis (jwt:revocado:{jti}). Tras
        cerrar sesión, el mismo token debe ser rechazado en un endpoint
        protegido (RF-AUT-04).
        """
        client.post("/api/auth/logout", headers=token_admin)
        respuesta = client.get("/api/auth/perfil", headers=token_admin)
        assert respuesta.status_code == 401


class TestPerfilEndpoint:
    """Pruebas de integración para GET /api/auth/perfil."""

    def test_perfil_exitoso(self, client, token_admin, usuario_admin):
        """Debe retornar perfil del usuario autenticado."""
        respuesta = client.get("/api/auth/perfil", headers=token_admin)
        assert respuesta.status_code == 200
        datos = respuesta.get_json()
        assert "email" in datos
        assert "rol" in datos

    def test_perfil_sin_token(self, client):
        """Debe retornar 401 sin token."""
        respuesta = client.get("/api/auth/perfil")
        assert respuesta.status_code == 401


class TestCambiarPasswordEndpoint:
    """Pruebas de integración para PUT /api/auth/cambiar-password."""

    def test_cambiar_password_exitoso(self, client, token_admin, usuario_admin):
        """Debe cambiar contraseña correctamente."""
        respuesta = client.put(
            "/api/auth/cambiar-password",
            headers=token_admin,
            json={"password_actual": "Admin123!", "password_nueva": "NuevoPass123!"},
        )
        assert respuesta.status_code == 200

    def test_cambiar_password_actual_incorrecta(
        self, client, token_admin, usuario_admin
    ):
        """Debe retornar 400 con contraseña actual incorrecta."""
        respuesta = client.put(
            "/api/auth/cambiar-password",
            headers=token_admin,
            json={"password_actual": "incorrecta", "password_nueva": "NuevoPass123!"},
        )
        assert respuesta.status_code == 400

    def test_cambiar_password_sin_token(self, client):
        """Debe retornar 401 sin token."""
        respuesta = client.put(
            "/api/auth/cambiar-password",
            json={"password_actual": "Admin123!", "password_nueva": "NuevoPass123!"},
        )
        assert respuesta.status_code == 401
