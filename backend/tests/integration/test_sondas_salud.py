"""El contrato de salud se conserva incluso si fallan sus dependencias."""

from re import fullmatch
from unittest.mock import Mock

import pytest
from redis.exceptions import ConnectionError, TimeoutError
from sqlalchemy.exc import OperationalError

from app.core.infrastructure.observabilidad import _filtrar_evento


def test_sondas_sanas_y_correlacion(client):
    respuesta = client.get("/api/health/ready", headers={"X-Request-ID": "dato-del-cliente"})
    assert respuesta.status_code == 200
    assert respuesta.json == {"status": "ok", "dependencies": {"mysql": "ok", "redis": "ok"}}
    assert fullmatch(r"[a-f0-9]{32}", respuesta.headers["X-Request-ID"])
    assert respuesta.headers["X-Request-ID"] != client.get("/api/health/live").headers["X-Request-ID"]


@pytest.mark.parametrize("falla_mysql,falla_redis", [(True, False), (False, True), (True, True)])
def test_dependencias_caidas_no_impiden_liveness(
    app, client, monkeypatch, caplog, falla_mysql, falla_redis,
):
    dato = "valor-privado-de-la-conexion"
    if falla_mysql:
        monkeypatch.setattr(
            app.extensions["sonda_sql"], "connect", Mock(side_effect=OperationalError("", {}, Exception(dato))),
        )
    if falla_redis:
        monkeypatch.setattr(app.extensions["sonda_redis"], "ping", Mock(side_effect=TimeoutError(dato)))
    assert client.get("/api/health/live").json == {"status": "ok"}
    assert client.get("/api/health").json == {"status": "ok", "message": "API Raíz Andina"}
    respuesta = client.get("/api/health/ready")
    assert respuesta.status_code == 503
    assert respuesta.json["dependencies"] == {
        "mysql": "unavailable" if falla_mysql else "ok",
        "redis": "unavailable" if falla_redis else "ok",
    }
    assert respuesta.json["codigo"] == "DEPENDENCIAS_NO_DISPONIBLES"
    assert dato not in respuesta.get_data(as_text=True)
    assert dato not in caplog.text


def test_sonda_usa_limites_propios_en_redis(app, client, monkeypatch):
    from app.core.infrastructure.sondas_salud import configurar_sondas

    with monkeypatch.context() as valores:
        valores.setitem(app.config, "TESTING", False)
        valores.setitem(app.config, "USE_FAKE_REDIS", False)
        valores.setitem(app.config, "REDIS_URL", "redis://127.0.0.1:1")
        configurar_sondas(app, app.extensions["sonda_sql"], None)
    sonda = app.extensions["sonda_redis"]
    opciones = sonda.connection_pool.connection_kwargs
    assert opciones["socket_timeout"] == opciones["socket_connect_timeout"] == 0.5
    monkeypatch.setattr(sonda, "ping", Mock(side_effect=ConnectionError("error privado")))
    assert client.get("/api/health/ready").status_code == 503
    sonda.close()


def test_sentry_filtra_credenciales_cuerpos_y_mensajes():
    evento = {
        "event_id": "a" * 32,
        "request": {"data": "secreto", "headers": {"Authorization": "secreto"}},
        "breadcrumbs": {"values": [{"message": "secreto"}]},
        "exception": {"values": [{"type": "RuntimeError", "value": "secreto"}]},
        "user": {"email": "secreto"},
    }
    assert _filtrar_evento(evento, {}) == {
        "event_id": "a" * 32, "exception": {"values": [{"type": "RuntimeError"}]},
    }
    assert _filtrar_evento({"message": "secreto"}, {}) is None
