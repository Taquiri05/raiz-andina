"""ESC-07: cortocircuito del cliente Redis compartido, con reloj simulado y sin red."""
import threading

import fakeredis
import pytest
import redis

from app.extensions import (
    CircuitoRedisAbierto,
    CortocircuitoRedis,
    RedisConCortocircuito,
    crear_cliente_redis,
)

URL = "redis://redis-de-prueba:6379/0"


class Reloj:
    def __init__(self) -> None:
        self.ahora = 100.0

    def __call__(self) -> float:
        return self.ahora


class Red:
    """Sustituye la apertura del socket: cuenta intentos y puede tardar en fallar."""

    def __init__(self, reloj, demora_s=2.5) -> None:
        self.reloj = reloj
        self.demora_s = demora_s
        self.intentos = 0

    def conectar(self, _conexion):
        self.intentos += 1
        self.reloj.ahora += self.demora_s
        raise OSError("nombre no resuelto")


@pytest.fixture
def reloj():
    return Reloj()


@pytest.fixture
def red(reloj, monkeypatch):
    simulada = Red(reloj)
    monkeypatch.setattr(redis.Connection, "_connect", lambda conexion: simulada.conectar(conexion))
    return simulada


def _cliente_caido(reloj, ventana_s=5.0):
    cliente = crear_cliente_redis(URL, timeout_s=0.5, connect_timeout_s=0.5, ventana_s=ventana_s)
    cliente.cortocircuito = CortocircuitoRedis(ventana_s, reloj)
    return cliente


def _cliente_sano(reloj, servidor):
    """Cliente real con cortocircuito sobre un servidor fakeredis."""
    pool = redis.ConnectionPool(
        connection_class=fakeredis.FakeRedisConnection, server=servidor, decode_responses=True
    )
    cliente = RedisConCortocircuito(connection_pool=pool)
    cliente.cortocircuito = CortocircuitoRedis(5.0, reloj)
    return cliente


def _fallar():
    raise redis.exceptions.ConnectionError("caído")


def test_cliente_compartido_usa_tiempos_cortos_y_sin_reintentos():
    cliente = crear_cliente_redis(URL, timeout_s=0.5, connect_timeout_s=0.5, ventana_s=5)
    conexion = cliente.connection_pool.make_connection()

    assert conexion.socket_timeout == 0.5
    assert conexion.socket_connect_timeout == 0.5
    assert conexion.retry.get_retries() == 0
    assert conexion.encoder.decode_responses is True
    assert cliente.cortocircuito.ventana_s == 5


def test_app_sin_fakeredis_arma_el_cliente_con_la_configuracion():
    from flask import Flask

    from app.extensions import init_redis
    from config import Config

    app = Flask(__name__)
    app.config.from_object(Config)
    app.config.update(TESTING=False, USE_FAKE_REDIS=False, REDIS_URL=URL, REDIS_CORTOCIRCUITO_VENTANA_S=7.0)
    init_redis(app)

    cliente = app.extensions["redis"]
    assert isinstance(cliente, RedisConCortocircuito)
    assert cliente.cortocircuito.ventana_s == 7.0


@pytest.mark.parametrize("valor, esperado", [(None, 0.5), ("", 0.5), ("0", 0.5), ("-1", 0.5), ("1.5", 1.5)])
def test_duraciones_de_entorno(monkeypatch, valor, esperado):
    from config import _segundos

    if valor is None:
        monkeypatch.delenv("REDIS_PRUEBA_S", raising=False)
    else:
        monkeypatch.setenv("REDIS_PRUEBA_S", valor)
    assert _segundos("REDIS_PRUEBA_S", 0.5) == esperado


def test_abre_tras_un_fallo_y_las_siguientes_no_tocan_la_red(reloj, red):
    cliente = _cliente_caido(reloj)

    with pytest.raises(redis.exceptions.ConnectionError) as primero:
        cliente.get("k")
    assert not isinstance(primero.value, CircuitoRedisAbierto)
    for operacion in (lambda: cliente.get("k"), lambda: cliente.set("k", "1"), lambda: cliente.exists("k")):
        with pytest.raises(CircuitoRedisAbierto):
            operacion()
    assert red.intentos == 1


