"""Registra y transfiere las tareas periódicas a la cola default de RQ."""

import logging
from datetime import datetime, timezone

from crontab import CronTab
from redis.backoff import NoBackoff
from redis.exceptions import RedisError, WatchError
from redis.retry import Retry
from rq_scheduler import Scheduler
from worker import COLAS, conexion_redis_rq

logger = logging.getLogger(__name__)

# 03:00 Lima equivale a 08:00 UTC. Los intervalos son los de la versión anterior.
TAREAS_PERIODICAS = {
    "app.modules.pedidos.presentation.jobs.ejecutar_cancelacion_automatica": 60,
    "app.modules.pagos.presentation.jobs.ejecutar_conciliacion_pagos": 120,
    "app.modules.pedidos.presentation.jobs.ejecutar_alerta_pedidos_demorados": 60,
    "app.modules.reservas.presentation.jobs.ejecutar_cancelacion_no_show": 60,
    "app.modules.atencion_mesa.presentation.jobs.ejecutar_reconciliacion_mesas": 60,
    "app.modules.lista_espera.presentation.jobs.ejecutar_ciclo_lista_espera": 60,
    "app.modules.pagos.presentation.jobs.ejecutar_reintento_reembolsos_tardios": 120,
    "app.modules.fidelizacion.presentation.jobs.ejecutar_recalculo_niveles": "0 8 * * *",
}

_ALIAS_HISTORICOS = {
    "app.jobs.pedido_jobs.ejecutar_cancelacion_automatica":
        "app.modules.pedidos.presentation.jobs.ejecutar_cancelacion_automatica",
    "app.jobs.pedido_jobs.ejecutar_alerta_pedidos_demorados":
        "app.modules.pedidos.presentation.jobs.ejecutar_alerta_pedidos_demorados",
    "app.jobs.pago_jobs.ejecutar_conciliacion_pagos":
        "app.modules.pagos.presentation.jobs.ejecutar_conciliacion_pagos",
}


def proximo_cron(frecuencia, ahora):
    return CronTab(frecuencia).next(now=ahora, return_datetime=True)


class SchedulerPeriodico(Scheduler):
    """Pospone cada ocurrencia y la encola con su propio ID en una transacción."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.periodicos_registrados = False

    def registrar_tareas(self):
        conservadas = set()
        for job in self.get_jobs():
            nombre = _ALIAS_HISTORICOS.get(job.func_name, job.func_name)
            if nombre not in TAREAS_PERIODICAS or job.origin != self.queue_name:
                continue
            frecuencia = TAREAS_PERIODICAS[nombre]
            campo = "interval" if isinstance(frecuencia, int) else "cron_string"
            if (
                nombre not in conservadas and job.meta.get(campo) == frecuencia
                and job.meta.get("repeat") is None and not job.meta.get("use_local_timezone")
            ):
                conservadas.add(nombre)
            else:
                self.cancel(job)

        ahora = datetime.now(timezone.utc)
        for nombre, frecuencia in TAREAS_PERIODICAS.items():
            if nombre in conservadas:
                continue
            job_id = f"raiz-andina-periodico-{nombre.rsplit('.', 1)[1]}"
            if isinstance(frecuencia, int):
                self.schedule(ahora, nombre, interval=frecuencia, id=job_id)
            else:
                self.schedule(
                    proximo_cron(frecuencia, ahora), nombre, id=job_id,
                    meta={"cron_string": frecuencia, "use_local_timezone": False}, result_ttl=-1,
                )
        logger.info("Tareas periódicas registradas: %d", len(TAREAS_PERIODICAS))

    def enqueue_jobs(self):
        # Scheduler.run llama a este método bajo su bloqueo Redis.
        if not self.periodicos_registrados:
            self.registrar_tareas()
            self.periodicos_registrados = True
        return super().enqueue_jobs()

    def enqueue_job(self, job):
        nombre = _ALIAS_HISTORICOS.get(job.func_name, job.func_name)
        frecuencia = TAREAS_PERIODICAS.get(nombre)
        if frecuencia is None or job.origin != self.queue_name:
            return super().enqueue_job(job)

        ahora = datetime.now(timezone.utc)
        proxima = (
            ahora.timestamp() + frecuencia
            if isinstance(frecuencia, int)
            else proximo_cron(frecuencia, ahora).timestamp()
        )
        # WATCH impide un segundo encolamiento si otra instancia adelantó la
        # misma ocurrencia. MULTI también protege un reinicio tras el encolado.
        try:
            with self.connection.pipeline() as transaccion:
                transaccion.watch(self.scheduled_jobs_key)
                vencimiento = transaccion.zscore(self.scheduled_jobs_key, job.id)
                if vencimiento is None or vencimiento > ahora.timestamp():
                    return
                # RQ 2.1 llama a MULTI al preparar este job en el pipeline.
                self.get_queue_for_job(job).enqueue_call(
                    nombre, args=job.args, kwargs=job.kwargs, timeout=job.timeout,
                    pipeline=transaccion,
                )
                transaccion.zadd(self.scheduled_jobs_key, {job.id: proxima})
                transaccion.execute()
        except WatchError:
            # El siguiente ciclo vuelve a evaluar los vencimientos en Redis.
            return


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    conexion = conexion_redis_rq(
        socket_connect_timeout=2, socket_timeout=2, retry=Retry(NoBackoff(), 0),
    )
    try:
        SchedulerPeriodico(COLAS[0], connection=conexion, interval=10).run()
    except RedisError as error:
        logger.error("Scheduler interrumpido (%s)", type(error).__name__)
        return 1
    finally:
        conexion.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
