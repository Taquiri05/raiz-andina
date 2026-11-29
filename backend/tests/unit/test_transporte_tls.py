"""Pruebas de la configuración TLS sin conexiones a bases o servicios reales."""
import runpy
import ssl
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest
from pymysql.connections import Connection
from pymysql.constants import CLIENT
from pymysql.err import OperationalError
from redis.connection import SSLConnection

from app import create_app
from app.core.infrastructure.config_obligatoria import ConfiguracionIncompleta, validar_configuracion
from app.core.infrastructure.transporte_tls import ConexionMySQLTLS, contexto_tls
from app.extensions import db, limiter, socketio
from config import DevelopmentConfig, ProductionConfig
from tests.config_produccion import configurar_produccion_de_prueba, valores_produccion
from worker import conexion_redis_rq

BACKEND = Path(__file__).resolve().parents[2]
REDIS = "rediss://redis.ejemplo.test:6379/0"
MYSQL = "mysql+pymysql://mysql.ejemplo.test:3306/base_ficticia"


@pytest.mark.parametrize("opcion", [
    "ssl_disabled=true", "ssl_verify_cert=false", "ssl_verify_identity=false", "ssl_ca=una-ruta.pem",
])
def test_mysql_rechaza_opciones_tls_en_la_url(opcion):
    with pytest.raises(ConfiguracionIncompleta, match="DATABASE_URL") as error:
        validar_configuracion(valores_produccion(SQLALCHEMY_DATABASE_URI=f"{MYSQL}?{opcion}"))
    assert opcion not in str(error.value)


@pytest.mark.parametrize("propiedad", ["REDIS_URL", "SOCKETIO_MESSAGE_QUEUE"])
@pytest.mark.parametrize("url", [
    "redis://redis.ejemplo.test:6379/0",
    REDIS + "?ssl_cert_reqs=none",
    REDIS + "?ssl_cert_reqs=optional",
    REDIS + "?ssl_check_hostname=false",
    REDIS + "?ssl_cert_reqs=required&ssl_cert_reqs=none",
    REDIS + "?ssl%5Fcheck%5Fhostname=0",
    "https://redis.ejemplo.test",
])
def test_redis_rechaza_conexion_en_claro_u_opciones_inseguras(propiedad, url):
    with pytest.raises(ConfiguracionIncompleta, match=propiedad) as error:
        validar_configuracion(valores_produccion(**{propiedad: url}))
    assert url not in str(error.value)


@pytest.mark.parametrize("opcion", [False, None])
def test_smtp_productivo_exige_starttls(opcion):
    with pytest.raises(ConfiguracionIncompleta, match="MAIL_SMTP_TLS"):
        validar_configuracion(valores_produccion(
            MAIL_BACKEND="smtp", MAIL_SMTP_HOST="smtp.ejemplo.test", MAIL_SMTP_TLS=opcion,
        ))


def test_contexto_por_defecto_exige_ca_hostname_y_tls_1_2():
    contexto = contexto_tls()
    assert contexto.verify_mode == ssl.CERT_REQUIRED
    assert contexto.check_hostname is True
    assert contexto.minimum_version == ssl.TLSVersion.TLSv1_2


@pytest.mark.parametrize("existe", [False, True])
def test_mysql_rechaza_ca_inaccesible_o_invalida(monkeypatch, tmp_path, existe):
    configurar_produccion_de_prueba(monkeypatch)
    archivo = tmp_path / "raiz-privada-ficticia.pem"
    if existe:
        archivo.write_text("PEM inválido", encoding="utf-8")
    monkeypatch.setattr(ProductionConfig, "MYSQL_SSL_CA", str(archivo))
    with pytest.raises(ConfiguracionIncompleta, match="MYSQL_SSL_CA") as error:
        create_app("production")
    assert archivo.name not in str(error.value)


@pytest.mark.parametrize(("capacidad", "ssl_activo"), [(0, True), (CLIENT.SSL, False)])
def test_mysql_corta_antes_de_autenticarse_si_no_dispone_de_tls(monkeypatch, capacidad, ssl_activo):
    def autenticacion_sin_barrera(_conexion):
        pytest.fail("No debe iniciarse la autenticación sin TLS")

    monkeypatch.setattr(Connection, "_request_authentication", autenticacion_sin_barrera)
    conexion = ConexionMySQLTLS.__new__(ConexionMySQLTLS)
    conexion.ssl = ssl_activo
    conexion.server_capabilities = capacidad
    with pytest.raises(OperationalError, match="no ofrece TLS"):
        conexion._request_authentication()


