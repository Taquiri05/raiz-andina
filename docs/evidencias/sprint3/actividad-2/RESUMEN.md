# Sprint 3 · Actividad 2 · Resumen consolidado

**29 de noviembre de 2026 · Lima**

El objetivo es preparar el monolito modular de Raíz Andina para su despliegue con Cloudflare Pages, GHCR, Azure Container Apps, Azure MySQL Flexible Server y Upstash. Los procesos de web, worker, scheduler y migraciones se despliegan por separado desde el mismo runtime backend.

**Actividad 2 cerrada en alcance técnico local.** Flask-SocketIO 5.6.1 quedó instalado y fijado en el manifiesto. Los 39 casos pytest y los 12 escenarios Playwright antes fallidos aprobaron. La única regresión final aprobó 2412 casos pytest y 171 Playwright, con una omisión de Cloudinary. Se comprobó el aislamiento E2E, se reconstruyó la imagen backend y se escaneó la imagen actualizada. Antes de producción quedan la revisión de hallazgos del sistema base y las verificaciones en nube.

## Estado de los pasos

| Paso | Estado | Implementación y evidencia | Pruebas y pendientes |
| --- | --- | --- | --- |
| 2.1 Configuración productiva | Preservado | Variables obligatorias, HTTPS, Debug y Swagger deshabilitados por defecto. [Evidencia](01-configuracion-produccion.md) | 560 aprobadas y 0 fallidas en la corrida histórica. |
| 2.2 Seguridad de la aplicación | Preservado | JWT, CORS, límites y manejo seguro de errores. [Evidencia](02-seguridad-aplicacion.md) | 766 aprobadas y 0 fallidas en la corrida histórica. |
| 2.3 Transporte TLS | Preservado | TLS y validación de identidad en MySQL, Redis, Alembic y conexión SMTP. [Evidencia](03-conexiones-tls.md) | 715 aprobadas y 0 fallidas en la corrida histórica. Pendiente nube. |
| 2.4 Dependencias y vulnerabilidades | Auditado y validado en local | Manifiestos separados, restricciones transitivas, lockfile corregido y control CI. [Evidencia](04-dependencias-vulnerabilidades.md) | Las auditorías previas registraron cero avisos en pip-audit y cero en npm de producción. Flask-SocketIO 5.6.1 verificado con pip check y Trivy en la imagen actualizada, sin hallazgos Python. |
| 2.5 Worker y scheduler | Verificado en Redis aislado | Diez segundos de sondeo, ocho tareas, registro idempotente y encolado transaccional. [Evidencia](05-worker-scheduler.md) | Worker Linux y scheduler persistente, reinicio, reintento, fallo controlado, métricas y SIGTERM verificados. Se repitió en la imagen ajustada con Redis TLS real aislado. Pendiente Upstash. |
| 2.6 Docker y Pages | Construido y escaneado | Dockerfile no privilegiado, target de Compose, migración independiente, build público y cabeceras. [Evidencia](06-preparacion-docker.md) | Ambas imágenes ajustadas arrancaron. Trivy registró 0 críticos, 54 altos en Debian y 1 medio en frontend. Pendiente Pages real. |
| 2.7 Salud y monitorización | Verificado en local | Liveness y readiness, correlación HTTP, redacción y métricas RQ. Se conserva el contrato E2E. [Evidencia](07-salud-monitoreo.md) | Ambas sondas pasaron con MySQL y Redis TLS. Al detener Redis, liveness 200 y readiness 503. OpenAPI actualizado. Pendiente Azure. |
| 2.8 Validación final | Aprobada en local | Regresiones y cobertura local, guardas E2E, controles de auditoría y riesgos. [Evidencia](08-validacion-final.md) | Pytest 2412 aprobadas sin fallos. Playwright sin `@mp` 171 aprobadas, cero fallidas y una omitida. Se conserva la evidencia Jest de 190 aprobadas para el frontend sin cambios. |

## Decisiones y resultados

