"""Worker RQ — procesa los jobs encolados (database.md §5, RN-03).

Uso: python worker.py
"""
import os

import redis
from rq import Queue, Worker

from config import config

COLAS = ["default"]


def _conexion_redis() -> redis.Redis:
    """
    Conexión Redis cruda (sin decode_responses): RQ serializa los jobs con
    pickle y necesita bytes, a diferencia del cliente de `app.extensions`
    usado para el blocklist de JWT y el rate limiting.
    """
    redis_url = config[os.getenv("FLASK_ENV", "development")].REDIS_URL
    return redis.from_url(redis_url)


if __name__ == "__main__":
    conexion = _conexion_redis()
    worker = Worker([Queue(nombre, connection=conexion) for nombre in COLAS], connection=conexion)
    worker.work()
