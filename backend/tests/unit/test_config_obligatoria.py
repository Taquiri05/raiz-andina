"""Variables obligatorias por entorno. Ninguna prueba lee ni depende de backend/.env (valores ficticios)."""
import logging
import os
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from app import create_app
from app.core.infrastructure.config_obligatoria import ConfiguracionIncompleta, validar_configuracion
from config import DevelopmentConfig, ProductionConfig
from tests.config_produccion import CLAVE_JWT, CLAVE_SESION, configurar_produccion_de_prueba, valores_produccion

SECRETO = "ValorFicticioQueNoDebeAparecer#7"
BACKEND = Path(__file__).resolve().parents[2]


def _dev(uri="mysql+pymysql://u:p@localhost:3306/base"):
    return {"ENTORNO": "development", "SQLALCHEMY_DATABASE_URI": uri}


def _prod(uri="mysql+pymysql://u:p@h:3306/b", secret=CLAVE_SESION, jwt=CLAVE_JWT):
    return valores_produccion(SQLALCHEMY_DATABASE_URI=uri, SECRET_KEY=secret, JWT_SECRET_KEY=jwt)


# (a) con las variables presentes la configuración se acepta
def test_con_las_variables_presentes_se_acepta():
    validar_configuracion(_dev())
    validar_configuracion(_prod())


