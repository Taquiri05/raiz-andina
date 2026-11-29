# Sprint 3 · Actividad 2.7 · Salud y monitoreo

**29 de noviembre de 2026 · Lima**

| Ruta | Resultado |
| --- | --- |
| `GET /api/health` | Contrato heredado de disponibilidad del proceso. Exposición de la base alterna solo en desarrollo, utilizada por Playwright. |
| `GET /api/health/live` | HTTP 200 sin consultar MySQL ni Redis. |
| `GET /api/health/ready` | HTTP 200 con ambos servicios disponibles. HTTP 503 y un código estable si falla cualquiera. La respuesta evita datos de conexión y excepciones. |

Readiness usa `SELECT 1` en una conexión separada para MySQL, con el mismo TLS verificado y 1 s por fase de conexión, lectura y escritura del driver. Redis usa `PING` con 0,5 s de conexión/lectura y sin reintentos. El timeout de la sonda del orquestador cubre esperas externas al socket. La caída de Redis aparta la réplica de readiness. Las rutas conservan su degradación cuando reciben solicitudes durante el incidente. El refresh falla cerrado con 503. Los access tokens vigentes conservan el comportamiento previo.

El ID de correlación se genera en el servidor y se devuelve en `X-Request-ID`. La telemetría HTTP de producción registra plantilla de ruta, método, estado, duración e ID. Las sondas registran tipos de fallo sin información sensible. Sentry filtra mensajes libres, cabeceras, payloads, valores de excepción y datos de usuarios. Los logs de pagos y RQ refuerzan la redacción. El registro fallido de RQ sigue siendo un recurso privado. `python scripts/monitorear_rq.py` devuelve conteos de cola, reintentos, trabajos fallidos/programados, workers y schedulers con heartbeat. El worker y scheduler funcionan sin entrada pública de monitoreo.

La regresión dirigida final aprobó 501 pruebas, incluidas arquitectura, scheduler, aislamiento E2E, TLS, salud y OpenAPI. Las pruebas de salud verifican los estados 200 y 503, fallos individuales y combinados, tiempos configurados, redacción y vigencia del contrato E2E. OpenAPI tiene 146 operaciones en 126 rutas, con ejemplos para liveness y readiness. La imagen construida en el cierre respondió HTTP 200 en las sondas de producción contra MySQL y Redis con TLS. También se verificaron CORS, `X-Request-ID`, la ausencia del nombre de la base en `/api/health` y el handshake de transporte Socket.IO. La regresión histórica con Flask 3.1.3 y Flask-SocketIO 5.4.1 detectó un fallo de sesión de eventos. Tras instalar Flask-SocketIO 5.6.1, aprobaron los 39 casos pytest y 12 escenarios de navegador afectados. Playwright completo dejó de registrar el error de asignación de sesión. La revisión del proxy y Sentry en nube continúa pendiente. [OpenAPI exportado](../../../openapi/openapi.json) · [Sondas de Azure](https://learn.microsoft.com/en-us/azure/container-apps/health-probes) · [Logs en Azure](https://learn.microsoft.com/en-us/azure/container-apps/log-monitoring)

Archivos de este paso: `backend/app/__init__.py`, `backend/app/core/infrastructure/observabilidad.py`, `backend/app/core/infrastructure/sondas_salud.py`, `backend/app/core/presentation/salud.py`, `backend/scripts/monitorear_rq.py`, OpenAPI, `docker-compose.yml`, adaptadores y suscriptores de pagos, y pruebas de salud y Swagger.
