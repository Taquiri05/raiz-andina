"""Sub-bloque B3: SMTP real, seeds demo, proxy de confianza, Sentry opcional. Sin red, sin MySQL ni backend/.env."""
import logging
import smtplib
import ssl
import sys

import pytest

from app.core.infrastructure.config_obligatoria import ConfiguracionIncompleta, validar_configuracion
from app.core.infrastructure.observabilidad import inicializar_sentry
from app.modules.autenticacion.infrastructure.mailer import CorreoSmtp
from tests.config_produccion import valores_produccion

CLAVE_FICTICIA = "ClaveFicticiaQueNoDebeAparecer#9"


def _prod(**extra):
    return valores_produccion(**{"MAIL_BACKEND": "smtp", "MAIL_SMTP_HOST": "smtp.ejemplo.test", **extra})


# ------------------------------------------------------------------- B3.1 SMTP por entorno
def test_produccion_con_smtp_completo_se_acepta():
    validar_configuracion(_prod())
    validar_configuracion(_prod(MAIL_SMTP_USER="usuario", MAIL_SMTP_PASSWORD=CLAVE_FICTICIA))


def test_produccion_con_smtp_sin_servidor_se_niega_a_arrancar():
    with pytest.raises(ConfiguracionIncompleta, match="MAIL_SMTP_HOST"):
        validar_configuracion(_prod(MAIL_SMTP_HOST=None))


def test_produccion_con_usuario_smtp_sin_clave_se_niega_sin_mostrar_valores():
    with pytest.raises(ConfiguracionIncompleta) as error:
        validar_configuracion(_prod(MAIL_SMTP_USER="usuario-secreto"))
    assert "MAIL_SMTP_PASSWORD" in str(error.value) and "usuario-secreto" not in str(error.value)


def test_produccion_rechaza_el_correo_en_memoria():
    with pytest.raises(ConfiguracionIncompleta, match="MAIL_BACKEND"):
        validar_configuracion(_prod(MAIL_BACKEND="memoria"))


def test_desarrollo_y_pruebas_no_exigen_smtp():
    validar_configuracion({"ENTORNO": "development", "SQLALCHEMY_DATABASE_URI": "mysql+pymysql://u:p@h/b", "MAIL_BACKEND": "archivo"})
    validar_configuracion({"ENTORNO": "testing", "MAIL_BACKEND": "memoria"})


class _SmtpFalso:
    def __init__(self, fallar=False):
        self.llamadas, self.fallar = [], fallar

    def __call__(self, host, puerto, timeout):
        self.llamadas.append(("conectar", host, puerto, timeout))
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def starttls(self, *, context):
        assert context.verify_mode == ssl.CERT_REQUIRED
        assert context.check_hostname
        self.llamadas.append(("tls",))

    def login(self, usuario, clave):
        self.llamadas.append(("login", usuario, clave))

    def send_message(self, mensaje):
        if self.fallar:
            raise smtplib.SMTPException(f"rechazado {CLAVE_FICTICIA}")
        self.llamadas.append(("enviar", mensaje["To"], mensaje["Subject"], mensaje["From"]))


def test_correo_smtp_usa_tls_login_y_remitente_configurados():
    falso = _SmtpFalso()
    CorreoSmtp(
        "smtp.ejemplo.test", 587, "usuario", CLAVE_FICTICIA, True, "Raíz Andina <a@b.test>", fabrica=falso, en_hilo=False
    ).enviar("cliente@ejemplo.test", "Asunto", "Cuerpo")
    assert [llamada[0] for llamada in falso.llamadas] == ["conectar", "tls", "login", "enviar"]
    assert falso.llamadas[-1] == ("enviar", "cliente@ejemplo.test", "Asunto", "Raíz Andina <a@b.test>")


def test_correo_smtp_no_propaga_el_fallo_ni_lo_registra_con_datos(caplog):
    falso = _SmtpFalso(fallar=True)
    with caplog.at_level(logging.DEBUG):
        CorreoSmtp("h", 25, usar_tls=False, remitente="r@x.test", fabrica=falso, en_hilo=False).enviar(
            "cliente@ejemplo.test", "A", "B"
        )
    assert "SMTPException" in caplog.text
    assert CLAVE_FICTICIA not in caplog.text and "cliente@ejemplo.test" not in caplog.text


def test_correo_smtp_en_hilo_no_bloquea_al_llamador():
    import threading

    liberar, entro = threading.Event(), threading.Event()

    class Lento(_SmtpFalso):
        def send_message(self, mensaje):
            entro.set()
            liberar.wait(2)

    CorreoSmtp("h", 25, usar_tls=False, remitente="r@x.test", fabrica=Lento(), en_hilo=True).enviar("a@b.test", "A", "B")
    assert entro.wait(2)  # el envío corre aparte; enviar() ya regresó
    liberar.set()


def test_la_fabrica_elige_smtp_si_se_configura_y_la_bandeja_de_desarrollo_en_pruebas(app):
    from app.modules.autenticacion.bootstrap import crear_correo
    from app.modules.autenticacion.infrastructure.mailer import CorreoDesarrolloRedis

    with app.app_context():
        assert isinstance(crear_correo(), CorreoDesarrolloRedis)
        app.config.update(MAIL_BACKEND="smtp", MAIL_SMTP_HOST="smtp.ejemplo.test")
        assert isinstance(crear_correo(), CorreoSmtp)


