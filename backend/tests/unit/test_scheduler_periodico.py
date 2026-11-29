"""Regresión de tareas programadas con Redis simulado y jobs sin efectos externos."""

from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import fakeredis
import pytest
from redis.exceptions import ConnectionError
from rq import Queue, SimpleWorker, Worker
from rq.timeouts import TimerDeathPenalty

import scheduler
from worker import WorkerRaizAndina


def trabajo_seguro():
    return 7


def trabajo_fallido():
    raise ValueError("fallo de prueba")


@pytest.fixture
def redis():
    return fakeredis.FakeRedis()


def test_preserva_los_ocho_intervalos_y_el_cron_utc(redis):
    ejecutor = scheduler.SchedulerPeriodico(connection=redis)
    ejecutor.registrar_tareas()
    assert len(scheduler.TAREAS_PERIODICAS) == 8
    for job, fecha in ejecutor.get_jobs(with_times=True):
        if "cron_string" in job.meta:
            assert (fecha.hour, fecha.minute, job.meta["cron_string"]) == (8, 0, "0 8 * * *")
        else:
            assert job.meta["interval"] == scheduler.TAREAS_PERIODICAS[job.func_name]
    assert scheduler.proximo_cron("0 8 * * *", datetime(2026, 11, 29, 7, tzinfo=timezone.utc)) == (
        datetime(2026, 11, 29, 8, tzinfo=timezone.utc)
    )


def test_adopta_tarea_historica_y_elimina_duplicado_sin_resetear_fecha(redis):
    ejecutor = scheduler.SchedulerPeriodico(connection=redis)
    nombre = "app.jobs.pedido_jobs.ejecutar_cancelacion_automatica"
    fecha = datetime(2025, 1, 1, tzinfo=timezone.utc)
    antiguo = ejecutor.schedule(fecha, nombre, interval=60)
    otro = ejecutor.schedule(datetime.now(timezone.utc), nombre, interval=60)
    ejecutor.registrar_tareas()
    scheduler.SchedulerPeriodico(connection=redis).registrar_tareas()
    assert len(list(ejecutor.get_jobs())) == 8
    assert redis.zscore(ejecutor.scheduled_jobs_key, antiguo.id) == fecha.timestamp()
    assert redis.zscore(ejecutor.scheduled_jobs_key, otro.id) is None


@pytest.mark.parametrize("funcion", [trabajo_seguro, trabajo_fallido])
def test_transferencia_reinicio_y_ejecucion(redis, monkeypatch, funcion):
    nombre = f"{funcion.__module__}.{funcion.__name__}"
    monkeypatch.setattr(scheduler, "TAREAS_PERIODICAS", {nombre: 60})
    primero = scheduler.SchedulerPeriodico(connection=redis)
    primero.enqueue_jobs()
    segundo = scheduler.SchedulerPeriodico(connection=redis)
    segundo.enqueue_jobs()
    cola = Queue(connection=redis)
    assert len(cola.job_ids) == 1
    programado, = list(segundo.get_jobs())
    assert cola.job_ids != [programado.id]
    worker = SimpleWorker([cola], name=uuid4().hex, connection=redis)
    worker.death_penalty_class = TimerDeathPenalty
    worker.work(burst=True, logging_level="CRITICAL")
    assert len(cola) == 0
    assert cola.finished_job_registry.count == int(funcion is trabajo_seguro)
    assert cola.failed_job_registry.count == int(funcion is trabajo_fallido)


def test_worker_redacta_argumentos_del_log_de_exito(monkeypatch):
    job = SimpleNamespace(id="job-1", description="trabajo(dato_privado)")
    registros = []
    monkeypatch.setattr(
        Worker, "handle_job_success",
        lambda _self, trabajo, _cola, _registro: registros.append(trabajo.description),
    )
    worker = object.__new__(WorkerRaizAndina)
    worker.handle_job_success(job, None, None)
    assert registros == ["job-1"]
    assert job.description == "trabajo(dato_privado)"


def test_falla_antes_de_commit_conserva_el_vencimiento(redis, monkeypatch):
    nombre = f"{trabajo_seguro.__module__}.{trabajo_seguro.__name__}"
    monkeypatch.setattr(scheduler, "TAREAS_PERIODICAS", {nombre: 60})
    ejecutor = scheduler.SchedulerPeriodico(connection=redis)
    ejecutor.registrar_tareas()
    job, = list(ejecutor.get_jobs())
    vencimiento = redis.zscore(ejecutor.scheduled_jobs_key, job.id)
    fabrica = redis.pipeline

    def fallar(*args, **kwargs):
        raise ConnectionError("fallo de prueba antes de confirmar")

    with monkeypatch.context() as doble:
        transaccion = fabrica()
        doble.setattr(transaccion, "execute", fallar)
        doble.setattr(redis, "pipeline", lambda *a, **kw: transaccion)
        with pytest.raises(ConnectionError):
            ejecutor.enqueue_job(job)
    assert len(Queue(connection=redis)) == 0
    assert redis.zscore(ejecutor.scheduled_jobs_key, job.id) == vencimiento
    ejecutor.enqueue_job(job)
    assert len(Queue(connection=redis)) == 1
