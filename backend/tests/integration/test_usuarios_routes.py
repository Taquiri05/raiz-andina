# =============================================================================
# backend/tests/integration/test_usuarios_routes.py
# Pruebas de integración — /api/usuarios (RF-AUT-08, HU-05)
# Raíz Andina — IS-489 UNSCH 2026
# =============================================================================
"""
Gestión de cuentas de personal por el Súper Administrador. Ver también
tests/integration/test_rbac_sede.py::TestGestionCuentasSoloSuperAdmin para
la restricción de acceso por rol.
"""


class TestCrearCuentaPersonal:
    def test_crear_admin_sede_con_sede_valida(self, client, token_admin, usuario_admin, sede_demo):
        """HU-05: SUPER_ADMIN crea una cuenta ADMIN_SEDE indicando sede_id."""
        respuesta = client.post(
            "/api/usuarios",
            headers=token_admin,
            json={
                "nombre": "Nuevo Admin Sede",
                "email": "nuevoadminsede@prueba.com",
                "password": "Pass123!",
                "rol": "ADMIN_SEDE",
                "sede_id": sede_demo.id,
            },
        )
        assert respuesta.status_code == 201
        assert respuesta.get_json()["sede_id"] == sede_demo.id

    def test_crear_cocina_con_sede_valida(self, client, token_admin, usuario_admin, sede_demo):
        """HU-05: SUPER_ADMIN crea una cuenta COCINA indicando sede_id."""
        respuesta = client.post(
            "/api/usuarios",
            headers=token_admin,
            json={
                "nombre": "Nueva Cocina",
                "email": "nuevacocina@prueba.com",
                "password": "Pass123!",
                "rol": "COCINA",
                "sede_id": sede_demo.id,
            },
        )
        assert respuesta.status_code == 201
        assert respuesta.get_json()["sede_id"] == sede_demo.id

    def test_crear_admin_sede_sin_sede_no_se_guarda(self, client, token_admin, usuario_admin):
        """HU-05 CA1: sin sede_id, el sistema no guarda la cuenta."""
        respuesta = client.post(
            "/api/usuarios",
            headers=token_admin,
            json={
                "nombre": "Admin Sin Sede",
                "email": "sinsede@prueba.com",
                "password": "Pass123!",
                "rol": "ADMIN_SEDE",
            },
        )
        assert respuesta.status_code == 400
        assert "error" in respuesta.get_json()

        with client.application.app_context():
            from app.models.usuario import Usuario

            assert Usuario.query.filter_by(email="sinsede@prueba.com").first() is None

    def test_crear_cocina_sin_sede_no_se_guarda(self, client, token_admin, usuario_admin):
        """HU-05 CA1: aplica igual a COCINA."""
        respuesta = client.post(
            "/api/usuarios",
            headers=token_admin,
            json={
                "nombre": "Cocina Sin Sede",
                "email": "cocinasinsede@prueba.com",
                "password": "Pass123!",
                "rol": "COCINA",
            },
        )
        assert respuesta.status_code == 400

    def test_segunda_cocina_activa_en_misma_sede_da_error_claro_no_500(
        self, client, token_admin, usuario_admin, sede_demo
    ):
        """HU-05 CA3: la segunda COCINA activa en la misma sede se rechaza con 409, no 500."""
        primera = client.post(
            "/api/usuarios",
            headers=token_admin,
            json={
                "nombre": "Cocina Uno",
                "email": "cocinauno@prueba.com",
                "password": "Pass123!",
                "rol": "COCINA",
                "sede_id": sede_demo.id,
            },
        )
        assert primera.status_code == 201

        segunda = client.post(
            "/api/usuarios",
            headers=token_admin,
            json={
                "nombre": "Cocina Dos",
                "email": "cocinados@prueba.com",
                "password": "Pass123!",
                "rol": "COCINA",
                "sede_id": sede_demo.id,
            },
        )
        assert segunda.status_code == 409
        assert "error" in segunda.get_json()

    def test_cliente_sin_sede_si_se_guarda(self, client, token_admin, usuario_admin):
        """El requisito de sede es solo para ADMIN_SEDE/COCINA, no para CLIENTE."""
        respuesta = client.post(
            "/api/usuarios",
            headers=token_admin,
            json={
                "nombre": "Cliente Staff",
                "email": "clientestaff@prueba.com",
                "password": "Pass123!",
                "rol": "CLIENTE",
            },
        )
        assert respuesta.status_code == 201


class TestDesactivarCuenta:
    def test_desactivar_cuenta_bloquea_su_login(
        self, client, token_admin, usuario_admin, usuario_recepcionista
    ):
        """HU-05 CA2: una cuenta desactivada no puede iniciar sesión."""
        with client.application.app_context():
            from app.models.usuario import Usuario

            recep = Usuario.query.filter_by(email="recep@prueba.com").first()
            recep_id = recep.id

        respuesta = client.patch(
            f"/api/usuarios/{recep_id}/estado",
            headers=token_admin,
            json={"activo": False, "confirmar_sin_admin": True},  # es el único administrador de su sede
        )
        assert respuesta.status_code == 200

        login = client.post(
            "/api/auth/login",
            json={"email": "recep@prueba.com", "password": "Recep123!"},
        )
        assert login.status_code == 403

    def test_reactivar_cocina_respeta_indice_unico(
        self, client, token_admin, usuario_admin, sede_demo
    ):
        """
        Reactivar una COCINA cuando ya hay otra activa en la misma sede debe
        fallar con un error claro (mismo índice único de HU-05 CA3).
        """
        client.post(
            "/api/usuarios",
            headers=token_admin,
            json={
                "nombre": "Cocina Activa",
                "email": "cocinaactiva@prueba.com",
                "password": "Pass123!",
                "rol": "COCINA",
                "sede_id": sede_demo.id,
            },
        )
        creada = client.post(
            "/api/usuarios",
            headers=token_admin,
            json={
                "nombre": "Cocina Inactiva",
                "email": "cocinainactiva@prueba.com",
                "password": "Pass123!",
                "rol": "COCINA",
                "sede_id": sede_demo.id,
            },
        )
        # La segunda no debió poder crearse activa (CA3) — la desactivamos
        # manualmente para simular una cuenta que quedó inactiva y luego se
        # intenta reactivar mientras la primera sigue activa.
        assert creada.status_code == 409

        with client.application.app_context():
            from app.models.usuario import Usuario

            cocina_id = Usuario.query.filter_by(email="cocinaactiva@prueba.com").first().id

        client.patch(
            f"/api/usuarios/{cocina_id}/estado", headers=token_admin, json={"activo": False}
        )
        segunda = client.post(
            "/api/usuarios",
            headers=token_admin,
            json={
                "nombre": "Cocina Nueva",
                "email": "cocinanueva@prueba.com",
                "password": "Pass123!",
                "rol": "COCINA",
                "sede_id": sede_demo.id,
            },
        )
        assert segunda.status_code == 201

        reactivar = client.patch(
            f"/api/usuarios/{cocina_id}/estado", headers=token_admin, json={"activo": True}
        )
        assert reactivar.status_code == 409
