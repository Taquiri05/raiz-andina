# Sprint 3 · Actividad 2.1 · Configuración de producción

**29 de noviembre de 2026 · Lima**

Repositorio `raiz-andina-ordenado` · rama `sprint3/despliegue`

## Cambios

- `backend/config.py` y `backend/app/core/infrastructure/config_obligatoria.py` exigen `DATABASE_URL`, `REDIS_URL`, `SECRET_KEY`, `JWT_SECRET_KEY`, `CORS_ORIGINS` y `FRONTEND_URL` en producción. MySQL y Redis requieren destinos explícitos y distintos de localhost o loopback. Los orígenes CORS y la URL pública admiten HTTPS con host no local. El validador rechaza comodines CORS, rutas en los orígenes y `USE_FAKE_REDIS`. Los mensajes identifican variables sin mostrar sus valores.
- `backend/Dockerfile` y `backend/Procfile` fijan `FLASK_ENV=production` para los puntos de entrada de despliegue. `backend/run.py` conserva el arranque local en desarrollo, rechaza nombres de entorno inválidos e impide iniciar el servidor de desarrollo directamente bajo producción. Producción conserva `DEBUG=False` y Swagger deshabilitado por defecto.
- `backend/.env.example` documenta ejemplos locales y productivos con marcadores. `.github/workflows/ci.yml` usa desarrollo en el job de Mercado Pago sandbox para mantener sus servicios locales y su frontend HTTP. Las pruebas pytest verifican el perfil productivo con valores ficticios. El workflow de CD queda fuera de este cambio.
- `backend/tests/config_produccion.py`, `backend/tests/unit/test_config_obligatoria.py` y `backend/tests/unit/test_preparacion_produccion.py` cubren configuración ausente, destinos inválidos, protección de credenciales en errores y arranque por entorno.

## Verificaciones

| Verificación | Resultado |
| --- | --- |
| Pytest dirigido | 560 aprobadas, 0 fallidas y 0 omitidas en 38,15 s |
| `pip check` | Sin dependencias incompatibles |
| `git diff --check` | Sin errores |

El lote de pytest cubrió la configuración obligatoria y productiva, la base alterna, Socket.IO, las rutas de desarrollo, Swagger, comprobantes y las reglas de arquitectura. Se usaron valores ficticios y SQLite en memoria cuando correspondía. Se deshabilitó en el proceso de pytest la carga de la configuración local. El caso de carga de dotenv usó un archivo temporal de prueba. El virtualenv recibió las dependencias de desarrollo ya declaradas para ejecutar las pruebas OpenAPI.

Se registraron 262 advertencias de PyJWT por la longitud de la clave ficticia heredada del perfil de pruebas. Las comprobaciones se completaron sin conectarse a bases de datos existentes.

## Pendientes

- Confirmar las variables explícitas en Azure para web, worker, scheduler y migraciones cuando se prepare el despliegue.
- Exigir TLS con validación de certificado y hostname en MySQL y Redis. Este paso valida destino y configuración de arranque.
- Revisar la política de longitud y rotación de claves JWT. El flujo de autenticación queda fuera de este paso.
- Ejecutar el job externo de Mercado Pago sandbox en CI con sus credenciales de prueba. En esta actividad se revisó su configuración sin ejecutar el sandbox.