- Se conserva `/api/health` para E2E y se agregaron sondas independientes. Readiness falla durante caídas de MySQL o Redis. Liveness se mantiene disponible. Los contratos nuevos se exportaron en 146 operaciones y 126 rutas. [OpenAPI](../../../openapi/openapi.json)
- El scheduler conserva los intervalos y adquiere el bloqueo de RQ Scheduler. La transacción Redis guarda la ocurrencia en `default` y su siguiente vencimiento. El worker procesa trabajos y reintentos.
- El frontend usa Node 24.11.1 y un build público separado con API HTTPS, WSS y CSP en modo de reporte. La SPA conserva Nginx para desarrollo.
- npm confirmó 0 avisos productivos y redujo 17 alertas de desarrollo a 10 entradas moderadas alrededor de dos avisos de Jest. El árbol Python anterior registró nueve avisos productivos y uno de prueba. Los seis pines nuevos no devolvieron avisos activos en PyPI.
- Pytest final aprobó 2412 casos en 567,71 s. La cobertura se conserva como medición histórica. La evidencia previa de Jest registró 190 aprobadas y 24 % de cobertura de líneas. [Informe JUnit](../../../../backend/venv/sprint3-cierre-20261129/socketio561-final-20261129T184053.xml) · [Validación final](08-validacion-final.md)
- El preflight confirmó HTTP 200, `raiz_andina_e2e` y permisos exclusivos. La regresión Playwright final terminó en 383,75 s con 171 aprobadas, cero fallos y una omitida de Cloudinary. Se excluyeron los tres casos `@mp`. [Reporte HTML](../../../../frontend/playwright-report/sprint3-socketio561-final-20261129T184058/index.html)
- La imagen `raiz-andina-backend:actividad2-socketio561` contiene Flask-SocketIO 5.6.1 y ejecuta como usuario `app`. Trivy registró cero críticos y cero hallazgos Python. Se conservan 54 hallazgos altos de Debian para revisión previa a producción. [Evidencia Docker](06-preparacion-docker.md)

## Requisitos pendientes para Azure

1. Revisar los hallazgos restantes de Debian antes de publicar.
2. Validar MySQL TLS y Upstash TCP en infraestructura de prueba. Preparar el ingreso web, el acceso interno de worker/scheduler, GHCR, las sondas, el proxy y la redacción de telemetría.
3. Preparar un job de migración independiente. El futuro CD debe esperar el estado `Succeeded` de su ejecución exacta antes de actualizar servicios.
4. Rotar la contraseña E2E expuesta. Validar Pages, Mercado Pago TEST, Cloudinary y SMTP en entornos autorizados.

La [guía operativa](../../../despliegue.md) documenta los comandos por proceso y la [validación final](08-validacion-final.md) clasifica los riesgos. La Actividad 3 queda sin iniciar.

## Estado Git

Rama `sprint3/despliegue`. HEAD `b2ae0264295a6461a1fb9eccbc70a62c5f730839`. Se conservaron los cambios locales de 2.1 a 2.3. Sin commits nuevos, push o cambios en etiquetas.

### Inventario final de archivos

Estado abreviado con archivos nuevos expandidos, incluidos los cambios previos conservados.

```text
 M .github/workflows/ci.yml
 M .kiro/specs/architecture.md
 M .kiro/specs/quality-scenarios.md
 M README.md
 M backend/.dockerignore
 M backend/.env.example
 M backend/Dockerfile
 M backend/Procfile
 M backend/app/__init__.py
 M backend/app/core/infrastructure/config_obligatoria.py
 M backend/app/core/infrastructure/observabilidad.py
 M backend/app/extensions.py
 M backend/app/modules/autenticacion/infrastructure/mailer.py
 M backend/app/modules/autenticacion/presentation/routes.py
 M backend/app/modules/lista_espera/bootstrap.py
 M backend/app/modules/pagos/application/anulacion.py
 M backend/app/modules/pagos/comprobante_bootstrap.py
 M backend/app/modules/pagos/infrastructure/cola.py
 M backend/app/modules/pagos/infrastructure/correo.py
 M backend/app/modules/pagos/reembolso_bootstrap.py
 M backend/app/modules/pedidos/presentation/routes.py
 M backend/config.py
 M backend/docs/openapi/auth/refresh.yml
 M backend/migrations/env.py
 M backend/requirements-dev.txt
 M backend/requirements.txt
 M backend/run.py
 M backend/scheduler.py
 M backend/scripts/README.md
 M backend/scripts/reiniciar_base_e2e.py
 M backend/tests/config_produccion.py
 M backend/tests/integration/test_auth_routes.py
 M backend/tests/integration/test_comprobante.py
 M backend/tests/integration/test_rate_limiting.py
 M backend/tests/integration/test_redis_degradado.py
 M backend/tests/integration/test_swagger.py
 M backend/tests/unit/test_config_obligatoria.py
 M backend/tests/unit/test_preparacion_produccion.py
 M backend/tests/unit/test_reiniciar_base_e2e.py
 M backend/worker.py
 M docker-compose.yml
 M docs/despliegue.md
 M docs/openapi/PROGRESO.md
 M docs/openapi/openapi.json
 M docs/seguridad-resultados.md
 M frontend/.env.example
 M frontend/Dockerfile
 M frontend/e2e/global-setup.js
 M frontend/package-lock.json
 M frontend/package.json
 M frontend/playwright.config.js
 M frontend/vite.config.js
?? backend/app/core/infrastructure/sondas_salud.py
?? backend/app/core/infrastructure/transporte_tls.py
?? backend/app/core/presentation/salud.py
?? backend/constraints.txt
?? backend/docs/openapi/sistema/liveness.yml
?? backend/docs/openapi/sistema/readiness.yml
?? backend/scripts/monitorear_rq.py
?? backend/tests/integration/test_seguridad_produccion.py
?? backend/tests/integration/test_sondas_salud.py
?? backend/tests/unit/test_scheduler_periodico.py
?? backend/tests/unit/test_transporte_tls.py
?? docs/evidencias/sprint3/actividad-2/01-configuracion-produccion.md
?? docs/evidencias/sprint3/actividad-2/02-seguridad-aplicacion.md
?? docs/evidencias/sprint3/actividad-2/03-conexiones-tls.md
?? docs/evidencias/sprint3/actividad-2/04-dependencias-vulnerabilidades.md
?? docs/evidencias/sprint3/actividad-2/05-worker-scheduler.md
?? docs/evidencias/sprint3/actividad-2/06-preparacion-docker.md
?? docs/evidencias/sprint3/actividad-2/07-salud-monitoreo.md
?? docs/evidencias/sprint3/actividad-2/08-validacion-final.md
?? docs/evidencias/sprint3/actividad-2/RESUMEN.md
?? frontend/.node-version
?? frontend/scripts/auditar-dependencias.mjs
```

