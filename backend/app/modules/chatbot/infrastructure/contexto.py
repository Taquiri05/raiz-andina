"""Historial estructurado efímero y cuotas compartidas entre réplicas."""
from contextlib import contextmanager
import hashlib
import logging
import json
import time
from secrets import token_urlsafe

from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import RedisError, TimeoutError as RedisTimeoutError, WatchError

from ..application.ports import CuotaAgotada, SesionNoDisponible


def _clave(texto: str) -> str:
    return hashlib.sha256(texto.encode()).hexdigest()


def _fallo_redis(error, operacion):
    if isinstance(error, RedisTimeoutError):
        return SesionNoDisponible(operacion, "redis_timeout")
    if isinstance(error, RedisConnectionError):
        return SesionNoDisponible(operacion, "redis_conexion")
    return SesionNoDisponible(operacion)


class SesionesChat:
    def __init__(self, redis, ttl, por_origen, global_min, global_dia):
        self._redis = redis
        self._ttl = ttl
        self._limites = por_origen, global_min, global_dia

    def cargar(self, conversacion: str | None, origen: str) -> tuple[str, dict]:
        try:
            if conversacion:
                previo = self._redis.get("chatbot:contexto:" + conversacion)
                if previo:
                    datos = json.loads(previo)
                    if datos["origen"] == _clave(origen):
                        return conversacion, datos["contexto"]
            return token_urlsafe(32), {}
        except RedisError as error:
            raise _fallo_redis(error, "leer_contexto") from None
        except (ValueError, KeyError, TypeError):
            raise SesionNoDisponible("leer_contexto", "redis_contexto_invalido") from None

    @contextmanager
    def turno(self, conversacion):
        dueño = token_urlsafe(24)
        clave_turno = f"chatbot:en_curso:{conversacion}"
        ocupadas = []
        try:
            try:
                if not self._redis.set(clave_turno, dueño, ex=25, nx=True):
                    raise CuotaAgotada
                ocupadas.append(clave_turno)
                for numero in range(4):
                    clave = f"chatbot:cupo:{numero}"
                    if self._redis.set(clave, dueño, ex=25, nx=True):
                        ocupadas.append(clave)
                        break
                else:
                    raise CuotaAgotada
            except RedisError as error:
                raise _fallo_redis(error, "cupo") from None
            yield clave_turno, dueño
        finally:
            for clave in reversed(ocupadas):
                try:
                    self._liberar(clave, dueño)
                except RedisError:
                    logging.getLogger(__name__).warning("chatbot.cupo_liberacion_diferida")

    @staticmethod
    def _propietario(valor, dueño):
        return valor in (dueño, dueño.encode())

    def _liberar(self, clave, dueño):
        try:
            with self._redis.pipeline(transaction=True) as pipe:
                pipe.watch(clave)
                if self._propietario(pipe.get(clave), dueño):
                    pipe.multi()
                    pipe.delete(clave)
                    pipe.execute()
        except WatchError:
            pass

    def _cuota(self, ventanas, repetido=None, operacion="cuota"):
        claves = [c for c, _, _ in ventanas]
        try:
            for _ in range(3):
                try:
                    with self._redis.pipeline(transaction=True) as pipe:
                        pipe.watch(*claves, *((repetido,) if repetido else ()))
                        if repetido and pipe.get(repetido):
                            raise CuotaAgotada
                        actuales = pipe.mget(claves)
                        if any(int(n or 0) >= v[2] for n, v in zip(actuales, ventanas, strict=True)):
                            raise CuotaAgotada
                        pipe.multi()
                        if repetido:
                            pipe.set(repetido, "1", ex=2)
                        for clave, ttl, _ in ventanas:
                            pipe.incr(clave).expire(clave, ttl)
                        pipe.execute()
                        return
                except WatchError:
                    continue
            raise CuotaAgotada
        except RedisError as error:
            raise _fallo_redis(error, operacion) from None

    def admitir(self, origen: str, mensaje: str, conversacion: str):
        minuto = int(time.time()) // 60
        dia = minuto // (24 * 60)
        huella_origen = _clave(origen)
        por_conversacion, global_min, global_dia = self._limites
        repetido = f"chatbot:repite:{conversacion}:{_clave(mensaje.casefold().strip())}"
        self._cuota((
            (f"chatbot:turnos:{minuto}:{conversacion}", 120, por_conversacion),
            (f"chatbot:origen:{minuto}:{huella_origen}", 120, min(self._limite_minuto_origen(), 2 * por_conversacion)),
            (f"chatbot:origen-dia:{dia}:{huella_origen}", 2 * 86400, self._limite_diario_origen()),
            (f"chatbot:min:{minuto}", 120, global_min),
            (f"chatbot:dia:{dia}", 2 * 86400, global_dia),
        ), repetido)

    def _limite_minuto_origen(self):
        return max(1, self._limites[1] // 2)

    def _limite_diario_origen(self):
        return max(1, self._limites[2] // 4)

    def admitir_proveedor(self, origen: str):
        minuto = int(time.time()) // 60
        dia = minuto // (24 * 60)
        huella_origen = _clave(origen)
        self._cuota((
            (f"chatbot:groq:origen-min:{minuto}:{huella_origen}", 120, self._limite_minuto_origen()),
            (f"chatbot:groq:origen-dia:{dia}:{huella_origen}", 2 * 86400, self._limite_diario_origen()),
            (f"chatbot:groq:min:{minuto}", 120, self._limites[1]),
            (f"chatbot:groq:dia:{dia}", 2 * 86400, self._limites[2]),
        ), operacion="cuota_proveedor")

    def guardar(self, conversacion: str, origen: str, contexto: dict, turno):
        clave, dueño = turno
        try:
            with self._redis.pipeline(transaction=True) as pipe:
                pipe.watch(clave)
                if not self._propietario(pipe.get(clave), dueño):
                    raise CuotaAgotada
                pipe.multi()
                pipe.set("chatbot:contexto:" + conversacion,
                         json.dumps({"origen": _clave(origen), "contexto": contexto}), ex=self._ttl)
                pipe.execute()
        except WatchError:
            raise CuotaAgotada from None
        except RedisError as error:
            raise _fallo_redis(error, "guardar_contexto") from None