def test_timeout_tambien_abre_el_circuito(reloj):
    circuito = CortocircuitoRedis(5.0, reloj)

    def vencer():
        raise redis.exceptions.TimeoutError("lento")

    with pytest.raises(redis.exceptions.TimeoutError):
        circuito.ejecutar(vencer)
    with pytest.raises(CircuitoRedisAbierto):
        circuito.ejecutar(lambda: "no debe ejecutarse")


def test_el_error_en_abierto_lo_capturan_los_except_actuales():
    assert issubclass(CircuitoRedisAbierto, redis.exceptions.ConnectionError)
    assert issubclass(CircuitoRedisAbierto, redis.exceptions.RedisError)


@pytest.mark.parametrize(
    "error", [redis.exceptions.ResponseError("WRONGTYPE"), redis.exceptions.MaxConnectionsError("pool")]
)
def test_errores_que_no_son_caida_no_abren_el_circuito(reloj, error):
    circuito = CortocircuitoRedis(5.0, reloj)

    def operacion():
        raise error

    with pytest.raises(type(error)):
        circuito.ejecutar(operacion)
    assert not circuito.abierto


def test_solo_una_sonda_concurrente_por_ventana(reloj):
    circuito = CortocircuitoRedis(5.0, reloj)
    with pytest.raises(redis.exceptions.ConnectionError):
        circuito.ejecutar(_fallar)
    reloj.ahora += 5

    dentro, liberar = threading.Event(), threading.Event()
    sondas, rechazos = [], []

    def sonda_lenta():
        sondas.append(1)
        dentro.set()
        assert liberar.wait(5)
        _fallar()

    def llamar():
        try:
            circuito.ejecutar(sonda_lenta)
        except CircuitoRedisAbierto:
            rechazos.append(1)
        except redis.exceptions.ConnectionError:
            pass

    primera = threading.Thread(target=llamar)
    primera.start()
    assert dentro.wait(5)
    reloj.ahora += 60  # aunque la sonda tarde más que la ventana, no entra otra
    otras = [threading.Thread(target=llamar) for _ in range(7)]
    for hilo in otras:
        hilo.start()
    for hilo in otras:
        hilo.join(5)
    liberar.set()
    primera.join(5)

    assert (len(sondas), len(rechazos)) == (1, 7)
    # La sonda falló: se reabre la ventana completa desde ese momento.
    reloj.ahora += 4.9
    with pytest.raises(CircuitoRedisAbierto):
        circuito.ejecutar(lambda: "no")
    reloj.ahora += 0.1
    assert circuito.ejecutar(lambda: "sí") == "sí"


@pytest.mark.parametrize("error", [None, redis.exceptions.ResponseError("OOM"), redis.exceptions.WatchError()])
def test_sonda_con_respuesta_del_servidor_cierra_el_circuito(reloj, error):
    circuito = CortocircuitoRedis(5.0, reloj)
    with pytest.raises(redis.exceptions.ConnectionError):
        circuito.ejecutar(_fallar)
    reloj.ahora += 5

    def sonda():
        if error:
            raise error
        return "PONG"

    if error:
        with pytest.raises(type(error)):
            circuito.ejecutar(sonda)
    else:
        assert circuito.ejecutar(sonda) == "PONG"
    assert not circuito.abierto


def test_sonda_interrumpida_no_bloquea_el_circuito_para_siempre(reloj):
    circuito = CortocircuitoRedis(5.0, reloj)
    with pytest.raises(redis.exceptions.ConnectionError):
        circuito.ejecutar(_fallar)
    reloj.ahora += 5

    def interrumpir():
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        circuito.ejecutar(interrumpir)
    reloj.ahora += 5
    assert circuito.ejecutar(lambda: "ok") == "ok"


