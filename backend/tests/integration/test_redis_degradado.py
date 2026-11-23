"""ESC-07: operaciones críticas continúan cuando Redis no responde."""
import redis

from app.extensions import limiter
from app.services import carta_service, pago_service


class RedisCaido:
    """Cliente Redis que falla de forma determinista en toda operación."""

    def __getattr__(self, _nombre):
        def fallar(*_args, **_kwargs):
            raise redis.exceptions.ConnectionError("redis no disponible")

        return fallar


class AlmacenRateLimitCaido:
    def check(self):
        return False


class LimitadorRateLimitCaido:
    def hit(self, *_args, **_kwargs):
        raise redis.exceptions.ConnectionError("redis no disponible")


def _pedido_invitado(client, sede_id, producto_id):
    return client.post(
        "/api/pedidos",
        json={
            "sede_id": sede_id,
            "modalidad": "RECOJO",
            "items": [{"producto_id": producto_id, "cantidad": 1}],
            "invitado_nombre": "Cliente sin Redis",
            "invitado_telefono": "987654321",
            "invitado_email": "cliente.redis@prueba.com",
        },
    )


def test_carta_caida_redis_se_lee_desde_mysql(
    client, categoria_pollos, platillo_visible, sede_demo, monkeypatch, caplog
):
    monkeypatch.setattr("app.modules.menu.bootstrap.get_redis", lambda: RedisCaido())

    primera = client.get(f"/api/categorias?sede_id={sede_demo.id}")
    segunda = client.get(f"/api/categorias?sede_id={sede_demo.id}")

    assert primera.status_code == 200
    assert segunda.status_code == 200
    assert primera.get_json() == segunda.get_json()
    avisos = [r for r in caplog.records if "Redis no disponible" in r.message]
    assert len(avisos) == 1


def test_crear_pedido_y_pago_persisten_con_redis_caido(
    client, categoria_pollos, platillo_visible, sede_demo, monkeypatch
):
    from app import extensions

    monkeypatch.setattr(extensions, "get_redis", lambda: RedisCaido())
    respuesta_pedido = _pedido_invitado(client, sede_demo.id, platillo_visible.id)
    assert respuesta_pedido.status_code == 201

    monkeypatch.setattr(
        client.application.extensions["pasarela_pago"],
        "crear_pago",
        lambda **_kwargs: {"id": "mp_redis_caido", "exitoso": None, "codigo_error": None},
    )
    respuesta_pago = client.post(
        f"/api/pedidos/{respuesta_pedido.get_json()['id']}/pagos",
        json={
            "metodo": "TARJETA",
            "monto": respuesta_pedido.get_json()["total"],
            "token_pago": "tkn_redis_caido",
        },
    )
    assert respuesta_pago.status_code == 201
    assert respuesta_pago.get_json()["estado"] == "PENDIENTE"


def test_login_usa_limite_local_si_falla_el_almacen_compartido(
    client, usuario_admin, monkeypatch
):
    # La primera petición detecta el fallo; las siguientes usan el backend
    # MemoryStorage interno de Flask-Limiter con el mismo 5/min decorado.
    monkeypatch.setattr(limiter, "_storage", AlmacenRateLimitCaido())
    monkeypatch.setattr(limiter, "_limiter", LimitadorRateLimitCaido())
    monkeypatch.setattr(limiter, "_storage_dead", False)

    for _ in range(5):
        respuesta = client.post(
            "/api/auth/login",
            json={"email": "admin@prueba.com", "password": "incorrecta"},
        )
        assert respuesta.status_code == 401

    respuesta = client.post(
        "/api/auth/login",
        json={"email": "admin@prueba.com", "password": "incorrecta"},
    )
    assert respuesta.status_code == 429


def test_ruta_jwt_y_logout_hacen_fail_open_si_redis_cae(
    client, token_admin, usuario_admin, monkeypatch, caplog
):
    from app import extensions

    monkeypatch.setattr(extensions, "get_redis", lambda: RedisCaido())

    perfil = client.get("/api/auth/perfil", headers=token_admin)
    logout = client.post("/api/auth/logout", headers=token_admin)
    # La revocación no pudo persistirse: mientras Redis siga caído, el mismo
    # access token permanece válido solo hasta su expiración de 15 minutos.
    perfil_despues_logout = client.get("/api/auth/perfil", headers=token_admin)

    assert perfil.status_code == 200
    assert logout.status_code == 200
    assert perfil_despues_logout.status_code == 200
    avisos = [r for r in caplog.records if "Redis no disponible" in r.message]
    assert len(avisos) == 1
