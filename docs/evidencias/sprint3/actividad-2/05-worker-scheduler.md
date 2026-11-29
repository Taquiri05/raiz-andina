# Sprint 3 · Actividad 2.5 · Worker y scheduler

**29 de noviembre de 2026 · Lima**

`python scheduler.py` conserva un proceso de RQ Scheduler 0.14.0. Registra tareas bajo el bloqueo de rq-scheduler, adopta registros válidos de ejecuciones anteriores, conserva su fecha y retira duplicados históricos, incluidas las rutas antiguas de Pedidos y Pagos. Cada ocurrencia usa un ID de trabajo nuevo en `default`. La escritura de la cola y el próximo vencimiento se confirman en la misma transacción Redis. El proceso sondea cada 10 s y responde a SIGTERM/SIGINT mediante el ciclo de rq-scheduler. La configuración inicial de Azure fija una réplica y una revisión activa.

`python worker.py` consume `default` y habilita el scheduler interno de RQ 2.1.0 para sus reintentos diferidos. Las tareas periódicas quedan en el proceso independiente. Compose arranca worker y scheduler después de la migración exitosa y del Redis sano, sin puertos externos para esos procesos. El cliente binario comparte la política TLS de 2.3. [Documentación de RQ Scheduler](https://github.com/rq/rq-scheduler) · [Worker de RQ](https://python-rq.org/docs/workers/)

| Tarea | Intervalo original conservado |
| --- | --- |
| Cancelación de pagos pendientes vencidos | 60 s |
| Conciliación de pagos | 120 s |
| Pedidos demorados | 60 s |
| Reservas no atendidas | 60 s |
| Conciliación de mesas | 60 s |
| Lista de espera | 60 s |
| Reembolsos pendientes | 120 s |
| Fidelización | 03:00 Lima, `0 8 * * *` UTC |

### Verificación local

Las regresiones usan Fakeredis y dos trabajos de prueba sin efectos externos. Cubren registro de las ocho tareas, cron UTC, adopción de tareas antiguas, reinicio, consumo y conservación del vencimiento si falla la transacción antes de confirmarse.

La comprobación separada usó un contenedor Redis 7 efímero sin persistencia y con puerto asignado en el loopback. El ciclo de RQ Scheduler encoló una sola ocurrencia por función al repetirse. SimpleWorker ejecutó una suma y registró el fallo controlado de una división. Los registros quedaron con un job terminado y uno fallido. El contenedor de prueba se retiró. No se ejecutaron tareas de negocio, pagos, reembolsos ni correos.

Una segunda comprobación ejecutó `python worker.py` y el scheduler persistente en Linux sobre una imagen local existente con los módulos actuales montados en solo lectura. Verificó el proceso hijo del worker, heartbeat, reinicio sin duplicados, diagnóstico privado de RQ y cierre con SIGTERM. Se repitió el ensayo del worker con un reintento diferido. Los logs omitieron los argumentos tanto en el éxito como en los dos intentos fallidos. Las versiones observadas fueron RQ 2.1.0, rq-scheduler 0.14.0 y redis-py 8.1.0. En el cierre se repitió la ejecución con la imagen de producción recién construida. El scheduler transfirió un trabajo inocuo a `default`, el worker registró su resultado y ambos procesos cerraron de forma ordenada. Redis 7 solo aceptó TLS con una CA temporal verificada. Quedan pendientes las señales y las transacciones en Azure y Upstash. [Comandos y variables de despliegue](../../../despliegue.md)

Archivos de este paso: `backend/scheduler.py`, `backend/worker.py`, `docker-compose.yml`, `backend/tests/unit/test_scheduler_periodico.py` y las notas SDD.
