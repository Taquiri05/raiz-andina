# =============================================================================
# backend/tests/integration/test_recuperar_password.py
# Paso 15 — Recuperar contraseña (RF-AUT-07, HU-06)
# Raíz Andina — IS-489 UNSCH 2026
# =============================================================================
import hashlib
import re
from datetime import datetime, timedelta

from app.extensions import db
from app.models.token_recuperacion import TokenRecuperacion
from app.models.usuario import Usuario
from app.core.domain.tiempo import ahora_columna


def _pedir(client, email):
    return client.post("/api/auth/recuperar", json={"email": email})


def _token_del_correo(client, email):
    """Extrae el token del enlace del último correo, vía el endpoint dev-only."""
    respuesta = client.get("/api/dev/correos/ultimo", query_string={"destinatario": email})
    assert respuesta.status_code == 200
    coincidencia = re.search(r"restablecer-contrasena\?token=([\w-]+)", respuesta.get_json()["cuerpo"])
    assert coincidencia, "el correo no trae el enlace con el token"
    return coincidencia.group(1)


def _restablecer(client, token, nueva="NuevaClave123"):
    return client.post("/api/auth/restablecer", json={"token": token, "nueva_contraseña": nueva})


def _crear_token(usuario_email, token, expira_en=timedelta(minutes=30), usado=False):
    usuario = Usuario.query.filter_by(email=usuario_email).first()
    db.session.add(
        TokenRecuperacion(
            usuario_id=usuario.id,
            token_hash=hashlib.sha256(token.encode()).hexdigest(),
            expira_at=ahora_columna() + expira_en,
            usado_at=ahora_columna() if usado else None,
        )
    )
    db.session.commit()


class TestFlujoCompleto:
    def test_pedir_recibir_restablecer_y_login_con_la_nueva(self, client, usuario_cliente):
        assert _pedir(client, "cliente@prueba.com").status_code == 200
        token = _token_del_correo(client, "cliente@prueba.com")

        assert _restablecer(client, token).status_code == 200

        nuevo = client.post(
            "/api/auth/login", json={"email": "cliente@prueba.com", "password": "NuevaClave123"}
        )
        assert nuevo.status_code == 200
        viejo = client.post(
            "/api/auth/login", json={"email": "cliente@prueba.com", "password": "Cliente123!"}
        )
        assert viejo.status_code == 401

    def test_el_token_no_se_guarda_en_texto_plano(self, client, usuario_cliente):
        _pedir(client, "cliente@prueba.com")
        token = _token_del_correo(client, "cliente@prueba.com")

        registro = TokenRecuperacion.query.one()
        assert registro.token_hash == hashlib.sha256(token.encode()).hexdigest()
        assert len(registro.token_hash) == 64
        assert token not in registro.token_hash
        # HU-06 CA1: vigencia de 30 minutos.
        assert timedelta(minutes=29) < registro.expira_at - registro.created_at <= timedelta(minutes=31)

    def test_un_pedido_nuevo_invalida_el_enlace_anterior(self, client, usuario_cliente):
        _pedir(client, "cliente@prueba.com")
        primero = _token_del_correo(client, "cliente@prueba.com")
        _pedir(client, "cliente@prueba.com")
        segundo = _token_del_correo(client, "cliente@prueba.com")

        assert primero != segundo
        assert _restablecer(client, primero).status_code == 400
        assert _restablecer(client, segundo).status_code == 200


class TestTokenRechazado:
    def test_token_ya_usado_es_rechazado(self, client, usuario_cliente):
        _pedir(client, "cliente@prueba.com")
        token = _token_del_correo(client, "cliente@prueba.com")

        assert _restablecer(client, token).status_code == 200
        segunda = _restablecer(client, token, nueva="OtraClave12345")
        assert segunda.status_code == 400
        assert "error" in segunda.get_json()

        # La contraseña no volvió a cambiar.
        login = client.post(
            "/api/auth/login", json={"email": "cliente@prueba.com", "password": "NuevaClave123"}
        )
        assert login.status_code == 200

    def test_token_expirado_es_rechazado(self, client, usuario_cliente):
        _crear_token("cliente@prueba.com", "token-vencido", expira_en=timedelta(minutes=-1))
        assert _restablecer(client, "token-vencido").status_code == 400

        login = client.post(
            "/api/auth/login", json={"email": "cliente@prueba.com", "password": "Cliente123!"}
        )
        assert login.status_code == 200

    def test_token_inexistente_es_rechazado(self, client, usuario_cliente):
        assert _restablecer(client, "no-existe").status_code == 400

    def test_nueva_contrasena_corta_es_rechazada_sin_gastar_el_token(self, client, usuario_cliente):
        _pedir(client, "cliente@prueba.com")
        token = _token_del_correo(client, "cliente@prueba.com")
        assert _restablecer(client, token, nueva="corta").status_code == 400
        assert _restablecer(client, token).status_code == 200


class TestNoRevelaSiElCorreoExiste:
    def test_misma_respuesta_para_correo_registrado_y_no_registrado(self, client, usuario_cliente):
        registrado = _pedir(client, "cliente@prueba.com")
        desconocido = _pedir(client, "nadie@prueba.com")

        assert registrado.status_code == desconocido.status_code == 200
        assert registrado.get_json() == desconocido.get_json()

    def test_correo_no_registrado_no_genera_token_ni_correo(self, client, usuario_cliente):
        _pedir(client, "nadie@prueba.com")
        assert TokenRecuperacion.query.count() == 0
        respuesta = client.get("/api/dev/correos/ultimo", query_string={"destinatario": "nadie@prueba.com"})
        assert respuesta.status_code == 404

    def test_cuenta_desactivada_no_recibe_enlace(self, client, usuario_inactivo):
        assert _pedir(client, "inactivo@prueba.com").status_code == 200
        assert TokenRecuperacion.query.count() == 0


class TestRateLimit:
    def test_cuarto_pedido_en_un_minuto_responde_429(self, client, usuario_cliente):
        for _ in range(3):
            assert _pedir(client, "cliente@prueba.com").status_code == 200
        assert _pedir(client, "cliente@prueba.com").status_code == 429

    def test_el_limite_aplica_tambien_a_correos_no_registrados(self, client):
        for i in range(3):
            assert _pedir(client, f"nadie{i}@prueba.com").status_code == 200
        assert _pedir(client, "nadie9@prueba.com").status_code == 429


class TestValidacion:
    def test_email_invalido_da_400(self, client):
        assert client.post("/api/auth/recuperar", json={"email": "no-es-correo"}).status_code == 400

    def test_restablecer_sin_campos_da_400(self, client):
        assert client.post("/api/auth/restablecer", json={}).status_code == 400
