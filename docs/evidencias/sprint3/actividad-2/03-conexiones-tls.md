# Sprint 3 · Actividad 2.3 · Conexiones TLS

**29 de noviembre de 2026 · Lima**

Repositorio `raiz-andina-ordenado` · rama `sprint3/despliegue`

## Configuración implementada

| Servicio | Producción | Desarrollo y testing |
| --- | --- | --- |
| MySQL | SQLAlchemy usa un contexto verificado con TLS 1.2 como mínimo. `MYSQL_SSL_CA` permite indicar un PEM de raíces; si se omite, se usa el almacén del sistema. PyMySQL comprueba que el servidor anuncie TLS antes de autenticarse y verifica el hostname de `DATABASE_URL`. Se rechazan opciones TLS en la URL. Alembic reutiliza el motor Flask con la misma política. | La política se aplica únicamente al perfil de producción. Desarrollo conserva MySQL local y testing usa SQLite en memoria. |
| Redis | `REDIS_URL` y, si se configura, `SOCKETIO_MESSAGE_QUEUE` requieren `rediss://`. La normalización exige certificado válido y hostname coincidente y rechaza parámetros inseguros o no autorizados. Redis compartido para caché y revocación, Flask-Limiter, Socket.IO y los encoladores de pagos y reportes reciben la URL verificada. Worker y scheduler usan la misma política en su cliente RQ de datos binarios. | Se conserva el soporte de `redis://` local y fakeredis. |
| SMTP | Con `MAIL_BACKEND=smtp`, producción exige `MAIL_SMTP_TLS=1`. Los adaptadores de recuperación y comprobantes ejecutan STARTTLS con validación de CA y hostname antes del login o del envío. Un fallo de STARTTLS o de certificado detiene el envío. | Mailpit puede usar `MAIL_SMTP_TLS=0` en desarrollo. Los adaptadores de archivo y memoria conservan su comportamiento. |

## Resultados locales

| Verificación | Resultado |
| --- | --- |
| Casos específicos de transporte TLS | 33 aprobados en la corrida específica |
| Regresión final del backend | 715 aprobadas, 0 fallidas y 0 omitidas en 79,63 s |
| `pip check` | Sin dependencias incompatibles |
| `git diff --check` | Sin errores |

La regresión abarcó TLS, configuración, autenticación, revocación, Redis degradado, Flask-Limiter, Socket.IO, exportaciones, comprobantes, migraciones y arquitectura. Se registraron seis advertencias preexistentes por `Query.get()` en pruebas de SQLAlchemy. El handshake TLS local usó certificados temporales y aceptó CA y hostname correctos. Rechazó hostname distinto y CA no confiable. Los dobles SMTP confirmaron que el servidor no recibe credenciales ni mensajes tras un fallo. Se inspeccionó la configuración de los pools Redis y se comprobó que Flask y Alembic usan el mismo motor con un conector simulado.

Las pruebas usaron SQLite en memoria, Redis simulado o clientes sin conexiones de red, y un par de sockets local para TLS. Se bloqueó la carga de dotenv del proyecto en pytest. No se ejecutaron migraciones ni se establecieron conexiones con servicios de nube o bases existentes.

## Validación pendiente en nube

- **Azure MySQL Flexible Server.** Probar desde Azure con el FQDN real, el almacén de confianza aprobado y `require_secure_transport=ON`. Confirmar la sesión cifrada y verificar el arranque y el job de migración en preproducción. La barrera de PyMySQL usa su punto de autenticación interno y debe comprobarse al actualizar el driver. [TLS en Azure MySQL Flexible Server](https://learn.microsoft.com/en-us/azure/mysql/flexible-server/security-tls)
- **Upstash Redis.** Probar la conexión TCP de extremo a extremo, las operaciones de caché y revocación, el limitador, Pub/Sub de Socket.IO, RQ y la ejecución del scheduler con el plan elegido. [Conexión nativa a Upstash](https://upstash.com/docs/redis/howto/connect-client)
- **SMTP.** Probar negociación STARTTLS, entrega real de recuperación y comprobante, y fallo seguro ante una CA o identidad incorrecta con el proveedor autorizado.

## Archivos del paso

- Configuración y MySQL · `backend/config.py`, `backend/.env.example`, `backend/app/__init__.py`, `backend/app/core/infrastructure/config_obligatoria.py`, `backend/app/core/infrastructure/transporte_tls.py` y `backend/migrations/env.py`.
- Procesos y correo · `backend/worker.py`, `backend/scheduler.py`, `backend/app/modules/autenticacion/infrastructure/mailer.py` y `backend/app/modules/pagos/infrastructure/correo.py`.
- Pruebas y guías · `backend/tests/config_produccion.py`, `backend/tests/unit/test_transporte_tls.py`, `backend/tests/unit/test_preparacion_produccion.py`, `backend/tests/integration/test_comprobante.py`, `docs/despliegue.md` y esta evidencia.
