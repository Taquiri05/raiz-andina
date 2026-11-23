"""Limitador de frecuencia por clave: Redis compartido entre réplicas, con respaldo local por proceso."""
import logging
import time
from typing import Any

logger = logging.getLogger(__name__)

# Compartido por proceso: el limitador se crea por solicitud.
_USOS_LOCALES: dict[str, float] = {}


class LimitadorFrecuenciaRedis:
    """`SET NX EX`: solo la primera operación de cada ventana obtiene permiso."""

    def __init__(self, redis_client: Any) -> None:
        self._redis = redis_client

    def permitir(self, clave: str, ventana_segundos: int) -> bool:
        try:
            return bool(self._redis.set(clave, "1", nx=True, ex=ventana_segundos))
        except Exception:  # Redis caído: se degrada a un límite local, nunca a consultar sin freno.
            logger.warning("Redis no disponible para el límite de conciliación; se usa límite local.")
            return self._permitir_local(clave, ventana_segundos)

    def _permitir_local(self, clave: str, ventana_segundos: int) -> bool:
        ahora = time.monotonic()
        if _USOS_LOCALES.get(clave, 0.0) > ahora:
            return False
        _USOS_LOCALES[clave] = ahora + ventana_segundos
        return True