Estadística de los archivos versionados.

```text
 .github/workflows/ci.yml                           |  96 +++++----
 .kiro/specs/architecture.md                        |   6 +-
 .kiro/specs/quality-scenarios.md                   |   6 +-
 README.md                                          |  35 ++--
 backend/.dockerignore                              |  54 ++++--
 backend/.env.example                               |  30 ++-
 backend/Dockerfile                                 |  28 ++-
 backend/Procfile                                   |   2 +-
 backend/app/__init__.py                            |  80 +++++---
 .../app/core/infrastructure/config_obligatoria.py  | 153 ++++++++++++++-
 backend/app/core/infrastructure/observabilidad.py  |  77 +++++++-
 backend/app/extensions.py                          |  31 ++-
 .../modules/autenticacion/infrastructure/mailer.py |   3 +-
 .../modules/autenticacion/presentation/routes.py   |   9 +-
 backend/app/modules/lista_espera/bootstrap.py      |   4 +-
 backend/app/modules/pagos/application/anulacion.py |   2 +-
 backend/app/modules/pagos/comprobante_bootstrap.py |   8 +-
 backend/app/modules/pagos/infrastructure/cola.py   |   4 +-
 backend/app/modules/pagos/infrastructure/correo.py |   5 +-
 backend/app/modules/pagos/reembolso_bootstrap.py   |   4 +-
 backend/app/modules/pedidos/presentation/routes.py |   4 +-
 backend/config.py                                  |  13 +-
 backend/docs/openapi/auth/refresh.yml              |   6 +
 backend/migrations/env.py                          |   8 +-
 backend/requirements-dev.txt                       |   4 +
 backend/requirements.txt                           |  18 +-
 backend/run.py                                     |  10 +-
 backend/scheduler.py                               | 213 +++++++++++---------
 backend/scripts/README.md                          |   5 +-
 backend/scripts/reiniciar_base_e2e.py              |  80 +++++++-
 backend/tests/config_produccion.py                 |  32 ++-
 backend/tests/integration/test_auth_routes.py      |  25 +++
 backend/tests/integration/test_comprobante.py      |   6 +-
 backend/tests/integration/test_rate_limiting.py    |  10 +
 backend/tests/integration/test_redis_degradado.py  |  39 ++++
 backend/tests/integration/test_swagger.py          |   2 +
 backend/tests/unit/test_config_obligatoria.py      | 160 +++++++++++++--
 backend/tests/unit/test_preparacion_produccion.py  |  13 +-
 backend/tests/unit/test_reiniciar_base_e2e.py      |  27 +++
 backend/worker.py                                  |  47 ++++-
 docker-compose.yml                                 |  20 +-
 docs/despliegue.md                                 | 214 +++++++--------------
 docs/openapi/PROGRESO.md                           |   5 +-
 docs/openapi/openapi.json                          | 174 +++++++++++++++++
 docs/seguridad-resultados.md                       |   6 +-
 frontend/.env.example                              |   7 +-
 frontend/Dockerfile                                |   2 +-
 frontend/e2e/global-setup.js                       |  16 +-
 frontend/package-lock.json                         | 213 ++++----------------
 frontend/package.json                              |   2 +
 frontend/playwright.config.js                      |  21 +-
 frontend/vite.config.js                            | 103 ++++++++--
 52 files changed, 1473 insertions(+), 669 deletions(-)
```
