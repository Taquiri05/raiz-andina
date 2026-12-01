# Arquitectura de despliegue · Sprint 3

Cloudflare Pages sirve la SPA React en [raiz-andina.com](https://raiz-andina.com) y Cloudflare DNS resuelve los dominios. El registro DNS de la API apunta a Amazon CloudFront, que termina HTTPS/WSS y usa un origen VPC hasta un ALB interno. En `us-east-2`, AWS aloja ECS Fargate ARM64, Amazon RDS MySQL 8.4 LTS y Amazon ElastiCache Valkey 9.0 (`cache.t4g.small`). El código mantiene un monolito modular con Clean Architecture y tres procesos de ejecución independientes. [Modelo C4](arquitectura/c4-despliegue.md) · [Evidencia de operación](evidencias/sprint3/actividad-3/RESUMEN.md)

## 1. Procesos en ECS Fargate

| Proceso | Comando de la imagen | Configuración |
| --- | --- | --- |
| Web | `gunicorn --bind 0.0.0.0:5000 --worker-class gthread --workers 1 --threads 8 run:app` | Servicio con target group ALB tipo `ip` y red `awsvpc`. Un proceso Gunicorn por tarea. Los ocho hilos son la configuración actual que se medirá. |
| Worker | `python worker.py` | Servicio interno. Consume `default` y procesa reintentos diferidos. |
| Scheduler | `python scheduler.py` | Servicio interno con una tarea deseada y sin autoescalamiento. Relevo con parada de revisión anterior antes de iniciar la nueva (`minimumHealthyPercent=0`, `maximumPercent=100`). Medir la pausa y verificar un solo heartbeat activo. |
| Migración | `python -m scripts.migrar_aws` | Tarea puntual ECS `RunTask`, misma imagen por digest y usuario MySQL con permisos de migración. |

Para las cuatro definiciones de tarea ARM64, usar `runtimePlatform` con `operatingSystemFamily=LINUX` y `cpuArchitecture=ARM64` en las definiciones de tarea, y un digest que incluya `linux/arm64`. Docker Buildx usa el objetivo `aws` con el bundle CA de RDS validado. ECR escanea el digest publicado. [Plataforma de ejecución de ECS](https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_RuntimePlatform.html)

## 2. Red, TLS y Socket.IO

- **Frontend.** El navegador obtiene la SPA por HTTPS desde Cloudflare Pages.
- **API y Socket.IO.** El navegador usa `https://api.raiz-andina.com/api` y WSS bajo `/socket.io/`. El CNAME en Cloudflare opera en modo solo DNS. CloudFront procesa HTTPS/WSS sin caché para la API y alcanza el ALB interno por HTTP 80 mediante el origen VPC. El ALB reenvía por HTTP 5000 a las tareas web. Su security group permite el ingreso desde el security group del origen VPC de CloudFront. [Detalle y configuración](despliegue-cloudfront.md)
- **IP del cliente.** La función de CloudFront sobrescribe `CF-Connecting-IP`. Flask confía en esa cabecera solo si el salto pertenece a los rangos del ALB configurados en `TRUSTED_PROXY_CIDRS`.
- **Web, worker y migración → RDS.** MySQL 3306 privado con TLS y validación del nombre del servidor mediante el bundle CA de RDS. La migración usa su propia identidad de MySQL.
- **Web, worker y scheduler → Valkey.** TLS 6379 en red privada. Valkey coordina caché, colas RQ y Pub/Sub para Socket.IO entre tareas web. La conexión WebSocket establecida queda en el mismo target. El target group tiene afinidad por cookie para sondeo, pero el cliente actual inicia por WebSocket y carece de fallback automático si falla su apertura. La prueba de eventos cruzados con clientes conectados a tareas distintas sigue pendiente.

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

Configurar `FRONTEND_URL=https://raiz-andina.com` y permitir ese origen exacto en `CORS_ORIGINS`, sin barra final. La vista previa `https://raiz-andina-33q.pages.dev` se permitió durante las pruebas. En el cliente, `VITE_API_URL=https://api.raiz-andina.com/api`. La API usa JWT por `Authorization` y Socket.IO recibe su autenticación en el handshake.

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
| `GET /api/health/ready` | Comprobación operativa tras el despliegue. Exigir 200. Devuelve 503 si falla RDS o Valkey. El target group usa `/api/health/live` según la evidencia de ECS. |
| `GET /api/health` | Contrato heredado para E2E. Verificar que producción no expone el nombre de la base. |
| CloudWatch | Logs de los cuatro procesos, correlación por `X-Request-ID`, latencia, 4xx/5xx, targets saludables, CPU/memoria, conexiones y presión de RDS. Vigilar conexiones activas del ALB y medir de forma separada conexiones Socket.IO, entrega y reconexiones. |
| RQ | Ejecutar `python scripts/monitorear_rq.py` en entorno interno autorizado. Medir cola, antigüedad, fallidos, workers y heartbeat de scheduler. |

Application Auto Scaling está configurado para ajustar `ecs:service:DesiredCount` del servicio web entre **2 y 10 tareas** con seguimiento de objetivo de CPU y, si el perfil HTTP lo respalda, solicitudes por target. El volumen de peticiones por sí solo no refleja los WebSockets abiertos. Ajustar objetivos y cooldown después de medir CPU, memoria, conexiones vivas, latencia y capacidad de base. Considerar escalado independiente del worker por una métrica de cola por tarea complementada con antigüedad, una vez instrumentada. El límite de tareas debe contemplar conexiones de los pools, el solapamiento de revisiones, worker y migraciones. [Seguimiento de objetivo ECS](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/service-autoscaling-targettracking.html) · [Sondas ALB y fail-open](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html)

**Objetivo de validación:** hasta 2000 usuarios virtuales concurrentes en preproducción AWS, con datos aislados y rampas de 500, 1000 y 2000. Medir por escenario y durante escala, drenaje y reconexión. Comparar p95 de carta en caché ≤ 500 ms, p95 de creación de pedido ≤ 1,5 s y entrega de cambios a cliente/KDS ≤ 2 s. Registrar errores HTTP, desconexiones, tiempos de estabilización, saturación y backlog. Las pruebas Locust se complementan con clientes Socket.IO para medir sesiones y entrega. La línea base local de 2000 registró cero errores y p95 global de 7,4 s. La capacidad en AWS se determinará con esta validación. [Evidencia local](evidencias/carga/RESUMEN.md) · [RNF](../.kiro/specs/requirements.md)

## 6. Integración y despliegue manual

Preparar el mismo SHA en un árbol de trabajo limpio. En los pasos de compilación, usar el lockfile y el entorno autorizado. Ejecutar las pruebas dirigidas al cambio y conservar los resultados junto con el SHA. Los pasos que escriben en un servicio se ejecutan únicamente con autorización.

1. **Backend.** Construir desde el SHA aprobado con [construir_imagen_aws.ps1](../backend/scripts/construir_imagen_aws.ps1). El modo local verifica Linux ARM64. Con `-Publicar`, el operador publica en `raiz-andina/backend` de ECR en `us-east-2`. Registrar el digest, esperar el escaneo y revisar su resultado antes de promover.
2. **Migración.** Comparar la revisión de RDS con la del código. Si cambia el esquema, revisar compatibilidad con la revisión anterior y confirmar un respaldo recuperable. Ejecutar una única tarea privada ECS con el mismo digest, la familia de migración, las referencias SSM y el comando `python -m scripts.migrar_aws`. Registrar el ARN que devuelve `RunTask`, esperar `STOPPED` y consultar ese ARN. Continuar únicamente con `exitCode=0` y la revisión Alembic prevista.
3. **Servicios ECS.** Generar con [preparar_despliegue_ecs.py](../backend/scripts/preparar_despliegue_ecs.py) las definiciones para web, worker y scheduler. Registrar las tres revisiones apuntando al mismo digest. Crear y revisar un conjunto de cambios para la pila de servicios existente. Debe cambiar únicamente `TaskDefinition` de los tres servicios. Aplicarlo, esperar estabilidad, comprobar destinos saludables, logs y heartbeat. Mantener una sola tarea de scheduler. [Comandos de preparación y aplicación](despliegue-sandbox.md#5-pasos-del-despliegue)
4. **Frontend.** Desde `frontend/`, ejecutar en la misma sesión `npm ci` y `npm run build:public` con las variables públicas de la sección 4. Para la entrega con Mercado Pago Sandbox, fijar `VITE_MP_MODO_PRUEBA=true` y usar la clave pública de prueba correspondiente al token de prueba configurado en el backend. Publicar solo el directorio `dist` en el proyecto Cloudflare Pages existente, tras autorizar la publicación.
5. **Verificación y registro.** Consultar la SPA, readiness, una lectura de catálogo, preflight CORS y WebSocket. Revisar las revisiones ECS, el digest de ECR y la revisión Alembic. Registrar por separado los resultados de pago Sandbox y de Cloudinary cuando se ejecute una prueba autorizada.
6. **Reversión.** Promover las revisiones ECS previas compatibles con el esquema y recuperar la publicación anterior de Pages si procede. La reversión de contenedores no revierte Alembic. Conservar antes de publicar las revisiones previas, el digest y la identificación de la publicación de Pages.

GitHub Actions y CodeBuild quedan como trabajo posterior. Los [workflows](../.github/workflows/) y [buildspec](../buildspec.yml) se conservan como referencia. La operación de esta entrega usa el procedimiento manual. La [preparación de CI/CD controlado](cicd-controlado.md) documenta la transición a GitHub Actions sin CodeBuild.

## 7. Adaptaciones de Azure a AWS

| Configuración anterior | Equivalente en AWS |
| --- | --- |
| Container Apps, revisiones e ingreso | Definiciones de tareas, servicios ECS, rolling deploy, target group IP, listener ALB, ACM y security groups. |
| Azure MySQL Flexible Server | Endpoint de RDS MySQL 8.4 LTS, bundle CA, parámetro TLS, usuarios, acceso privado, respaldo y restauración. |
| Reglas de réplicas de Container Apps | Application Auto Scaling para web de 2 a 10 tareas. Escalado de worker sujeto a métricas. Scheduler fijo. |
| Job de Azure | Tarea ECS puntual con espera y comprobación de salida por ARN. |
| `azure/login`, comandos `az`, variables `ACR_NAME`, `AZURE_RESOURCE_GROUP`, `ACA_*` | OIDC AWS, comandos ECS y variables futuras de región, clúster, servicios, task definitions, subredes, grupos de seguridad y registro. CodeBuild como constructor y Amazon ECR como registro de imágenes. |
| Key Vault y Log Analytics | Referencias de secretos, IAM de ejecución y CloudWatch Logs/Alarmas. |
| DNS, Pages, frontend y callbacks | Cloudflare conserva DNS y Pages. CloudFront expone la API hacia el ALB interno. |

## 8. Riesgos y validaciones antes de producción

| Riesgo | Validación pendiente |
| --- | --- |
| Elegibilidad y gasto en AWS Free | Confirmar con la revisión paralela los servicios permitidos, crédito informado de USD 100, cuotas, vigencia, costos de ALB, RDS, ElastiCache, Fargate, CodeBuild, ECR, salida de red y logs. Definir presupuesto, límites y criterio de parada antes de autorizar recursos. |
| Saturación o pérdida de eventos | Ejecutar el plan hasta 2000, verificar afinidad, recuperación al perder una tarea, degradación al caer Valkey, RQ y ausencia de duplicados del scheduler durante el relevo. |
| Datos y reversión | Ensayar migración compatible, restauración, cambio de CA y rotación de secretos. Definir disponibilidad de RDS tras validar costo y requisitos. |
| Exposición del origen y de integraciones | Verificar acceso al ALB solo vía CloudFront, IP de cliente confiable, `/api/dev/*` con 404, CSP, redacción de logs, Pages, webhook TEST, Cloudinary y SMTP con datos de prueba autorizados. |
| Dependencias e imagen base | Revisar los hallazgos Debian residuales y refrescar el escaneo antes de publicar. Cerrar la rotación de credenciales E2E documentada. [Clasificación y escaneo](evidencias/sprint3/actividad-3/seguridad-imagen.md) · [Evidencia Actividad 2](evidencias/sprint3/actividad-2/RESUMEN.md) |

La prueba de 2000 usuarios en AWS, la entrega de eventos entre dos tareas y el cierre de la deriva del security group siguen pendientes. [Evidencia Actividad 3](evidencias/sprint3/actividad-3/RESUMEN.md)
