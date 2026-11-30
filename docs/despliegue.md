# Arquitectura de despliegue · Sprint 3

Cloudflare Pages sirve la SPA. Cloudflare gestiona DNS, HTTPS y el proxy de API. AWS aloja los procesos backend en ECS Fargate, la entrada en Application Load Balancer (ALB) y los datos persistentes en Amazon RDS MySQL 8.4 LTS, en `us-east-2`. Amazon ElastiCache Valkey 9.0 (`cache.t4g.small`) opera en subredes privadas. El [modelo C4](arquitectura/c4-despliegue.md) muestra los límites y flujos. La Actividad 2 acredita la preparación local. La Actividad 3 define el diseño pendiente de provisión y validación en AWS.

## 1. Procesos en ECS Fargate

| Proceso | Comando de la imagen | Configuración objetivo |
| --- | --- | --- |
| Web | `gunicorn --bind 0.0.0.0:5000 --worker-class gthread --workers 1 --threads 8 run:app` | Servicio con target group ALB tipo `ip` y red `awsvpc`. Un proceso Gunicorn por tarea. Los ocho hilos son la configuración actual que se medirá. |
| Worker | `python worker.py` | Servicio interno. Consume `default` y procesa reintentos diferidos. |
| Scheduler | `python scheduler.py` | Servicio interno con una tarea deseada y sin autoescalamiento. Relevo con parada de revisión anterior antes de iniciar la nueva (`minimumHealthyPercent=0`, `maximumPercent=100`). Medir la pausa y verificar un solo heartbeat activo. |
| Migración | `python -m scripts.migrar_aws` | Tarea puntual ECS `RunTask`, misma imagen por digest y usuario MySQL con permisos de migración. |

Para las cuatro definiciones de tarea ARM64, usar `runtimePlatform` con `operatingSystemFamily=LINUX` y `cpuArchitecture=ARM64` en las definiciones de tarea, y un digest que incluya `linux/arm64`. CodeBuild usa el objetivo `aws`, derivado de `produccion`, con el bundle de RDS validado y sin reutilizar la capa APT. ECR escanea el digest publicado. [Plataforma de ejecución de ECS](https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_RuntimePlatform.html)

## 2. Red, TLS y Socket.IO

> **Vigente desde el 29/11/2026:** la API entra por [CloudFront con origen VPC](despliegue-cloudfront.md) hacia el ALB interno. Reemplaza lo que esta sección indica sobre el proxy de Cloudflare ante la API, el ALB público y su listener HTTPS.