def test_mysql_y_alembic_usan_el_mismo_motor_tls(monkeypatch):
    import alembic
    import certifi
    import logging.config

    configurar_produccion_de_prueba(monkeypatch)
    monkeypatch.setattr(ProductionConfig, "MYSQL_SSL_CA", certifi.where())
    monkeypatch.delenv("DB_NAME_OVERRIDE", raising=False)
    app = create_app("production")
    conexiones = []
    capturadas = []

    def capturar_conexion(*args, **kwargs):
        capturadas.append(kwargs)
        return object()

    def conexion_sin_red(motor):
        conexiones.append(motor)
        conexion = next(iter(motor.dialect.dispatch.do_connect))(motor.dialect, None, (), {"host": motor.url.host})
        return nullcontext(conexion)

    monkeypatch.setattr("app.core.infrastructure.transporte_tls.ConexionMySQLTLS", capturar_conexion)
    monkeypatch.setattr("sqlalchemy.engine.Engine.connect", conexion_sin_red)
    monkeypatch.setattr(logging.config, "fileConfig", lambda _archivo: None)
    config_contexto = SimpleNamespace(config_file_name=None, set_main_option=lambda *_: None)
    monkeypatch.setattr(alembic, "context", SimpleNamespace(
        config=config_contexto, is_offline_mode=lambda: False,
        configure=lambda **_opciones: None, begin_transaction=nullcontext, run_migrations=lambda: None,
    ))

    with app.app_context():
        with db.engine.connect():
            pass
        runpy.run_path(str(BACKEND / "migrations/env.py"))
        assert conexiones == [db.engine, db.engine]

    assert len(capturadas) == 2
    assert capturadas[0]["ssl"] is capturadas[1]["ssl"]
    assert capturadas[0]["host"] == "mysql.ejemplo.test"
    assert capturadas[0]["ssl"].check_hostname
    assert capturadas[0]["ssl"].verify_mode == ssl.CERT_REQUIRED


def _afirmar_redis_verificado(cliente):
    pool = cliente.connection_pool
    conexion = pool.connection_class(**pool.connection_kwargs)
    assert isinstance(conexion, SSLConnection)
    assert conexion.cert_reqs == ssl.CERT_REQUIRED
    assert conexion.check_hostname is True


def test_redis_verificado_para_app_limitador_socketio_y_rq(monkeypatch):
    configurar_produccion_de_prueba(monkeypatch)
    monkeypatch.setattr(ProductionConfig, "REDIS_URL", REDIS)
    monkeypatch.setattr(ProductionConfig, "SOCKETIO_MESSAGE_QUEUE", REDIS + "?ssl_cert_reqs=required")
    monkeypatch.setenv("FLASK_ENV", "production")
    monkeypatch.delenv("DB_NAME_OVERRIDE", raising=False)
    app = create_app("production")

    _afirmar_redis_verificado(app.extensions["redis"])
    _afirmar_redis_verificado(limiter.storage.storage)
    gestor_socketio = socketio.server.manager
    gestor_socketio._redis_connect()
    _afirmar_redis_verificado(gestor_socketio.redis)
    _afirmar_redis_verificado(conexion_redis_rq())
    assert not conexion_redis_rq().connection_pool.connection_kwargs.get("decode_responses")
    assert app.config["REDIS_URL"] == app.config["RATELIMIT_STORAGE_URI"]

    from scheduler import conexion_redis_rq as conexion_scheduler

    assert conexion_scheduler is conexion_redis_rq


