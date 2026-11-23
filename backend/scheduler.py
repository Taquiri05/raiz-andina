"""Programa jobs periódicos de pagos y pedidos
(RN-03, HU-19 CA4) en RQ Scheduler.

Uso: python scheduler.py (déjalo corriendo junto a `worker.py`; el propio
scheduler solo encola el job, `worker.py` lo ejecuta).
"""
import os
from datetime import datetime, timezone

import redis
from rq_scheduler import Scheduler

from app.jobs.pago_jobs import ejecutar_conciliacion_pagos
from app.modules.pagos.presentation.jobs import ejecutar_reintento_reembolsos_tardios
from app.modules.atencion_mesa.presentation.jobs import ejecutar_reconciliacion_mesas
from app.modules.fidelizacion.presentation.jobs import ejecutar_recalculo_niveles
from app.modules.reservas.presentation.jobs import ejecutar_cancelacion_no_show
from app.modules.lista_espera.presentation.jobs import ejecutar_ciclo_lista_espera
from app.jobs.pedido_jobs import (
    ejecutar_alerta_pedidos_demorados,
    ejecutar_cancelacion_automatica,
)
from config import config

# Cada cuántos segundos se revisa qué pedidos vencieron. La ventana real de
# cancelación la da el Parametro `pedido_pago_expira_min` (no este valor).
INTERVALO_SEGUNDOS = 60
NOMBRE_JOB = "app.jobs.pedido_jobs.ejecutar_cancelacion_automatica"
INTERVALO_CONCILIACION_SEGUNDOS = 120
NOMBRE_JOB_CONCILIACION = "app.jobs.pago_jobs.ejecutar_conciliacion_pagos"
# El umbral real lo da el Parametro `pedido_alerta_min` (15 por defecto).
INTERVALO_ALERTA_DEMORA_SEGUNDOS = 60
INTERVALO_NO_SHOW_SEGUNDOS = 60
NOMBRE_JOB_NO_SHOW = "app.modules.reservas.presentation.jobs.ejecutar_cancelacion_no_show"
INTERVALO_LISTA_ESPERA_SEGUNDOS = 60
NOMBRE_JOB_LISTA_ESPERA = "app.modules.lista_espera.presentation.jobs.ejecutar_ciclo_lista_espera"
INTERVALO_MESAS_SEGUNDOS = 60
INTERVALO_REEMBOLSO_TARDIO_SEGUNDOS = 120
NOMBRE_JOB_MESAS = "app.modules.atencion_mesa.presentation.jobs.ejecutar_reconciliacion_mesas"
NOMBRE_JOB_REEMBOLSO_TARDIO = "app.modules.pagos.presentation.jobs.ejecutar_reintento_reembolsos_tardios"
# RN-09: 03:00 hora de Lima = 08:00 UTC (Lima no tiene horario de verano); rq-scheduler cron va en UTC.
CRON_NIVELES_UTC = "0 8 * * *"
NOMBRE_JOB_NIVELES = "app.modules.fidelizacion.presentation.jobs.ejecutar_recalculo_niveles"
NOMBRE_JOB_ALERTA_DEMORA = (
    "app.modules.pedidos.presentation.jobs.ejecutar_alerta_pedidos_demorados"
)


if __name__ == "__main__":
    redis_url = config[os.getenv("FLASK_ENV", "development")].REDIS_URL
    conexion = redis.from_url(redis_url)
    scheduler = Scheduler(connection=conexion)

    jobs = (
        (NOMBRE_JOB, ejecutar_cancelacion_automatica, INTERVALO_SEGUNDOS),
        (
            NOMBRE_JOB_CONCILIACION,
            ejecutar_conciliacion_pagos,
            INTERVALO_CONCILIACION_SEGUNDOS,
        ),
        (
            NOMBRE_JOB_ALERTA_DEMORA,
            ejecutar_alerta_pedidos_demorados,
            INTERVALO_ALERTA_DEMORA_SEGUNDOS,
        ),
        (NOMBRE_JOB_NO_SHOW, ejecutar_cancelacion_no_show, INTERVALO_NO_SHOW_SEGUNDOS),
        (NOMBRE_JOB_MESAS, ejecutar_reconciliacion_mesas, INTERVALO_MESAS_SEGUNDOS),
        (NOMBRE_JOB_LISTA_ESPERA, ejecutar_ciclo_lista_espera, INTERVALO_LISTA_ESPERA_SEGUNDOS),
        (
            NOMBRE_JOB_REEMBOLSO_TARDIO,
            ejecutar_reintento_reembolsos_tardios,
            INTERVALO_REEMBOLSO_TARDIO_SEGUNDOS,
        ),
    )
    for nombre, funcion, intervalo in jobs:
        # Evita duplicar el job si el script se reinicia.
        for job in scheduler.get_jobs():
            if job.func_name == nombre:
                scheduler.cancel(job)
        scheduler.schedule(
            scheduled_time=datetime.now(timezone.utc),
            func=funcion,
            interval=intervalo,
            repeat=None,
        )
    for job in scheduler.get_jobs():
        if job.func_name == NOMBRE_JOB_NIVELES:
            scheduler.cancel(job)
    scheduler.cron(CRON_NIVELES_UTC, func=ejecutar_recalculo_niveles, repeat=None)
    print(
        f"Jobs programados: cancelación cada {INTERVALO_SEGUNDOS}s y "
        f"conciliación cada {INTERVALO_CONCILIACION_SEGUNDOS}s y "
        f"alerta de demora cada {INTERVALO_ALERTA_DEMORA_SEGUNDOS}s y "
        f"No-show cada {INTERVALO_NO_SHOW_SEGUNDOS}s y "
        f"mesas cada {INTERVALO_MESAS_SEGUNDOS}s y "
        f"lista de espera cada {INTERVALO_LISTA_ESPERA_SEGUNDOS}s y "
        "niveles de fidelización a diario (03:00 Lima)."
    )