def test_una_llamada_en_vuelo_que_falla_no_alarga_la_ventana(reloj):
    circuito = CortocircuitoRedis(5.0, reloj)

    def en_vuelo():
        with pytest.raises(redis.exceptions.ConnectionError):
            circuito.ejecutar(_fallar)  # otra llamada abre el circuito mientras esta sigue
        reloj.ahora += 3
        _fallar()

    with pytest.raises(redis.exceptions.ConnectionError):
        circuito.ejecutar(en_vuelo)
    reloj.ahora += 2
    assert circuito.ejecutar(lambda: "sonda") == "sonda"


def test_recuperacion_tras_la_ventana(reloj):
    servidor = fakeredis.FakeServer()
    cliente = _cliente_sano(reloj, servidor)
    assert cliente.set("k", "ñandú") is True

    servidor.connected = False
    with pytest.raises(redis.exceptions.ConnectionError):
        cliente.get("k")
    servidor.connected = True
    with pytest.raises(CircuitoRedisAbierto):  # Redis ya volvió, pero la ventana sigue
        cliente.get("k")
    reloj.ahora += 5

    assert cliente.get("k") == "ñandú"
    assert not cliente.cortocircuito.abierto


def test_cliente_sano_conserva_comandos_pipelines_watch_y_pubsub(reloj):
    cliente = _cliente_sano(reloj, fakeredis.FakeServer())

    assert cliente.set("a", "1", nx=True, ex=30) is True
    assert cliente.set("a", "2", nx=True, ex=30) is None
    assert cliente.get("a") == "1"
    assert cliente.pipeline().execute() == []
    assert cliente.pipeline().incr("a").get("a").execute() == [2, "2"]
    assert cliente.pipeline(transaction=False).sadd("s", "x").smembers("s").execute() == [1, {"x"}]
    with cliente.pipeline() as pipeline:
        pipeline.watch("a")
        assert pipeline.get("a") == "2"
        pipeline.multi()
        pipeline.incr("a")
        assert pipeline.execute() == [3]
    script = cliente.pipeline()
    cliente.register_script("return 1")  # el registro no usa la red
    assert script.set("b", "1").execute() == [True]
    with cliente.pubsub(ignore_subscribe_messages=True) as suscripcion:
        suscripcion.subscribe("canal")
        cliente.publish("canal", "hola")
        mensajes = [suscripcion.get_message(timeout=0.1) for _ in range(3)]
    assert "hola" in [m["data"] for m in mensajes if m]
    assert not cliente.cortocircuito.abierto


def test_watch_conflictivo_no_abre_el_circuito(reloj):
    cliente = _cliente_sano(reloj, fakeredis.FakeServer())
    cliente.set("a", "1")

    with cliente.pipeline() as pipeline:
        pipeline.watch("a")
        cliente.set("a", "2")
        pipeline.multi()
        pipeline.incr("a")
        with pytest.raises(redis.exceptions.WatchError):
            pipeline.execute()
    assert not cliente.cortocircuito.abierto


@pytest.mark.parametrize(
    "usar",
    [
        lambda c: c.pipeline().set("a", "1").execute(),
        lambda c: c.pipeline(transaction=False).get("a").execute(),
        lambda c: c.pipeline().watch("a"),
    ],
    ids=["transaccion", "sin-transaccion", "watch"],
)
def test_pipelines_abren_el_circuito_y_luego_no_tocan_la_red(reloj, red, usar):
    cliente = _cliente_caido(reloj)

    with pytest.raises(redis.exceptions.ConnectionError):
        usar(cliente)
    with pytest.raises(CircuitoRedisAbierto):
        usar(cliente)
    with pytest.raises(CircuitoRedisAbierto):
        cliente.get("a")
    assert red.intentos == 1


def test_pipeline_en_watch_se_descarta_sin_red_si_el_circuito_abre(reloj):
    servidor = fakeredis.FakeServer()
    cliente = _cliente_sano(reloj, servidor)

    pipeline = cliente.pipeline()
    pipeline.watch("a")
    servidor.connected = False
    with pytest.raises(redis.exceptions.ConnectionError):
        cliente.get("a")
    with pytest.raises(CircuitoRedisAbierto):
        pipeline.get("a")

    assert pipeline.watching is False
    assert pipeline.connection is None
