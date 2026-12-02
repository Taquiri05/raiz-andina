"""Comprobación de RQ solo con lecturas de Valkey, ejecutada en la tarea efímera."""
from datetime import timezone
import json
import signal
import sys
import time

from redis.backoff import NoBackoff
from redis.retry import Retry
from rq.utils import utcparse
from worker import conexion_redis_rq


def sample(redis):
    schedulers = []
    for key in redis.scan_iter(match="rq:scheduler_instance:*"):
        birth, death = redis.hmget(key, "birth", "death")
        if birth and not death and redis.ttl(key) > 0:
            schedulers.append(float(birth))
    workers = []
    for key in redis.scan_iter(match="rq:worker:*"):
        birth, death, heartbeat, queues, completed = redis.hmget(
            key, "birth", "death", "last_heartbeat", "queues", "successful_job_count",
        )
        if birth and heartbeat and not death and b"default" in (queues or b"").split(b","):
            timestamp = utcparse(heartbeat.decode()).replace(tzinfo=timezone.utc).timestamp()
            if 0 <= time.time() - timestamp < 420 and redis.ttl(key) > 0:
                started = utcparse(birth.decode()).replace(tzinfo=timezone.utc).timestamp()
                workers.append([key.rsplit(b":", 1)[1].decode(), started, timestamp, int(completed or 0)])
    return {"at": time.time(), "schedulers": sorted(schedulers), "workers": sorted(workers)}


def stop(_signal, _frame):
    raise SystemExit(0)


if __name__ == "__main__":
    remaining = int(sys.argv[1]) - int(time.time())
    if not 0 < remaining <= 285:
        sys.exit(2)
    signal.signal(signal.SIGALRM, stop)
    signal.signal(signal.SIGTERM, stop)
    signal.alarm(remaining)
    try:
        with conexion_redis_rq(socket_connect_timeout=2, socket_timeout=2,
                              retry=Retry(NoBackoff(), 0), lib_name=None, lib_version=None) as redis:
            while True:
                print("RUNTIME_RQ " + json.dumps(sample(redis), separators=(",", ":")), flush=True)
                time.sleep(5)
    except Exception as error:
        print("RUNTIME_RQ_ERROR " + type(error).__name__, flush=True)
        sys.exit(1)
