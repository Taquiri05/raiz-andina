"""Adaptador Redis de la carta pública por sede."""
import json
from collections.abc import Callable

import redis as redis_lib

from app.extensions import registrar_redis_no_disponible, registrar_redis_recuperado

TTL_CACHE_CARTA_SEGUNDOS = 5 * 60
PREFIJO_CACHE_CARTA = "carta:publica:sede:"
PREFIJO_CACHE_MAS_VENDIDOS = "carta:mas-vendido:sede:"
CLAVE_SEDES_CACHEADAS = "carta:publica:sedes"
PREFIJO_CLAVES_MAS_VENDIDOS = "carta:mas-vendido:claves:"
CLAVE_CACHE_ACIERTOS = "carta:cache:aciertos"
CLAVE_CACHE_FALLOS = "carta:cache:fallos"


def clave_cache_carta(sede_id: int) -> str:
    return f"{PREFIJO_CACHE_CARTA}{sede_id}"


def clave_cache_mas_vendidos(sede_id: int, fecha_corte) -> str:
    return f"{PREFIJO_CACHE_MAS_VENDIDOS}{sede_id}:{fecha_corte.isoformat()}"


def clave_claves_mas_vendidos(sede_id: int) -> str:
    return f"{PREFIJO_CLAVES_MAS_VENDIDOS}{sede_id}"


class RedisCartaCache:
    """Caché opcional con degradación a la consulta recibida por parámetro."""

    def __init__(self, redis_provider: Callable[[], object]) -> None:
        self._redis_provider = redis_provider

    def obtener_o_cargar(self, sede_id: int, cargar: Callable[[int], list[dict]]) -> list[dict]:
        clave = clave_cache_carta(sede_id)
        try:
            redis = self._redis_provider()
            valor_cacheado = redis.get(clave)
        except redis_lib.exceptions.RedisError as error:
            registrar_redis_no_disponible("leer caché de carta", error)
            return cargar(sede_id)
        if valor_cacheado is not None:
            try:
                redis.incr(CLAVE_CACHE_ACIERTOS)
            except redis_lib.exceptions.RedisError as error:
                registrar_redis_no_disponible("registrar acierto de caché", error)
            else:
                registrar_redis_recuperado()
            return json.loads(valor_cacheado)
        carta = cargar(sede_id)
        try:
            redis.incr(CLAVE_CACHE_FALLOS)
            redis.set(clave, json.dumps(carta), ex=TTL_CACHE_CARTA_SEGUNDOS)
            redis.sadd(CLAVE_SEDES_CACHEADAS, sede_id)
        except redis_lib.exceptions.RedisError as error:
            registrar_redis_no_disponible("guardar caché de carta", error)
        else:
            registrar_redis_recuperado()
        return carta

    def obtener_mas_vendidos(self, sede_id, fecha_corte, cargar: Callable[[int], tuple[int, ...]]) -> tuple[int, ...]:
        """Ranking D1 por sede y día, con TTL corto y degradación segura."""
        clave = clave_cache_mas_vendidos(sede_id, fecha_corte)
        try:
            redis = self._redis_provider()
            valor_cacheado = redis.get(clave)
        except redis_lib.exceptions.RedisError as error:
            registrar_redis_no_disponible("leer caché de más vendido", error)
            return tuple(cargar(sede_id))
        if valor_cacheado is not None:
            registrar_redis_recuperado()
            return tuple(json.loads(valor_cacheado))
        ranking = tuple(cargar(sede_id))
        try:
            redis.set(clave, json.dumps(ranking), ex=TTL_CACHE_CARTA_SEGUNDOS)
            redis.sadd(clave_claves_mas_vendidos(sede_id), clave)
        except redis_lib.exceptions.RedisError as error:
            registrar_redis_no_disponible("guardar caché de más vendido", error)
        else:
            registrar_redis_recuperado()
        return ranking

    def invalidar_sede(self, sede_id: int) -> None:
        try:
            redis = self._redis_provider()
            redis.delete(clave_cache_carta(sede_id))
            redis.srem(CLAVE_SEDES_CACHEADAS, sede_id)
            claves_mas_vendidos = redis.smembers(clave_claves_mas_vendidos(sede_id))
            if claves_mas_vendidos:
                redis.delete(*claves_mas_vendidos)
            redis.delete(clave_claves_mas_vendidos(sede_id))
        except redis_lib.exceptions.RedisError as error:
            registrar_redis_no_disponible("invalidar caché de carta", error)
        else:
            registrar_redis_recuperado()

    def invalidar_todas_las_sedes(self) -> None:
        try:
            redis = self._redis_provider()
            sedes = redis.smembers(CLAVE_SEDES_CACHEADAS)
            if sedes:
                redis.delete(*(clave_cache_carta(int(sede_id)) for sede_id in sedes))
            redis.delete(CLAVE_SEDES_CACHEADAS)
        except redis_lib.exceptions.RedisError as error:
            registrar_redis_no_disponible("invalidar caché de carta", error)
        else:
            registrar_redis_recuperado()

    def metricas(self) -> dict:
        try:
            redis = self._redis_provider()
            aciertos = int(redis.get(CLAVE_CACHE_ACIERTOS) or 0)
            fallos = int(redis.get(CLAVE_CACHE_FALLOS) or 0)
        except redis_lib.exceptions.RedisError as error:
            registrar_redis_no_disponible("leer métricas de caché", error)
            return {"aciertos": 0, "fallos": 0, "total": 0, "tasa_acierto": 0.0, "degradado": True}
        registrar_redis_recuperado()
        total = aciertos + fallos
        return {"aciertos": aciertos, "fallos": fallos, "total": total, "tasa_acierto": aciertos / total if total else 0.0}