# ------------------------------------------------------------------- B3.2 seeds demo
@pytest.mark.parametrize(
    "entorno, permitir, esperado",
    [("development", None, True), ("testing", None, True), ("production", None, False),
     ("production", "", False), ("production", "0", False), ("production", "1", True), ("production", "true", True)],
)
def test_los_usuarios_demo_no_se_crean_en_produccion_salvo_opt_in_explicito(entorno, permitir, esperado):
    import seed

    assert seed.seed_demo_permitido(entorno, permitir) is esperado


def test_superadmin_inicial_de_produccion_solo_con_variables_y_sin_imprimir_la_clave(app, session, capsys):
    import seed
    from app.models.usuario import Usuario

    assert seed.seed_superadmin_inicial(None, None) is False
    assert seed.seed_superadmin_inicial("dueno@ejemplo.test", "") is False
    assert Usuario.query.filter_by(email="dueno@ejemplo.test").first() is None
    assert seed.seed_superadmin_inicial("Dueno@Ejemplo.test", CLAVE_FICTICIA) is True
    creado = Usuario.query.filter_by(email="dueno@ejemplo.test").one()
    assert creado.rol == "SUPER_ADMIN" and creado.check_password(CLAVE_FICTICIA)
    assert seed.seed_superadmin_inicial("dueno@ejemplo.test", CLAVE_FICTICIA) is False  # idempotente
    assert CLAVE_FICTICIA not in capsys.readouterr().out


# ------------------------------------------------------------------- B3.3 proxy de confianza
def test_un_cidr_invalido_impide_arrancar_en_cualquier_entorno():
    with pytest.raises(ConfiguracionIncompleta, match="TRUSTED_PROXY_CIDRS"):
        validar_configuracion({"ENTORNO": "testing", "TRUSTED_PROXY_CIDRS": ("173.245.48.0/20", "no-es-una-red")})
    validar_configuracion({"ENTORNO": "testing", "TRUSTED_PROXY_CIDRS": ("173.245.48.0/20", "2400:cb00::/32", "10.0.0.7")})


def _ip(app, remoto, cabecera=None, cidrs=("173.245.48.0/20",)):
    from app.extensions import ip_real_del_cliente

    app.config["TRUSTED_PROXY_CIDRS"] = cidrs
    cabeceras = {"CF-Connecting-IP": cabecera} if cabecera else {}
    with app.test_request_context("/", environ_base={"REMOTE_ADDR": remoto}, headers=cabeceras):
        return ip_real_del_cliente()


def test_ip_real_solo_con_proxy_de_confianza(app):
    assert _ip(app, "173.245.48.5", "198.51.100.10") == "198.51.100.10"
    assert _ip(app, "203.0.113.9", "198.51.100.10") == "203.0.113.9"  # cabecera falsificada: se ignora
    assert _ip(app, "173.245.48.5", "no-es-ip") == "173.245.48.5"
    assert _ip(app, "173.245.48.5", None) == "173.245.48.5"
    assert _ip(app, "203.0.113.9", "198.51.100.10", cidrs=()) == "203.0.113.9"  # sin lista, nunca se confía


def test_la_auditoria_registra_la_ip_real_detras_de_cloudflare(client, token_admin, sede_demo):
    from app.models.auditoria import Auditoria

    client.application.config["TRUSTED_PROXY_CIDRS"] = ("173.245.48.0/20",)
    respuesta = client.post(
        "/api/usuarios", headers={**token_admin, "CF-Connecting-IP": "198.51.100.77"},
        environ_overrides={"REMOTE_ADDR": "173.245.48.5"},
        json={"nombre": "Con IP real", "email": "ipreal@example.com", "password": "Password123!",
              "rol": "ADMIN_SEDE", "sede_id": sede_demo.id},
    )
    assert respuesta.status_code == 201
    assert Auditoria.query.order_by(Auditoria.id.desc()).first().ip == "198.51.100.77"


# ------------------------------------------------------------------- B3.7 Sentry opcional
def test_sentry_sin_dsn_no_hace_nada_ni_importa_el_paquete(monkeypatch):
    monkeypatch.setitem(sys.modules, "sentry_sdk", None)  # si se intentara importar, fallaría
    assert inicializar_sentry({"SENTRY_DSN": None}) is False
    assert inicializar_sentry({"SENTRY_DSN": "   "}) is False
    assert inicializar_sentry({}) is False


def test_sentry_con_dsn_pero_sin_paquete_avisa_y_sigue(monkeypatch, caplog):
    monkeypatch.setitem(sys.modules, "sentry_sdk", None)
    with caplog.at_level(logging.WARNING):
        assert inicializar_sentry({"SENTRY_DSN": "https://clave@ejemplo.test/1"}) is False
    assert "sentry-sdk no está instalado" in caplog.text and "clave@" not in caplog.text


def test_sentry_con_dsn_y_paquete_se_inicializa_sin_datos_personales(monkeypatch):
    llamadas = []

    class Falso:
        @staticmethod
        def init(**kwargs):
            llamadas.append(kwargs)

    monkeypatch.setitem(sys.modules, "sentry_sdk", Falso)
    assert inicializar_sentry(
        {"SENTRY_DSN": "https://clave@ejemplo.test/1", "ENTORNO": "production", "SENTRY_TRACES_SAMPLE_RATE": 0.1}
    )
    assert llamadas[0]["send_default_pii"] is False and llamadas[0]["environment"] == "production"
    assert llamadas[0]["traces_sample_rate"] == 0.1
