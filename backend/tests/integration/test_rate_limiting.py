# =============================================================================
# backend/tests/integration/test_rate_limiting.py
# Paso 2 — Autenticación y Seguridad: rate limiting en login (ESC-10)
# Raíz Andina — IS-489 UNSCH 2026
# =============================================================================
"""
ESC-10 (quality-scenarios.md): tras 5 intentos de login por minuto desde la
misma IP, el sistema debe responder 429. El backend de Flask-Limiter en
pruebas es memoria (ver TestingConfig); en Redis real, la mecánica es
idéntica.
"""


def _intentar_login(client, password="password-incorrecto"):
    return client.post(
        "/api/auth/login",
        json={"email": "admin@prueba.com", "password": password},
    )


def _intentar_login_desde(client, remote_addr, cf_connecting_ip=None):
    headers = {"CF-Connecting-IP": cf_connecting_ip} if cf_connecting_ip else {}
    return client.post(
        "/api/auth/login",
        json={"email": "admin@prueba.com", "password": "password-incorrecto"},
        headers=headers,
        environ_overrides={"REMOTE_ADDR": remote_addr},
    )


class TestRateLimitLogin:
    def test_login_bajo_el_limite_no_bloquea(self, client, usuario_admin):
        """Los primeros 5 intentos por minuto no deben recibir 429."""
        for _ in range(5):
            respuesta = _intentar_login(client)
            assert respuesta.status_code != 429

    def test_sexto_intento_en_el_mismo_minuto_responde_429(self, client, usuario_admin):
        """El 6.º intento en la misma ventana de 1 minuto debe responder 429."""
        for _ in range(5):
            _intentar_login(client)

        respuesta = _intentar_login(client)
        assert respuesta.status_code == 429

    def test_limite_aplica_incluso_con_credenciales_correctas(self, client, usuario_admin):
        """El límite corta antes de llegar a la lógica de negocio, aunque las
        credenciales sean válidas."""
        for _ in range(5):
            client.post(
                "/api/auth/login",
                json={"email": "admin@prueba.com", "password": "Admin123!"},
            )

        respuesta = client.post(
            "/api/auth/login",
            json={"email": "admin@prueba.com", "password": "Admin123!"},
        )
        assert respuesta.status_code == 429

    def test_proxy_confiable_limita_por_cf_connecting_ip_y_separa_ips(self, client, usuario_admin):
        client.application.config["TRUSTED_PROXY_CIDRS"] = ("173.245.48.0/20",)
        proxy_cloudflare = "173.245.48.5"
        ip_cliente_uno = "198.51.100.10"

        for _ in range(5):
            assert _intentar_login_desde(client, proxy_cloudflare, ip_cliente_uno).status_code != 429

        # La segunda IP real no hereda los cinco intentos de la primera.
        assert _intentar_login_desde(client, proxy_cloudflare, "198.51.100.11").status_code != 429
        assert _intentar_login_desde(client, proxy_cloudflare, ip_cliente_uno).status_code == 429

    def test_proxy_no_confiable_ignora_cf_connecting_ip_falsificado(self, client, usuario_admin):
        client.application.config["TRUSTED_PROXY_CIDRS"] = ("173.245.48.0/20",)
        origen_no_confiable = "203.0.113.9"

        # Variar una cabecera falsificable no debe repartir el contador.
        for ultimo_octeto in range(1, 6):
            respuesta = _intentar_login_desde(
                client, origen_no_confiable, f"198.51.100.{ultimo_octeto}"
            )
            assert respuesta.status_code != 429

        assert _intentar_login_desde(client, origen_no_confiable, "198.51.100.99").status_code == 429

    def test_x_forwarded_for_no_reparte_el_limite(self, client, usuario_admin):
        for intento in range(1, 7):
            respuesta = client.post(
                "/api/auth/login",
                json={"email": "admin@prueba.com", "password": "password-incorrecto"},
                headers={"X-Forwarded-For": f"198.51.100.{intento}"},
                environ_overrides={"REMOTE_ADDR": "203.0.113.9"},
            )
            assert respuesta.status_code == (401 if intento < 6 else 429)
