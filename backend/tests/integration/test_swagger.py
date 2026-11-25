"""Documentación OpenAPI (IS-488, etapa 1): /apidocs y /apispec.json."""
import pytest

from app import create_app
from config import config

# (ruta tal como la publica OpenAPI, método) de los endpoints documentados en la etapa 1.
ENDPOINTS_DOCUMENTADOS = [
    ("/api/auth/login", "post"),
    ("/api/auth/refresh", "post"),
    ("/api/auth/perfil", "get"),
    ("/api/categorias", "get"),
    ("/api/platillos", "get"),
    ("/api/pedidos", "post"),
    ("/api/pedidos/estado/{codigo}", "get"),
    ("/api/pedidos/{pedido_id}/estado", "patch"),
    ("/api/pedidos/mis-pedidos", "get"),
    ("/api/pedidos/{pedido_id}/pagos", "post"),
    ("/api/webhooks/mercadopago", "post"),
]


@pytest.fixture()
def especificacion(client):
    respuesta = client.get("/apispec.json")
    assert respuesta.status_code == 200
    return respuesta.get_json()


def test_apidocs_responde_200_sin_autenticacion(client):
    assert client.get("/apidocs/").status_code == 200


def test_apispec_es_json_valido_con_titulo_y_esquema_bearer(especificacion):
    assert "openapi" in especificacion or "swagger" in especificacion
    assert especificacion["info"]["title"] == "Raiz Andina API"
    assert especificacion["info"]["version"]
    esquema = especificacion["components"]["securitySchemes"]["BearerAuth"]
    assert esquema["type"] == "http"
    assert esquema["scheme"] == "bearer"
    assert esquema["bearerFormat"] == "JWT"


@pytest.mark.parametrize("ruta,metodo", ENDPOINTS_DOCUMENTADOS)
def test_endpoint_documentado_aparece_en_paths(especificacion, ruta, metodo):
    assert ruta in especificacion["paths"], f"{ruta} no está en paths"
    operacion = especificacion["paths"][ruta][metodo]
    assert operacion["summary"]
    assert operacion["tags"]
    assert operacion["responses"]


def test_rutas_protegidas_declaran_seguridad_bearer(especificacion):
    for ruta, metodo in [
        ("/api/auth/refresh", "post"),
        ("/api/auth/perfil", "get"),
        ("/api/pedidos/{pedido_id}/estado", "patch"),
        ("/api/pedidos/mis-pedidos", "get"),
    ]:
        assert {"BearerAuth": []} in especificacion["paths"][ruta][metodo]["security"]


def test_con_swagger_desactivado_no_existen_apidocs_ni_apispec(monkeypatch):
    monkeypatch.setattr(config["testing"], "SWAGGER_ENABLED", False)
    aplicacion = create_app("testing")
    cliente = aplicacion.test_client()
    assert cliente.get("/apidocs/").status_code == 404
    assert cliente.get("/apispec.json").status_code == 404