def test_testing_no_exige_variables_de_mysql():
    validar_configuracion({"ENTORNO": "testing", "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    validar_configuracion({"ENTORNO": "testing"})  # ni siquiera la URI: usa SQLite y claves de prueba


# (b) con una variable obligatoria ausente: error claro con el nombre de la variable
def test_desarrollo_sin_url_nombra_la_variable_y_la_plantilla():
    with pytest.raises(ConfiguracionIncompleta) as error:
        validar_configuracion(_dev(uri=None))
    texto = str(error.value)
    assert "DATABASE_URL_DEV" in texto
    assert "backend/.env" in texto and ".env.example" in texto


@pytest.mark.parametrize(
    "faltante, variable",
    [({"uri": None}, "DATABASE_URL"), ({"secret": None}, "SECRET_KEY"), ({"jwt": ""}, "JWT_SECRET_KEY"), ({"jwt": "   "}, "JWT_SECRET_KEY")],
)
def test_produccion_exige_mysql_y_claves(faltante, variable):
    with pytest.raises(ConfiguracionIncompleta) as error:
        validar_configuracion(_prod(**faltante))
    assert variable in str(error.value)


def test_produccion_sin_nada_las_nombra_todas():
    with pytest.raises(ConfiguracionIncompleta) as error:
        validar_configuracion({"ENTORNO": "production"})
    texto = str(error.value)
    assert all(v in texto for v in ("DATABASE_URL", "SECRET_KEY", "JWT_SECRET_KEY", "REDIS_URL", "CORS_ORIGINS", "FRONTEND_URL"))


def test_un_marcador_de_plantilla_cuenta_como_no_definido():
    with pytest.raises(ConfiguracionIncompleta) as error:
        validar_configuracion(_dev(uri="mysql+pymysql://<USUARIO>:<CONTRASEÑA>@localhost:3306/<BASE>"))
    texto = str(error.value)
    assert "DATABASE_URL_DEV" in texto and "marcador" in texto
    assert "<CONTRASEÑA>" not in texto  # el mensaje nombra la variable, nunca el valor
    with pytest.raises(ConfiguracionIncompleta, match="SECRET_KEY"):
        validar_configuracion(_prod(secret="<SECRET_KEY>"))


# (c) ni el mensaje ni los logs contienen valores de credenciales
def test_el_mensaje_y_los_logs_no_contienen_valores(caplog):
    config = _prod(uri=f"mysql+pymysql://u:{SECRETO}@h:3306/b", secret=SECRETO, jwt=None)
    with caplog.at_level(logging.DEBUG):
        with pytest.raises(ConfiguracionIncompleta) as error:
            validar_configuracion(config)
    assert SECRETO not in str(error.value)
    assert SECRETO not in caplog.text
    assert "JWT_SECRET_KEY" in str(error.value)


@pytest.mark.parametrize("variable", ["REDIS_URL", "CORS_ORIGINS", "FRONTEND_URL"])
def test_produccion_exige_redis_y_urls_publicas(variable):
    with pytest.raises(ConfiguracionIncompleta, match=variable):
        validar_configuracion(valores_produccion(**{variable: None}))


@pytest.mark.parametrize(("campo", "valor", "variable"), [
    ("SQLALCHEMY_DATABASE_URI", "sqlite:///:memory:", "DATABASE_URL"),
    ("SQLALCHEMY_DATABASE_URI", "mysql+pymysql://localhost:3306/base", "DATABASE_URL"),
    ("SQLALCHEMY_DATABASE_URI", "mysql+pymysql://mysql.ejemplo.test/base?host=localhost", "DATABASE_URL"),
    ("SQLALCHEMY_DATABASE_URI", "mysql+pymysql://mysql.ejemplo.test/", "DATABASE_URL"),
    ("REDIS_URL", "redis://127.0.0.2:6379/0", "REDIS_URL"),
    ("REDIS_URL", "rediss://[::ffff:127.0.0.1]:6379/0", "REDIS_URL"),
    ("REDIS_URL", "https://redis.ejemplo.test", "REDIS_URL"),
    ("SOCKETIO_MESSAGE_QUEUE", "redis://localhost:6379/0", "SOCKETIO_MESSAGE_QUEUE"),
    ("USE_FAKE_REDIS", True, "USE_FAKE_REDIS"),
    ("CORS_ORIGINS", "*", "CORS_ORIGINS"),
    ("CORS_ORIGINS", "https://app.ejemplo.test, http://otro.ejemplo.test", "CORS_ORIGINS"),
    ("CORS_ORIGINS", "https://app.ejemplo.test/ruta", "CORS_ORIGINS"),
    ("CORS_ORIGINS", "https://sub.localhost.:5173", "CORS_ORIGINS"),
    ("CORS_ORIGINS", "https://*.ejemplo.test", "CORS_ORIGINS"),
    ("CORS_ORIGINS", "https://app.ejemplo.test,", "CORS_ORIGINS"),
    ("FRONTEND_URL", "http://app.ejemplo.test", "FRONTEND_URL"),
    ("FRONTEND_URL", "https://localhost", "FRONTEND_URL"),
    ("FRONTEND_URL", "https://app.ejemplo.test:puerto", "FRONTEND_URL"),
    ("FRONTEND_URL", "https://app.ejemplo.test/?dato=prueba", "FRONTEND_URL"),
])
def test_produccion_rechaza_infraestructura_no_valida(campo, valor, variable):
    with pytest.raises(ConfiguracionIncompleta, match=variable):
        validar_configuracion(valores_produccion(**{campo: valor}))


def test_produccion_admite_origenes_https_multiples_y_redis_explicito():
    validar_configuracion(valores_produccion(
        CORS_ORIGINS="https://app.ejemplo.test, https://otra.ejemplo.test:8443",
        FRONTEND_URL="https://app.ejemplo.test/",
        SOCKETIO_MESSAGE_QUEUE="rediss://cola.ejemplo.test:6379/0",
    ))


def test_error_de_url_invalida_no_incluye_credenciales():
    with pytest.raises(ConfiguracionIncompleta, match="DATABASE_URL") as error:
        validar_configuracion(_prod(uri=f"mysql+pymysql://usuario:{SECRETO}@localhost:3306/base"))
    assert SECRETO not in str(error.value)


def test_produccion_arranca_sin_debug_ni_swagger_por_defecto(monkeypatch):
    configurar_produccion_de_prueba(monkeypatch)
    monkeypatch.setenv("FLASK_DEBUG", "1")
    monkeypatch.delenv("DB_NAME_OVERRIDE", raising=False)
    app = create_app("production")
    assert not app.debug
    assert not app.config["USE_FAKE_REDIS"]
    assert app.test_client().get("/apispec.json").status_code == 404



@pytest.mark.parametrize("nombre", ["SECRET_KEY", "JWT_SECRET_KEY"])
@pytest.mark.parametrize("valor", [
    "clave-corta",
    "change-me-complete-before-launching-this-service",
    "testing-only-jwt-signing-key-not-for-production",
    "x" * 64,
    "0123456789abcdef" * 4,
])
def test_produccion_rechaza_claves_de_ejemplo_o_debiles_sin_revelarlas(nombre, valor):
    with pytest.raises(ConfiguracionIncompleta, match=nombre) as error:
        validar_configuracion(valores_produccion(**{nombre: valor}))
    assert valor not in str(error.value)


def test_produccion_exige_claves_distintas():
    with pytest.raises(ConfiguracionIncompleta, match="deben ser distintas") as error:
        validar_configuracion(valores_produccion(JWT_SECRET_KEY=CLAVE_SESION))
    assert CLAVE_SESION not in str(error.value)


def test_produccion_mide_la_clave_en_bytes_utf8():
    validar_configuracion(valores_produccion(SECRET_KEY="áβγδεζηθικλμνξοπ"))


@pytest.mark.parametrize(("variable", "valor"), [
    ("RATELIMIT_ENABLED", False),
    ("RATELIMIT_LOGIN", "valor-privado-invalido"),
    ("RATELIMIT_RECUPERAR", "0 per minute"),
    ("RATELIMIT_RESERVA_ACCESO", ""),
    ("RATELIMIT_LISTA_ESPERA", None),
])
def test_produccion_no_admite_limites_desactivados_o_invalidos(variable, valor):
    with pytest.raises(ConfiguracionIncompleta, match=variable) as error:
        validar_configuracion(valores_produccion(**{variable: valor}))
    assert "valor-privado-invalido" not in str(error.value)


# create_app aplica la validación, y antes del override de base alterna
def test_create_app_desarrollo_sin_url_se_niega_a_arrancar(monkeypatch):
    monkeypatch.setattr(DevelopmentConfig, "SQLALCHEMY_DATABASE_URI", None)
    monkeypatch.delenv("DB_NAME_OVERRIDE", raising=False)
    with pytest.raises(ConfiguracionIncompleta, match="DATABASE_URL_DEV"):
        create_app("development")


def test_create_app_con_override_e2e_sin_url_da_el_error_de_variable_faltante(monkeypatch):
    monkeypatch.setattr(DevelopmentConfig, "SQLALCHEMY_DATABASE_URI", None)
    monkeypatch.setenv("DB_NAME_OVERRIDE", "raiz_andina_e2e")
    with pytest.raises(ConfiguracionIncompleta, match="DATABASE_URL_DEV"):
        create_app("development")


# (e) el override de base E2E sigue funcionando con la validación
def test_el_override_e2e_sigue_funcionando(monkeypatch):
    monkeypatch.setattr(DevelopmentConfig, "SQLALCHEMY_DATABASE_URI", f"mysql+pymysql://u:{SECRETO}@localhost:3306/raiz_andina_dev")
    monkeypatch.setenv("DB_NAME_OVERRIDE", "raiz_andina_e2e")
    app = create_app("development")
    assert app.config["SQLALCHEMY_DATABASE_URI"].rsplit("/", 1)[-1] == "raiz_andina_e2e"
    assert app.config["BASE_ALTERNA_ACTIVA"] == "raiz_andina_e2e"


def test_create_app_produccion_sin_clave_se_niega(monkeypatch):
    configurar_produccion_de_prueba(monkeypatch)
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", None)
    with pytest.raises(ConfiguracionIncompleta, match="SECRET_KEY"):
        create_app("production")


# (d) el entorno de pruebas (SQLite) arranca aunque no haya ninguna variable de MySQL ni de claves
def test_create_app_testing_arranca_sin_variables(monkeypatch):
    for variable in ("DATABASE_URL_DEV", "DATABASE_URL", "SECRET_KEY", "JWT_SECRET_KEY", "DB_NAME_OVERRIDE"):
        monkeypatch.delenv(variable, raising=False)
    app = create_app("testing")
    assert app.config["SQLALCHEMY_DATABASE_URI"] == "sqlite:///:memory:"


@pytest.mark.parametrize(("variable", "esperado"), [
    (None, "development"), ("development", "development"),
    ("testing", "testing"), ("production", "production"),
])
def test_punto_de_entrada_wsgi_usa_el_entorno_configurado(monkeypatch, variable, esperado):
    import app as modulo_app

    if variable is None:
        monkeypatch.delenv("FLASK_ENV", raising=False)
    else:
        monkeypatch.setenv("FLASK_ENV", variable)
    monkeypatch.setattr(modulo_app, "create_app", lambda nombre: nombre)

    assert runpy.run_path(str(BACKEND / "run.py"))["app"] == esperado


@pytest.mark.parametrize("variable", ["", "produccion"])
def test_punto_de_entrada_rechaza_un_entorno_invalido(monkeypatch, variable):
    monkeypatch.setenv("FLASK_ENV", variable)
    with pytest.raises(ConfiguracionIncompleta, match="FLASK_ENV"):
        runpy.run_path(str(BACKEND / "run.py"))


def test_punto_de_entrada_rechaza_el_servidor_local_en_produccion(monkeypatch):
    monkeypatch.setenv("FLASK_ENV", "production")
    with pytest.raises(ConfiguracionIncompleta, match="Gunicorn"):
        runpy.run_path(str(BACKEND / "run.py"), run_name="__main__")


# La carga del .env y la ausencia de valores por defecto, con un .env TEMPORAL de valores ficticios.
def _leer_config_en_proceso_aparte(directorio, variables_extra=None):
    variables_config = {
        "DATABASE_URL_DEV", "DATABASE_URL", "SECRET_KEY", "JWT_SECRET_KEY",
        "REDIS_URL", "CORS_ORIGINS", "FRONTEND_URL", "SWAGGER_ENABLED", "PYTHON_DOTENV_DISABLED",
    }
    entorno = {k: v for k, v in os.environ.items() if k not in variables_config}
    entorno.update(variables_extra or {})
    codigo = (
        f"import sys; sys.path.insert(0, {str(BACKEND)!r}); "
        "from tests.aislamiento import bloquear_red_externa; bloquear_red_externa(); "
        "sys.path.pop(0); import config; "
        "d = config.DevelopmentConfig.SQLALCHEMY_DATABASE_URI; "
        "p = config.ProductionConfig; "
        "print('dev=' + ('definida' if d else 'ausente')); "
        "print('prod_secret=' + ('definida' if p.SECRET_KEY else 'ausente')); "
        "print('prod_db=' + ('definida' if p.SQLALCHEMY_DATABASE_URI else 'ausente')); "
        "print('prod_redis=' + ('definida' if p.REDIS_URL else 'ausente')); "
        "print('prod_cors=' + ('definida' if p.CORS_ORIGINS else 'ausente')); "
        "print('prod_frontend=' + ('definida' if p.FRONTEND_URL else 'ausente')); "
        "print('prod_swagger=' + ('activo' if p.SWAGGER_ENABLED else 'inactivo'))"
    )
    salida = subprocess.run([sys.executable, "-c", codigo], cwd=directorio, env=entorno, capture_output=True, text=True, check=True)
    return dict(linea.split("=", 1) for linea in salida.stdout.split())


def test_pytest_aisla_credenciales_y_red_externa(app):
    assert os.environ["PYTHON_DOTENV_DISABLED"] == "1"
    for nombre in ("MP_ACCESS_TOKEN", "MP_PUBLIC_KEY", "MP_WEBHOOK_SECRET"):
        if nombre in os.environ or app.config.get(nombre):
            pytest.fail(f"El entorno de prueba heredó la variable {nombre}.")

    with pytest.raises(AssertionError, match="Red externa bloqueada"):
        sys.audit("socket.getaddrinfo", "proveedor.example.test", 443, 0, 0, 0)
    with pytest.raises(AssertionError, match="Red externa bloqueada"):
        sys.audit("socket.connect", None, ("192.0.2.1", 443))


def test_config_sin_env_no_trae_valores_por_defecto_y_con_env_los_toma(tmp_path):
    carpeta = tmp_path / "copia"
    carpeta.mkdir()
    shutil.copy(BACKEND / "config.py", carpeta / "config.py")
    # Un archivo vacío impide que dotenv suba a directorios ajenos a la prueba.
    (carpeta / ".env").touch()
    sin_env = _leer_config_en_proceso_aparte(carpeta)
    assert sin_env == {
        "dev": "ausente", "prod_secret": "ausente", "prod_db": "ausente", "prod_redis": "ausente",
        "prod_cors": "ausente", "prod_frontend": "ausente", "prod_swagger": "inactivo",
    }

    (carpeta / ".env").write_text(
        "DATABASE_URL_DEV=mysql+pymysql://usuario:ficticia@localhost:3306/base_ficticia\nSECRET_KEY=clave-ficticia\n",
        encoding="utf-8",
    )
    con_env = _leer_config_en_proceso_aparte(carpeta)
    assert con_env == {**sin_env, "dev": "definida", "prod_secret": "definida"}