- **Navegador → Cloudflare → ALB.** Usar subdominios del mismo dominio registrable para Pages y API. En Cloudflare, proxy HTTPS/WSS y modo Full (strict). En el ALB público, listener HTTPS 443 con certificado regional ACM que cubra el host de API. Enrutar `/api/*` y `/socket.io/*` al mismo target group web. Excluir ambas rutas de caché y preservar cookies, upgrade y encabezados CORS. Permitir el webhook firmado de Mercado Pago TEST sin desafíos de navegador. Validar el bloqueo de acceso directo al origen con restricción de origen Cloudflare y regla de host. [Cloudflare Full (strict)](https://developers.cloudflare.com/ssl/origin-configuration/ssl-modes/full-strict/) · [ALB para ECS](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/alb.html)
- **ALB → web.** HTTP 5000 dentro de la VPC. El security group web admite ese puerto solo desde el security group del ALB. Usar `TRUSTED_PROXY_CIDRS` solo tras verificar el par inmediato y asegurar que Cloudflare establece `CF-Connecting-IP` y que el origen rechaza accesos que eludan el proxy. Mantenerlo vacío hasta esa validación. Worker, scheduler y migración carecen de ingreso público. El ALB usa dos zonas y las tareas se sitúan en subredes privadas.
- **Web y worker → RDS, migración → RDS.** MySQL 3306 privado, permitido desde los security groups autorizados. Usar `utf8mb4`, `require_secure_transport=ON`, FQDN de RDS y verificación del nombre con el bundle CA de RDS. Separar credencial de aplicación y de migración. Probar rechazo de CA o nombre erróneos. [TLS obligatorio en RDS](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/mysql-ssl-connections.require-ssl.html) · [Verificación de identidad](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_ConnectToInstanceSSL.CLI.html)
- **Web, worker y scheduler → ElastiCache.** Usar Valkey 9.0 en `cache.t4g.small`, con transporte TLS (`rediss://`), puerto TCP 6379 y security group que solo admite los procesos autorizados. Para mantener el cliente actual, usar modo clúster deshabilitado y el endpoint de escritura correspondiente a la topología elegida. Mantener credenciales y canales aislados por entorno. Validar RQ, transacciones, Pub/Sub, revocación, límites, TLS y reconexión en preproducción. Definir réplicas de datos, failover y política de memoria antes de publicar. ECR, logs, secretos y las integraciones públicas conservan sus requisitos de salida. [Valkey y versiones](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/engine-versions.html) · [TLS en ElastiCache](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/in-transit-encryption.html) · [Tipos de nodo](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheNodes.SupportedTypes.html)
- **Afinidad.** Habilitar stickiness por duración del target group (`lb_cookie`) para mantener las solicitudes de long-polling y el upgrade de una sesión en la misma tarea. El WebSocket establecido queda asociado a ese target. Valkey distribuye notificaciones entre tareas vía `SOCKETIO_MESSAGE_QUEUE` y `SOCKETIO_REDIS_CHANNEL`. Verificar que polling conserva la cookie `AWSALB` o `AWSALBCORS` a través de Cloudflare y del navegador. La revisión del cliente encontró transportes WebSocket y polling, sin `withCredentials` explícito. Validar en dos réplicas reales y, si el navegador omite la cookie, adaptar el cliente y confirmar CORS con credenciales y origen explícito antes de habilitar el escalado web. Probar también WebSocket, reconexión a otra tarea, reingreso a salas y resincronización REST durante un despliegue. Ajustar idle timeout, heartbeat, duración de afinidad y drenaje según mediciones. [Afinidad y drenaje ALB](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/edit-target-group-attributes.html) · [Flask-SocketIO con varias réplicas](https://flask-socketio.readthedocs.io/en/stable/deployment.html)

## 3. Variables y secretos

Conservar las referencias a Parameter Store y los roles de ejecución de las definiciones existentes de PC3. Reservar el rol de tarea para llamadas AWS del proceso, si resultan necesarias. Usar `FLASK_ENV=production` y consultar los marcadores de `backend/.env.example` y `frontend/.env.example`. Separar entornos y renovar tareas tras rotar secretos inyectados como variables.

| Variables | Configuración |
| --- | --- |
| `DATABASE_URL`, `MYSQL_SSL_CA` | URL con cuenta específica del proceso y CA de RDS disponible como archivo de solo lectura o en la imagen. |
| `REDIS_URL`, `SOCKETIO_MESSAGE_QUEUE`, `SOCKETIO_REDIS_CHANNEL` | Endpoint privado de escritura de ElastiCache por TLS y canal común por entorno. La cola Socket.IO hereda `REDIS_URL` cuando se omite. |
| `SECRET_KEY`, `JWT_SECRET_KEY` | Valores distintos de al menos 32 bytes, consistentes entre réplicas del entorno. |
| `CORS_ORIGINS`, `FRONTEND_URL`, `TRUSTED_PROXY_CIDRS` | Orígenes HTTPS exactos y confianza de proxy verificada. |
| `MAIL_BACKEND`, `MAIL_SMTP_*`, `MAIL_FROM` | SMTP con STARTTLS, certificado verificado y dominio remitente autenticado. |
| `MP_PUBLIC_KEY`, `MP_ACCESS_TOKEN`, `MP_WEBHOOK_SECRET` | Configuración Mercado Pago TEST. Solo la llave pública va al frontend. |
| `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET` | Credenciales del entorno y recursos de prueba aislados. |
| `SENTRY_DSN`, `SENTRY_TRACES_SAMPLE_RATE`, `SENTRY_RELEASE` | Opcionales tras verificar redacción. |

Excluir de producción `DATABASE_URL_DEV`, `DB_NAME_OVERRIDE`, `USE_FAKE_REDIS` y `PERMITIR_SEED_DEMO`. La siembra y el administrador inicial se autorizan aparte.

La activación de Mercado Pago, Cloudinary y correo, la URL futura del webhook y la carga de secretos están en [integraciones externas](integraciones.md).

## 4. Frontend en Cloudflare Pages

El CD fija `FRONTEND_URL` a `https://raiz-andina.com` y `CORS_ORIGINS` a ese origen y, temporalmente, `https://raiz-andina-33q.pages.dev`, sin barra final. La entrada vigente de la API es [CloudFront con origen VPC](despliegue-cloudfront.md). Las revisiones nuevas reciben ambos valores cuando el CD las registra. En Pages, `VITE_API_URL` es `https://api.raiz-andina.com/api`. La entrada debe encaminar `/api/*` y `/socket.io/*`, conservar `Origin` y permitir el upgrade WSS.

La API usa JWT en la cabecera `Authorization` y Socket.IO recibe su autenticación en el handshake. El cliente actual no solicita cookies de API. Las cookies de Cloudflare Access o de afinidad del ALB dependen del dominio y de la configuración externa. Verificar su comportamiento desde el navegador cuando el túnel y el servicio web estén disponibles.

La prueba de humo HTTPS aislada de PC4 comprobó CORS para el origen Pages, preflight con `Authorization`, polling 200, upgrade WebSocket 101 y rechazo de un origen ajeno en Socket.IO. Las respuestas probadas no emitieron cookies de aplicación. En el recorrido público, Pages respondió 522. El Quick Tunnel redirigió health, polling y el intento de upgrade WebSocket a su inicio de sesión (302). La cookie observada era de estado de autenticación del túnel, con `Secure`, `HttpOnly`, `SameSite=None` y ruta de callback. El preflight con origen Pages y cabecera solicitada `Authorization` devolvió 401 sin `Access-Control-Allow-Origin`. El navegador envía ese preflight sin cookies. Aceptar el origen en Flask no resuelve la respuesta del túnel. El target group de PC4 no tenía destinos y las revisiones en AWS aún conservaban el origen anterior. [Preflight CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS#preflight_requests_and_credentials)

| Opción de Pages | Valor |
| --- | --- |
| Directorio raíz | `frontend` |
| Node.js | `24.11.1`, también declarado en `.node-version` |
| Instalación | `npm ci` con el lockfile versionado |
| Comando de compilación | `npm run build:public` |
| Salida | `dist` |

Si Pages gestiona la instalación, comprobar que usa el lockfile. Para forzar el comando en el propio build, fijar `SKIP_DEPENDENCY_INSTALL=1` en el panel y usar `npm ci && npm run build:public` en el campo de compilación. [Entorno de compilación de Pages](https://developers.cloudflare.com/pages/configuration/build-image/)

Definir `VITE_API_URL` con el origen HTTPS público de la API y la ruta exacta `/api`. El mismo origen genera el permiso WSS de Socket.IO. `VITE_MP_PUBLIC_KEY` recibe solo la llave pública de TEST. `VITE_MP_MODO_PRUEBA=true` habilita ayudas visuales y permite teléfonos de prueba de Yape. Seleccionar las credenciales TEST en la configuración del proveedor y del backend por separado.

Pages resuelve rutas profundas de SPA cuando `dist` no contiene `404.html` en la raíz. El build genera `_headers` con `nosniff`, protección de marcos, política de referer y CSP en modo de reporte. Revisar violaciones reales de Cloudinary, Socket.IO, Nominatim y Mercado Pago TEST antes de activar el bloqueo de CSP. [Rutas SPA en Pages](https://developers.cloudflare.com/pages/configuration/serving-pages/) · [Cabeceras de Pages](https://developers.cloudflare.com/pages/configuration/headers/)

`npm run build` y el Dockerfile de Nginx conservan el uso local. Cloudflare Pages activa la validación pública incluso si se selecciona el comando genérico.

## 5. Sondas, observabilidad y capacidad

| Señal | Uso |
| --- | --- |
| `GET /api/health/live` | Sonda del contenedor web, sin dependencias. |
| `GET /api/health/ready` | Sonda del target group en 5000. Exigir 200. Devuelve 503 si falla RDS o Valkey. Medir grace period y efecto de caída compartida. ALB puede enviar tráfico si todos los targets están no saludables. |
| `GET /api/health` | Contrato heredado para E2E. Verificar que producción no expone el nombre de la base. |
| CloudWatch | Logs de los cuatro procesos, correlación por `X-Request-ID`, latencia, 4xx/5xx, targets saludables, CPU/memoria, conexiones y presión de RDS. Vigilar conexiones activas del ALB y medir de forma separada conexiones Socket.IO, entrega y reconexiones. |
| RQ | Ejecutar `python scripts/monitorear_rq.py` en entorno interno autorizado. Medir cola, antigüedad, fallidos, workers y heartbeat de scheduler. |

Application Auto Scaling ajustará `ecs:service:DesiredCount` del servicio web entre **2 y 10 tareas** con seguimiento de objetivo de CPU y, si el perfil HTTP lo respalda, solicitudes por target. El volumen de peticiones por sí solo no refleja los WebSockets abiertos. Ajustar objetivos y cooldown después de medir CPU, memoria, conexiones vivas, latencia y capacidad de base. Considerar escalado independiente del worker por una métrica de cola por tarea complementada con antigüedad, una vez instrumentada. El límite de tareas debe contemplar conexiones de los pools, el solapamiento de revisiones, worker y migraciones. [Seguimiento de objetivo ECS](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/service-autoscaling-targettracking.html) · [Sondas ALB y fail-open](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html)

**Objetivo de validación:** hasta 2000 usuarios virtuales concurrentes en preproducción AWS, con datos aislados y rampas de 500, 1000 y 2000. Medir por escenario y durante escala, drenaje y reconexión. Comparar p95 de carta en caché ≤ 500 ms, p95 de creación de pedido ≤ 1,5 s y entrega de cambios a cliente/KDS ≤ 2 s. Registrar errores HTTP, desconexiones, tiempos de estabilización, saturación y backlog. Las pruebas Locust se complementan con clientes Socket.IO para medir sesiones y entrega. La línea base local de 2000 registró cero errores y p95 global de 7,4 s. La capacidad en AWS se determinará con esta validación. [Evidencia local](evidencias/carga/RESUMEN.md) · [RNF](../.kiro/specs/requirements.md)

## 6. CI/CD, migración y reversión

1. [CD manual AWS](../.github/workflows/cd.yml) usa GitHub Environments, aprobación de producción y exclusión mutua del CD en el repositorio. Exige un CI por push exitoso con `CI required checks` aprobado para el mismo SHA.
2. GitHub Actions selecciona el SHA aprobado y asume por OIDC un rol restringido al repositorio y entorno. Inicia AWS CodeBuild para ese SHA y espera el resultado de esa compilación. [CodeBuild](../buildspec.yml) construye y publica la imagen `linux/arm64`. El CD resuelve el digest de la etiqueta exclusiva de la corrida y espera el escaneo básico ECR. Exige estado `COMPLETE` y bloquea hallazgos `HIGH` o `CRITICAL`. Promover el mismo digest en las cuatro definiciones de tarea. Separar el rol de compilación, limitado a ECR y sus artefactos, del rol de despliegue. La conexión del repositorio y el entorno ARM de CodeBuild quedan por configurar. [OIDC de GitHub en AWS](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws) · [Entornos de CodeBuild](https://docs.aws.amazon.com/codebuild/latest/userguide/build-env-ref-compute-types.html)
3. Ejecutar una sola tarea Alembic con `RunTask`. Rechazar fallos de colocación. Capturar el ARN devuelto, esperar su estado `STOPPED` y consultar **ese ARN**. Continuar únicamente si la espera concluye y el contenedor de migración tiene `exitCode=0`. Capturar revisión Alembic, logs y digest. Timeout o salida ausente bloquean la publicación. Antes de reintentar, confirmar si la tarea anterior continúa activa. Confirmar compatibilidad del esquema con la revisión anterior y respaldo recuperable antes de migrar. [API RunTask](https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_RunTask.html)
4. Actualizar worker, web y scheduler en ese orden, esperando la estabilidad de cada servicio con la revisión exacta. Conservar la configuración de despliegue de cada servicio. Scheduler exige una única tarea y relevo sin solapamiento. El CD consulta readiness si `API_BASE_URL` está configurada. Verificar aparte heartbeat, WebSocket/polling y cola antes de publicar Pages. [Circuit breaker ECS](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/deployment-circuit-breaker.html)
5. Ante fallo, detener la promoción y revisar qué servicios cambiaron. Restaurar las revisiones previas compatibles con el esquema y los trabajos en cola. El rollback del contenedor no revierte Alembic. Una corrección de esquema o restauración de datos requiere un procedimiento aprobado y evidencia de recuperación.

### Variables del entorno de GitHub

| Variables | Valor esperado |
| --- | --- |
| `AWS_DEPLOY_ROLE_ARN` | Rol OIDC existente, limitado a los recursos del entorno. |
| `AWS_CODEBUILD_PROJECT` | Proyecto existente con origen GitHub, soporte Docker y capacidad para compilar ARM64. El workflow proporciona `buildspec.yml` y el SHA. |
| `AWS_RDS_CA_SHA256` | SHA-256 del bundle oficial regional utilizado en la imagen, en minúsculas. |
| `AWS_ECS_CLUSTER`, `AWS_ECS_WEB_SERVICE`, `AWS_ECS_WORKER_SERVICE`, `AWS_ECS_SCHEDULER_SERVICE` | Clúster y tres servicios activos existentes con familias ARM64 de PC3. La evidencia PC3 registró familias y tareas puntuales, con cero servicios activos. |
| `AWS_ECS_MIGRATION_TASK_DEFINITION` | Revisión exacta de la familia `raiz-andina-migration` de PC3, con su rol, referencias SSM y `RAIZ_AWS_RDS_HOST`. El CD sustituye su comando de contingencia por la migración versionada, con bloqueo MySQL y comprobaciones de destino, TLS y revisión final. |
| `AWS_ECS_MIGRATION_SUBNETS`, `AWS_ECS_MIGRATION_SECURITY_GROUPS` | Listas separadas por coma de las subredes privadas y grupos de seguridad existentes de migración. |
| `API_BASE_URL` | Origen HTTPS, opcional hasta habilitar el endpoint público. |

El repositorio ECR usado es `raiz-andina/backend` en `us-east-2`, con escaneo básico al publicar. El rol de compilación publica en ECR. El rol de despliegue consulta ECR, inicia y consulta CodeBuild, opera sobre el clúster existente y necesita `iam:PassRole` acotado a los roles ECS existentes. Para migración se deshabilita la IP pública. El workflow requiere que la infraestructura y permisos ya existan.

## 7. Adaptaciones de Azure a AWS

| Configuración anterior | Adaptación pendiente |
| --- | --- |
| Container Apps, revisiones e ingreso | Definiciones de tareas, servicios ECS, rolling deploy, target group IP, listener ALB, ACM y security groups. |
| Azure MySQL Flexible Server | Endpoint de RDS MySQL 8.4 LTS, bundle CA, parámetro TLS, usuarios, acceso privado, respaldo y restauración. |
| Reglas de réplicas de Container Apps | Application Auto Scaling para web de 2 a 10 tareas. Escalado de worker sujeto a métricas. Scheduler fijo. |
| Job de Azure | Tarea ECS puntual con espera y comprobación de salida por ARN. |
| `azure/login`, comandos `az`, variables `ACR_NAME`, `AZURE_RESOURCE_GROUP`, `ACA_*` | OIDC AWS, comandos ECS y variables futuras de región, clúster, servicios, task definitions, subredes, grupos de seguridad y registro. CodeBuild como constructor y Amazon ECR como registro de imágenes. |
| Key Vault y Log Analytics | Referencias de secretos, IAM de ejecución y CloudWatch Logs/Alarmas. |
| DNS, Pages, frontend y callbacks | Actualizar origen y endpoint público al ALB, manteniendo el dominio de Cloudflare. Verificar CSP, CORS, webhook y reconexión. |

## 8. Riesgos y validaciones antes de producción

| Riesgo | Validación pendiente |
| --- | --- |
| Elegibilidad y gasto en AWS Free | Confirmar con la revisión paralela los servicios permitidos, crédito informado de USD 100, cuotas, vigencia, costos de ALB, RDS, ElastiCache, Fargate, CodeBuild, ECR, salida de red y logs. Definir presupuesto, límites y criterio de parada antes de autorizar recursos. |
| Saturación o pérdida de eventos | Ejecutar el plan hasta 2000, verificar afinidad, recuperación al perder una tarea, degradación al caer Valkey, RQ y ausencia de duplicados del scheduler durante el relevo. |
| Datos y reversión | Ensayar migración compatible, restauración, cambio de CA y rotación de secretos. Definir disponibilidad de RDS tras validar costo y requisitos. |
| Exposición del origen y de integraciones | Verificar acceso solo vía Cloudflare, IP de cliente confiable, `/api/dev/*` con 404, CSP, redacción de logs, Pages, webhook TEST, Cloudinary y SMTP con datos de prueba autorizados. |
| Dependencias e imagen base | Revisar los hallazgos Debian residuales y refrescar el escaneo antes de publicar. Cerrar la rotación de credenciales E2E documentada. [Clasificación y escaneo](evidencias/sprint3/actividad-3/seguridad-imagen.md) · [Evidencia Actividad 2](evidencias/sprint3/actividad-2/RESUMEN.md) |

Los tamaños de Fargate y RDS, la modalidad de RDS, el parche 8.4.x, el failover de Valkey, las cuotas y la arquitectura de salida siguen pendientes de la validación paralela. El diseño no acredita recursos provisionados ni capacidad medida en AWS. [Evidencia Actividad 3](evidencias/sprint3/actividad-3/RESUMEN.md)
