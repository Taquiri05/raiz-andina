"""Barreras de producción con dependencias externas sin conexión."""
import pytest

from app import create_app
from app.extensions import db, socketio
from config import ProductionConfig
from tests.config_produccion import configurar_produccion_de_prueba

ORIGENES = ("https://app.ejemplo.test", "https://[2001:db8::1]:8443")


@pytest.fixture
def app_produccion(monkeypatch):
    configurar_produccion_de_prueba(monkeypatch)
    monkeypatch.setattr(ProductionConfig, "CORS_ORIGINS", ", ".join(ORIGENES))
    monkeypatch.delenv("DB_NAME_OVERRIDE", raising=False)
    return create_app("production")


@pytest.mark.parametrize("origen", ORIGENES)
def test_cors_http_acepta_solo_el_origen_autorizado(app_produccion, origen):
    cliente = app_produccion.test_client()
    respuesta = cliente.options(
        "/api/auth/refresh",
        headers={"Origin": origen, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "Authorization"},
    )
    assert respuesta.headers["Access-Control-Allow-Origin"] == origen
    assert "Authorization" in respuesta.headers["Access-Control-Allow-Headers"]
    assert "Access-Control-Allow-Credentials" not in respuesta.headers


@pytest.mark.parametrize("origen", [
    "https://intruso.ejemplo.test", "https://app.ejemplo.test.intruso.test",
    "http://app.ejemplo.test", "https://2:8443", "null",
])
def test_cors_http_y_socketio_sin_comodines(app_produccion, origen):
    cliente = app_produccion.test_client()
    http = cliente.get("/api/health", headers={"Origin": origen})
    socket = cliente.get("/socket.io/", query_string={"EIO": "4", "transport": "polling"}, headers={"Origin": origen})
    assert "Access-Control-Allow-Origin" not in http.headers
    assert socket.status_code == 400
    assert "Access-Control-Allow-Origin" not in socket.headers


@pytest.mark.parametrize("origen", ORIGENES)
def test_socketio_acepta_origen_exacto(app_produccion, origen):
    assert socketio.server.eio.cors_allowed_origins == list(ORIGENES)
    socket = app_produccion.test_client().get(
        "/socket.io/", query_string={"EIO": "4", "transport": "polling"}, headers={"Origin": origen}
    )
    assert socket.status_code == 200
    assert socket.headers["Access-Control-Allow-Origin"] == origen


def test_en_produccion_no_hay_rutas_de_desarrollo(app_produccion):
    assert not any(regla.rule.startswith("/api/dev") for regla in app_produccion.url_map.iter_rules())
    assert app_produccion.test_client().get("/api/dev/correos/ultimo").status_code == 404


def test_error_inesperado_de_produccion_no_imprime_datos(app_produccion, caplog):
    marcador = "dato-ficticio-confidencial"

    @app_produccion.get("/falla/<valor>")
    def fallar(valor):
        raise RuntimeError(f"No debería mostrarse {valor}")

    with app_produccion.app_context():
        assert db.engine.hide_parameters

    respuesta = app_produccion.test_client().get(f"/falla/{marcador}")
    assert respuesta.status_code == 500
    assert respuesta.get_json() == {"error": "Error interno del servidor"}
    assert marcador not in caplog.text
    assert "Excepción no controlada (RuntimeError)." in caplog.text