def test_rq_rechaza_redis_en_claro_en_produccion_y_lo_admite_en_desarrollo(monkeypatch):
    monkeypatch.setattr(ProductionConfig, "REDIS_URL", "redis://redis.ejemplo.test:6379/0")
    monkeypatch.setenv("FLASK_ENV", "production")
    with pytest.raises(ConfiguracionIncompleta, match="REDIS_URL"):
        conexion_redis_rq()

    monkeypatch.setattr(DevelopmentConfig, "REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setenv("FLASK_ENV", "development")
    pool = conexion_redis_rq().connection_pool
    assert pool.connection_kwargs["host"] == "localhost"
    assert not issubclass(pool.connection_class, SSLConnection)

@pytest.fixture
def servidor_tls(tmp_path):
    from datetime import datetime, timedelta, timezone

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    clave = ec.generate_private_key(ec.SECP256R1())
    nombre = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "servicio.ejemplo.test")])
    ahora = datetime.now(timezone.utc)
    certificado = (
        x509.CertificateBuilder()
        .subject_name(nombre).issuer_name(nombre).public_key(clave.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(ahora - timedelta(minutes=1))
        .not_valid_after(ahora + timedelta(minutes=10))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("servicio.ejemplo.test")]), critical=False)
        .sign(clave, hashes.SHA256())
    )
    pem = tmp_path / "servidor.pem"
    llave = tmp_path / "servidor.key"
    pem.write_bytes(certificado.public_bytes(serialization.Encoding.PEM))
    llave.write_bytes(clave.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ))
    servidor = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    servidor.load_cert_chain(pem, llave)
    return servidor, pem


@pytest.mark.parametrize(("nombre", "confiar", "aceptado"), [
    ("servicio.ejemplo.test", True, True),
    ("otro.ejemplo.test", True, False),
    ("servicio.ejemplo.test", False, False),
])
def test_handshake_tls_local_verifica_ca_y_hostname(servidor_tls, nombre, confiar, aceptado):
    import socket
    from concurrent.futures import ThreadPoolExecutor

    servidor, pem = servidor_tls

    def servir(sock):
        try:
            with servidor.wrap_socket(sock, server_side=True) as canal:
                canal.sendall(b"x")
        except (ssl.SSLError, ConnectionResetError):
            # En Windows el par puede cerrarse con un reset tras rechazar el certificado.
            if aceptado:
                raise

    socket_servidor, socket_cliente = socket.socketpair()
    with socket_servidor, socket_cliente, ThreadPoolExecutor(max_workers=1) as ejecutor:
        socket_servidor.settimeout(5)
        socket_cliente.settimeout(5)
        futuro = ejecutor.submit(servir, socket_servidor)
        try:
            contexto = contexto_tls(str(pem) if confiar else None)
            if aceptado:
                with contexto.wrap_socket(socket_cliente, server_hostname=nombre) as canal:
                    assert canal.recv(1) == b"x"
            else:
                with pytest.raises(ssl.SSLCertVerificationError):
                    contexto.wrap_socket(socket_cliente, server_hostname=nombre)
        finally:
            socket_cliente.close()
            futuro.result(timeout=6)
            socket_servidor.close()


@pytest.mark.parametrize("fallo", ["certificado", "sin-starttls"])
def test_smtp_fallido_no_envia_credenciales_ni_mensajes(fallo, caplog):
    import smtplib

    from app.modules.autenticacion.infrastructure.mailer import CorreoSmtp
    from app.modules.pagos.application.comprobante import ErrorEnvioCorreo
    from app.modules.pagos.infrastructure.correo import EnviadorCorreoSmtp

    llamadas = []

    class SmtpFallo:
        def __init__(self, *_args, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def starttls(self, *, context):
            assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
            llamadas.append("tls")
            if fallo == "certificado":
                raise ssl.SSLCertVerificationError("detalle simulado privado")
            raise smtplib.SMTPNotSupportedError("detalle simulado privado")

        def login(self, *_args):
            pytest.fail("El servidor no debe recibir credenciales")

        def send_message(self, _mensaje):
            pytest.fail("El servidor no debe recibir mensajes")

    CorreoSmtp("smtp.ejemplo.test", usuario="usuario", clave="ficticia", fabrica=SmtpFallo, en_hilo=False).enviar(
        "cliente@ejemplo.test", "Recuperar", "Mensaje ficticio"
    )
    with pytest.raises(ErrorEnvioCorreo) as error:
        EnviadorCorreoSmtp("smtp.ejemplo.test", usuario="usuario", clave="ficticia", fabrica=SmtpFallo).enviar(
            "cliente@ejemplo.test", "Comprobante", "Mensaje ficticio"
        )
    assert llamadas == ["tls", "tls"]
    assert "detalle simulado privado" not in caplog.text
    assert "detalle simulado privado" not in str(error.value)
