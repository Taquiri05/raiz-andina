"""Resguardo de DB_NAME_OVERRIDE (base alterna para verificación y E2E)."""
import logging

import pytest
from sqlalchemy.engine import make_url

from app import create_app
from config import DevelopmentConfig
from tests.config_produccion import configurar_produccion_de_prueba
from app.core.infrastructure.base_alterna import (
    BASES_PERMITIDAS,
    VARIABLE,
    BaseAlternaNoPermitida,
    aplicar_base_alterna,
)

SECRETO = "ClaveSuperSecreta#9"
URI = f"mysql+pymysql://raiz_andina:{SECRETO}@localhost:3306/raiz_andina_dev"


@pytest.fixture(autouse=True)
def _uri_de_desarrollo_ficticia(monkeypatch):
    """Los tests no dependen de backend/.env: DevelopmentConfig ya no trae cadena por defecto."""
    monkeypatch.setattr(DevelopmentConfig, "SQLALCHEMY_DATABASE_URI", URI)
    configurar_produccion_de_prueba(monkeypatch)  # la validación de variables corre antes que el override


def _config(entorno="development", uri=URI):
    return {"ENTORNO": entorno, "SQLALCHEMY_DATABASE_URI": uri}


@pytest.mark.parametrize("nombre", BASES_PERMITIDAS)
def test_nombres_permitidos_reemplazan_solo_la_base(nombre):
    cfg = _config()
    assert aplicar_base_alterna(cfg, {VARIABLE: nombre}) == nombre
    antes, despues = make_url(URI), make_url(cfg["SQLALCHEMY_DATABASE_URI"])
    assert despues.database == nombre
    # Usuario, contraseña, host y puerto no cambian.
    assert (despues.username, despues.password, despues.host, despues.port, despues.drivername) == (
        antes.username, antes.password, antes.host, antes.port, antes.drivername)


@pytest.mark.parametrize("nombre", ["raiz_andina_dev", "raiz_andina", "otra_base", "raiz_andina_verif;DROP", "RAIZ_ANDINA_E2E"])
def test_nombre_no_permitido_se_rechaza_y_no_cambia_la_uri(nombre):
    cfg = _config()
    with pytest.raises(BaseAlternaNoPermitida):
        aplicar_base_alterna(cfg, {VARIABLE: nombre})
    assert cfg["SQLALCHEMY_DATABASE_URI"] == URI


@pytest.mark.parametrize("entorno", ["production", "testing"])
def test_solo_con_configuracion_development(entorno):
    with pytest.raises(BaseAlternaNoPermitida, match="development"):
        aplicar_base_alterna(_config(entorno), {VARIABLE: "raiz_andina_e2e"})


def test_sin_variable_o_vacia_no_hace_nada():
    for env in ({}, {VARIABLE: ""}, {VARIABLE: "   "}):
        cfg = _config()
        assert aplicar_base_alterna(cfg, env) is None
        assert cfg["SQLALCHEMY_DATABASE_URI"] == URI


def test_solo_mysql():
    with pytest.raises(BaseAlternaNoPermitida, match="MySQL"):
        aplicar_base_alterna(_config(uri="sqlite:///:memory:"), {VARIABLE: "raiz_andina_e2e"})


def test_sin_conexion_o_conexion_invalida_no_filtra_la_uri():
    with pytest.raises(BaseAlternaNoPermitida):
        aplicar_base_alterna(_config(uri=None), {VARIABLE: "raiz_andina_e2e"})
    with pytest.raises(BaseAlternaNoPermitida) as error:
        aplicar_base_alterna(_config(uri=f"no es una uri {SECRETO}"), {VARIABLE: "raiz_andina_e2e"})
    assert SECRETO not in str(error.value)


def test_los_mensajes_y_logs_no_contienen_la_contrasena(caplog):
    with caplog.at_level(logging.DEBUG):
        aplicar_base_alterna(_config(), {VARIABLE: "raiz_andina_verif"})
        for env, cfg in (
            ({VARIABLE: "raiz_andina_dev"}, _config()),
            ({VARIABLE: "raiz_andina_e2e"}, _config("production")),
        ):
            with pytest.raises(BaseAlternaNoPermitida) as error:
                aplicar_base_alterna(cfg, env)
            assert SECRETO not in str(error.value)
    assert SECRETO not in caplog.text
    assert "raiz_andina_verif" in caplog.text


def test_un_valor_largo_se_acorta_en_el_mensaje():
    with pytest.raises(BaseAlternaNoPermitida) as error:
        aplicar_base_alterna(_config(), {VARIABLE: "x" * 500})
    assert len(str(error.value)) < 300


def test_create_app_se_niega_a_arrancar_con_valor_no_permitido(monkeypatch):
    monkeypatch.setenv(VARIABLE, "raiz_andina_dev")
    with pytest.raises(BaseAlternaNoPermitida):
        create_app("development")


@pytest.mark.parametrize("config_name", ["production", "testing"])
def test_create_app_se_niega_con_el_override_en_otras_configuraciones(monkeypatch, config_name):
    monkeypatch.setenv(VARIABLE, "raiz_andina_e2e")
    with pytest.raises(BaseAlternaNoPermitida):
        create_app(config_name)


def test_create_app_aplica_el_override_permitido(monkeypatch):
    monkeypatch.setenv(VARIABLE, "raiz_andina_verif")
    app = create_app("development")
    assert app.config["SQLALCHEMY_DATABASE_URI"].rsplit("/", 1)[-1].split("?")[0] == "raiz_andina_verif"


def test_create_app_sin_variable_conserva_la_configuracion(monkeypatch):
    monkeypatch.delenv(VARIABLE, raising=False)
    app = create_app("testing")
    assert app.config["SQLALCHEMY_DATABASE_URI"] == "sqlite:///:memory:"


def test_health_expone_la_base_solo_con_override_en_development(monkeypatch):
    monkeypatch.setenv("DB_NAME_OVERRIDE", "raiz_andina_e2e")
    cuerpo = create_app("development").test_client().get("/api/health").get_json()
    assert cuerpo["database"] == "raiz_andina_e2e"


def test_health_no_expone_la_base_sin_override(monkeypatch):
    monkeypatch.delenv("DB_NAME_OVERRIDE", raising=False)
    for config_name in ("development", "testing"):
        cuerpo = create_app(config_name).test_client().get("/api/health").get_json()
        assert "database" not in cuerpo, config_name


def test_health_en_testing_con_override_no_arranca_ni_expone(monkeypatch):
    monkeypatch.setenv("DB_NAME_OVERRIDE", "raiz_andina_e2e")
    with pytest.raises(BaseAlternaNoPermitida):
        create_app("testing")
