"""Worker RQ — procesa los jobs encolados (database.md §5, RN-03).

Uso: python worker.py
"""
import logging
import os

import redis
from redis.exceptions import RedisError
from rq import Queue, Worker

from app.core.infrastructure.config_obligatoria import url_redis_produccion
from config import config

COLAS = ["default"]
logger = logging.getLogger(__name__)


class WorkerRaizAndina(Worker):
    def handle_job_success(self, job, queue, started_job_registry):
        # RQ 2.1 incluye la descripción aun con log_job_description=False.
        descripcion = job.description
        job.description = job.id
        try:
            return super().handle_job_success(job, queue, started_job_registry)
        finally:
            job.description = descripcion

    def handle_exception(self, job, *exc_info):
        # El registro fallido de RQ conserva su comportamiento. El registro
        # de consola omite argumentos y mensajes de excepción.
        self.log.error("Trabajo RQ fallido (%s), id=%s.", exc_info[0].__name__, job.id)


def conexion_redis_rq(**opciones) -> redis.Redis:
    """
    Conexión Redis cruda (sin decode_responses): RQ serializa los jobs con
    pickle y necesita bytes, a diferencia del cliente de `app.extensions`
    usado para el blocklist de JWT y el rate limiting.
    """
    entorno = os.getenv("FLASK_ENV", "development")
    redis_url = config[entorno].REDIS_URL
    if entorno == "production":
        redis_url = url_redis_produccion(redis_url)
    return redis.from_url(redis_url, **opciones)


if __name__ == "__main__":
    conexion = conexion_redis_rq()
    try:
        worker = WorkerRaizAndina(
            [Queue(nombre, connection=conexion) for nombre in COLAS],
            connection=conexion,
            log_job_description=False,
        )
        # RQ procesa también sus reintentos diferidos. Las tareas periódicas
        # pertenecen al proceso independiente de rq-scheduler.
        worker.work(with_scheduler=True)
    except RedisError as error:
        logger.error("Worker interrumpido (%s).", type(error).__name__)
        raise SystemExit(1) from None
    finally:
        conexion.close()
