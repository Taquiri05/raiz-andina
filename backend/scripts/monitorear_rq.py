"""Emite métricas de RQ sin mostrar registros de trabajos ni datos de conexión."""

import json
import sys
from pathlib import Path

from redis.backoff import NoBackoff
from redis.exceptions import RedisError
from redis.retry import Retry
from rq import Queue, Worker
from rq_scheduler import Scheduler


def estado_rq(conexion, nombre_cola):
    cola = Queue(nombre_cola, connection=conexion)
    scheduler = Scheduler(nombre_cola, connection=conexion)
    return {
        "event": "rq.status",
        "queue": nombre_cola,
        "queued": len(cola),
        "scheduled_retries": conexion.zcard(cola.scheduled_job_registry.key),
        "failed": conexion.zcard(cola.failed_job_registry.key),
        "scheduled": scheduler.count(),
        "workers": Worker.count(queue=cola),
        "schedulers": sum(
            bool(conexion.hget(clave, "birth"))
            and not conexion.hexists(clave, "death")
            for clave in conexion.scan_iter(match=f"{scheduler.redis_scheduler_namespace_prefix}*")
        ),
    }


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from worker import COLAS, conexion_redis_rq

    with conexion_redis_rq(
        socket_connect_timeout=2, socket_timeout=2, retry=Retry(NoBackoff(), 0),
    ) as conexion:
        try:
            print(json.dumps(estado_rq(conexion, COLAS[0])))
        except RedisError as error:
            print(json.dumps({"event": "rq.unavailable", "error_type": type(error).__name__}))
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
