"""Variables obligatorias por entorno. Ninguna prueba lee ni depende de backend/.env (valores ficticios)."""
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from app import create_app
from app.core.infrastructure.config_obligatoria import ConfiguracionIncompleta, validar_configuracion
from config import DevelopmentConfig, ProductionConfig

SECRETO = "ValorFicticioQueNoDebeAparecer#7"
BACKEND = Path(__file__).resolve().parents[2]


def _dev(uri="mysql+pymysql://u:p@localhost:3306/base"):
    return {"ENTORNO": "development", "SQLALCHEMY_DATABASE_URI": uri}


def _prod(uri="mysql+pymysql://u:p@h:3306/b", secret="s", jwt="j"):
    return {"ENTORNO": "production", "SQLALCHEMY_DATABASE_URI": uri, "SECRET_KEY": secret, "JWT_SECRET_KEY": jwt}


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
def test_produccion_exige_las_tres_variables(faltante, variable):
    with pytest.raises(ConfiguracionIncompleta) as error:
        validar_configuracion(_prod(**faltante))
    assert variable in str(error.value)


def test_produccion_sin_nada_las_nombra_todas():
    with pytest.raises(ConfiguracionIncompleta) as error:
        validar_configuracion({"ENTORNO": "production"})
    texto = str(error.value)
    assert all(v in texto for v in ("DATABASE_URL", "SECRET_KEY", "JWT_SECRET_KEY"))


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
    monkeypatch.setattr(ProductionConfig, "SQLALCHEMY_DATABASE_URI", "sqlite:///:memory:")
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", None)
    monkeypatch.setattr(ProductionConfig, "JWT_SECRET_KEY", "x")
    with pytest.raises(ConfiguracionIncompleta, match="SECRET_KEY"):
        create_app("production")


# (d) el entorno de pruebas (SQLite) arranca aunque no haya ninguna variable de MySQL ni de claves
def test_create_app_testing_arranca_sin_variables(monkeypatch):
    for variable in ("DATABASE_URL_DEV", "DATABASE_URL", "SECRET_KEY", "JWT_SECRET_KEY", "DB_NAME_OVERRIDE"):
        monkeypatch.delenv(variable, raising=False)
    app = create_app("testing")
    assert app.config["SQLALCHEMY_DATABASE_URI"] == "sqlite:///:memory:"


# La carga del .env y la ausencia de valores por defecto, con un .env TEMPORAL de valores ficticios.
def _leer_config_en_proceso_aparte(directorio, variables_extra=None):
    entorno = {k: v for k, v in os.environ.items() if k not in ("DATABASE_URL_DEV", "DATABASE_URL", "SECRET_KEY", "JWT_SECRET_KEY")}
    entorno.update(variables_extra or {})
    codigo = (
        "import config; "
        "d = config.DevelopmentConfig.SQLALCHEMY_DATABASE_URI; "
        "p = config.ProductionConfig; "
        "print('dev=' + ('definida' if d else 'ausente')); "
        "print('prod_secret=' + ('definida' if p.SECRET_KEY else 'ausente'))"
    )
    salida = subprocess.run([sys.executable, "-c", codigo], cwd=directorio, env=entorno, capture_output=True, text=True, check=True)
    return dict(linea.split("=", 1) for linea in salida.stdout.split())


def test_config_sin_env_no_trae_valores_por_defecto_y_con_env_los_toma(tmp_path):
    carpeta = tmp_path / "copia"
    carpeta.mkdir()
    shutil.copy(BACKEND / "config.py", carpeta / "config.py")  # copia: el .env de busqueda es el de esta carpeta temporal
    sin_env = _leer_config_en_proceso_aparte(carpeta)
    assert sin_env == {"dev": "ausente", "prod_secret": "ausente"}

    (carpeta / ".env").write_text(
        "DATABASE_URL_DEV=mysql+pymysql://usuario:ficticia@localhost:3306/base_ficticia\nSECRET_KEY=clave-ficticia\n",
        encoding="utf-8",
    )
    con_env = _leer_config_en_proceso_aparte(carpeta)
    assert con_env == {"dev": "definida", "prod_secret": "definida"}
