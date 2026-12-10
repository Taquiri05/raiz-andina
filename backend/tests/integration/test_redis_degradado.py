"""ESC-07: operaciones críticas continúan cuando Redis no responde."""
import pytest
import redis

from app.extensions import CortocircuitoRedis, crear_cliente_redis, limiter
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
        headers={"X-Seguimiento-Token": respuesta_pedido.get_json()["token_seguimiento"]},
        json={
            "metodo": "TARJETA",
            "monto": respuesta_pedido.get_json()["total"],
            "token_pago": {"token": "tkn_redis_caido", "payment_method_id": "visa", "installments": 1},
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


@pytest.mark.parametrize("marca", ["error", "ilegible", "circuito"])
def test_refresh_sin_revocacion_verificable_devuelve_503_sin_emitir(
    app, client, usuario_admin, token_admin, monkeypatch, caplog, marca
):
    login = client.post("/api/auth/login", json={"email": "admin@prueba.com", "password": "Admin123!"})
    assert login.status_code == 200
    refresh = login.get_json()["refresh_token"]
    cabecera = {"Authorization": f"Bearer {refresh}"}
    sano = app.extensions["redis"]

    class RedisSinMarca:
        def exists(self, _clave):
            return 0

        def get(self, _clave):
            if marca == "error":
                raise redis.exceptions.ConnectionError("detalle privado simulado")
            if marca == "circuito":
                from app.extensions import CircuitoRedisAbierto

                raise CircuitoRedisAbierto("detalle privado simulado")
            return "marca ilegible"

    monkeypatch.setitem(app.extensions, "redis", RedisSinMarca())
    respuesta = client.post("/api/auth/refresh", headers=cabecera)

    assert respuesta.status_code == 503
    assert respuesta.get_json() == {"error": "No se pudo verificar la sesión. Intente nuevamente."}
    assert respuesta.headers["Cache-Control"] == "no-store"
    assert refresh not in caplog.text
    assert "detalle privado simulado" not in caplog.text
    assert client.get("/api/auth/perfil", headers=token_admin).status_code == 200

    monkeypatch.setitem(app.extensions, "redis", sano)
    recuperado = client.post("/api/auth/refresh", headers=cabecera)
    assert recuperado.status_code == 200
    assert "access_token" in recuperado.get_json()


class RedLenta:
    """Cliente real con cortocircuito cuya conexión tarda 2,5 s simulados en fallar (DNS de un Redis detenido)."""

    def __init__(self, app, monkeypatch):
        self.ahora = 100.0
        self.intentos = 0
        monkeypatch.setattr(redis.Connection, "_connect", lambda _conexion: self._conectar())
        cliente = crear_cliente_redis(
            "redis://redis-de-prueba:6379/0", timeout_s=0.5, connect_timeout_s=0.5, ventana_s=5
        )
        cliente.cortocircuito = CortocircuitoRedis(5, lambda: self.ahora)
        self.cliente = cliente
        self.anterior = app.extensions["redis"]
        monkeypatch.setitem(app.extensions, "redis", cliente)

    def _conectar(self):
        self.intentos += 1
        self.ahora += 2.5
        raise OSError("nombre no resuelto")


@pytest.fixture
def red_lenta(app, monkeypatch):
    return RedLenta(app, monkeypatch)


def test_carta_con_redis_lento_hace_un_solo_intento_de_red_por_ventana(
    client, categoria_pollos, platillo_visible, sede_demo, red_lenta
):
    def pedir_carta(veces):
        for _ in range(veces):
            respuesta = client.get(f"/api/categorias?sede_id={sede_demo.id}")
            assert respuesta.status_code == 200
            assert respuesta.get_json()[0]["platillos"]

    pedir_carta(20)
    assert red_lenta.intentos == 1
    red_lenta.ahora += 5
    pedir_carta(20)
    assert red_lenta.intentos == 2


def test_carta_y_blocklist_responden_con_el_circuito_abierto(
    client, categoria_pollos, platillo_visible, sede_demo, token_admin, usuario_admin, red_lenta
):
    with pytest.raises(redis.exceptions.ConnectionError):
        red_lenta.cliente.get("abrir")

    carta = client.get(f"/api/categorias?sede_id={sede_demo.id}")
    perfil = client.get("/api/auth/perfil", headers=token_admin)
    logout = client.post("/api/auth/logout", headers=token_admin)

    assert (carta.status_code, perfil.status_code, logout.status_code) == (200, 200, 200)
    assert carta.get_json()[0]["platillos"]
    assert red_lenta.intentos == 1


def test_la_app_vuelve_a_usar_redis_tras_la_ventana(
    app, client, categoria_pollos, platillo_visible, sede_demo, token_admin, usuario_admin, red_lenta, monkeypatch
):
    assert client.get(f"/api/categorias?sede_id={sede_demo.id}").status_code == 200

    # Redis vuelve: la misma operación de red ahora funciona (servidor en memoria).
    sano = red_lenta.anterior
    original = redis.Redis.execute_command

    def redis_recuperado(cliente, *args, **opciones):
        return original(sano if cliente is red_lenta.cliente else cliente, *args, **opciones)

    monkeypatch.setattr(redis.Redis, "execute_command", redis_recuperado)
    client.get(f"/api/categorias?sede_id={sede_demo.id}")
    assert not sano.exists(f"carta:publica:sede:{sede_demo.id}")  # ventana aún abierta

    red_lenta.ahora += 5
    assert client.get(f"/api/categorias?sede_id={sede_demo.id}").status_code == 200
    assert not red_lenta.cliente.cortocircuito.abierto
    assert sano.exists(f"carta:publica:sede:{sede_demo.id}")

    assert client.post("/api/auth/logout", headers=token_admin).status_code == 200
    assert client.get("/api/auth/perfil", headers=token_admin).status_code == 401
