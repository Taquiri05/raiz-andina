# CI/CD controlado · Raíz Andina

Preparación local para `sprint3/despliegue`. El flujo reutiliza GitHub Actions, ECR, la pila de servicios de ECS Fargate y Cloudflare Pages Direct Upload. `buildspec.yml` conserva el procedimiento histórico de CodeBuild.

## Sonda OIDC para Claude CHAT 02

[Diagnóstico OIDC](../.github/workflows/oidc-probe.yml) solicita a GitHub un token con audiencia `sts.amazonaws.com` y escribe únicamente el `sub` y la audiencia validados. Comprueba emisor, audiencia, repositorio y rama. No necesita proveedor IAM, rol AWS ni secretos del repositorio. El trabajo no declara un GitHub Environment. La API del repositorio confirmó que la personalización del subject usa el formato predeterminado. La prueba local verifica ambos formatos con tokens sintéticos. La confirmación de la identidad emitida requiere ejecutar esta sonda en GitHub.

| Campo | Valor |
| --- | --- |
| Emisor y proveedor IAM | `https://token.actions.githubusercontent.com` |
| Audiencia | `sts.amazonaws.com` |
| Subject esperado con el formato estándar | `repo:Taquiri05/raiz-andina:ref:refs/heads/sprint3/despliegue` |
| Condición de confianza | `StringEquals` para `token.actions.githubusercontent.com:aud` y para `token.actions.githubusercontent.com:sub` |
| Acción de confianza | `sts:AssumeRoleWithWebIdentity` |

CHAT 02 debe usar el `sub=` observado, incluida la variante con IDs inmutables si GitHub la emite. Mantener la rama de publicación bajo control de escritura. Cambiar la configuración de subject o añadir un Environment requiere volver a validar el valor. [Referencia OIDC](https://docs.github.com/en/actions/reference/security/oidc)

## Permisos para revisar con CHAT 02

Acotar recursos a `us-east-2`, al repositorio ECR, al clúster y a la pila existente según el soporte de IAM de cada acción. Validar el principal efectivo y sus restricciones externas antes de habilitar el flujo.

| Operación | Permisos a revisar |
| --- | --- |
| ECR `raiz-andina/backend` | `ecr:GetAuthorizationToken` con recurso global según el servicio. En el repositorio, `DescribeRepositories`, `DescribeImages`, `DescribeImageScanFindings`, `BatchCheckLayerAvailability`, `InitiateLayerUpload`, `UploadLayerPart`, `CompleteLayerUpload` y `PutImage`. El pipeline espera el escaneo básico al publicar. |
| ECS `raiz-andina` | `DescribeServices`, `DescribeTaskDefinition`, `RegisterTaskDefinition` y `TagResource` si se conservan etiquetas permitidas. Para migraciones, `ListTasks`, `RunTask` y `DescribeTasks`. `iam:PassRole` solo para los roles de tarea y ejecución existentes, con `iam:PassedToService=ecs-tasks.amazonaws.com`. |
| CloudFormation `raiz-andina-pc4-services` | `DescribeStacks`, `GetTemplate`, `CreateChangeSet`, `DescribeChangeSet` y `ExecuteChangeSet`. Confirmar si la pila tiene un rol de servicio. Si opera con permisos de la sesión, verificar también los permisos ECS que CloudFormation necesita para actualizar esos tres servicios. |
| ALB | `elasticloadbalancing:DescribeTargetHealth` para comprobar los destinos web del servicio existente. |

Los roles de ejecución ECS conservan el acceso a sus referencias SSM. GitHub Actions no necesita leer valores de SSM ni crear roles o repositorios. Validar la confianza OIDC y los permisos de operación por separado. [Autorización ECR](https://docs.aws.amazon.com/service-authorization/latest/reference/list_amazonelasticcontainerregistry.html) · [Roles ECS](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task_execution_IAM_role.html) · [PassRole](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_passrole.html)

## Variables y activación

| Configuración | Uso |
| --- | --- |
| `RAIZ_CD_VERIFY=true` | En un push en la rama autorizada, con `RAIZ_CD_ENABLED` vacío o `false`, ejecuta un ensayo independiente del resultado del CI. Este modo solo construye en el runner y bloquea autenticación y publicación. |
| `RAIZ_CD_ENABLED=true` | Permite la promoción si una ejecución manual marca `publicar`, o si una corrida por push también tiene `RAIZ_CD_AUTO=true`. Los dos interruptores están deshabilitados cuando no se configuran. |
| `AWS_ACCOUNT_ID`, `AWS_DEPLOY_ROLE_ARN`, `AWS_RDS_CA_SHA256` | Cuenta, rol federado y SHA-256 aprobado de la CA regional. La CA también se requiere para la construcción sin publicación. |
| `RAIZ_CD_LEGACY_IMAGE_DIGEST`, `RAIZ_CD_LEGACY_IMAGE_SHA` | Par digest/SHA verificado de la imagen instalada si no tiene etiqueta del nuevo pipeline. Determinarlo a partir de la revisión ECS y la evidencia ECR vigentes. |
| `AWS_ECS_MIGRATION_TASK_DEFINITION`, `AWS_ECS_MIGRATION_SUBNETS`, `AWS_ECS_MIGRATION_SECURITY_GROUPS` | Referencia exacta y red privada de la tarea de migración existente. Solo se requieren cuando cambia `backend/migrations`. |
| `RAIZ_CD_MIGRATION_SHA` | Autoriza exactamente el SHA que cambia las migraciones después de verificar compatibilidad hacia atrás y respaldo recuperable. |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_PAGES_PROJECT`, `RAIZ_MP_PUBLIC_KEY_TEST` | Identidad del proyecto Direct Upload y clave **pública** Sandbox. La prueba de construcción usa un marcador. |
| Secreto `CLOUDFLARE_API_TOKEN` | Token dedicado con permiso de edición de Pages en la cuenta indicada. Disponible solo para la promoción. |

La sonda se puede disparar por un push autorizado que incluya su definición en `sprint3/despliegue`. Así puede verificarse sin modificar `main`. La disponibilidad de `workflow_dispatch` depende de la definición registrada en la rama predeterminada. Si GitHub no ofrece el CD manual de esta rama, el primer ensayo de construcción usa `RAIZ_CD_VERIFY` por push. Mantener la promoción desactivada en ese ensayo. [Eventos GitHub Actions](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)

## Aprobación, comprobaciones y reversión

1. `CI required checks` debe aprobar para el SHA y la rama exactos de una corrida por push. El flujo verifica la punta de la rama de nuevo antes de escribir en cada plataforma. Los artefactos de una corrida habilitada se conservan un día. Los pushes en la rama de despliegue no cancelan la corrida activa. La promoción también se serializa en su propio grupo.
2. La compilación ARM64 verifica la CA, la arquitectura y las dependencias. El Dockerfile ejecuta `pip check` antes de retirar `pip`. La imagen final se verifica sin red. La promoción coteja la etiqueta OCI del SHA y resuelve el digest publicado en ECR. Bloquea severidades altas o críticas. Si hay cambios de migración, exige autorización del SHA, una sola tarea privada y código de salida cero.
3. La promoción actualiza únicamente `TaskDefinition` en los tres servicios por un conjunto de cambios de CloudFormation. Conserva el resto de propiedades y referencias de secretos. Comprueba estabilidad de ECS, destinos saludables, readiness, lectura de sedes, CORS y el handshake de Engine.IO por sondeo y WebSocket.
4. Wrangler publica el `dist` del mismo SHA después de estabilizar el backend. El dominio debe servir `raiz-release.json` con el SHA. Se conserva el ID anterior de Pages y la plantilla ECS previa para revertir. Si el estado remoto cambió por otra corrida, la reversión se detiene. Si un runner se interrumpe o la plataforma queda en transición, el operador verifica los estados antes de reintentar con el [procedimiento existente](despliegue.md#6-integración-y-despliegue-manual).
5. La reversión restaura versiones compatibles de Pages y ECS. La base de datos conserva las migraciones aplicadas. Las comprobaciones públicas no crean pedidos, no cobran y no verifican la entrega de eventos entre réplicas. [CloudFormation change sets](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/using-cfn-updating-stacks-changesets.html) · [Reversión Pages](https://developers.cloudflare.com/pages/configuration/rollbacks/)

Primero ejecutar la sonda OIDC, luego el ensayo de construcción y finalmente una promoción autorizada. Antes de activar el disparador automático, confirmar minutos y almacenamiento incluidos en GitHub, controles de la rama y permisos AWS/Cloudflare. Se reutilizan los recursos existentes y el escaneo de ECR. Las pruebas de carga y escalamiento quedan para el cierre.

## Despliegue controlado del frontend

[CI](../.github/workflows/ci.yml) ejecuta [CD de frontend](../.github/workflows/cd-frontend.yml) después de `CI required checks` para un push en `sprint3/despliegue`, en el primer intento y solo si `RAIZ_FRONTEND_CD_TARGET` coincide exactamente con el SHA. `RAIZ_CD_ENABLED` y `RAIZ_CD_AUTO` deben estar desactivadas. Tras la corrida se retira la autorización de ese SHA.

El workflow verifica el CI y la punta de la rama, compila el frontend con la configuración pública de Mercado Pago Sandbox y transfiere únicamente el artefacto de Pages con su SHA-256. El token de cuenta de Cloudflare requiere edición de Pages y se inyecta solo en el paso que publica con Wrangler. El flujo tiene permisos de lectura en GitHub y comprueba el SHA, el bundle de pagos, los encabezados, CORS y Engine.IO por polling y WebSocket desde los dos orígenes públicos.

Antes de publicar se registra el ID del despliegue anterior y se comprueba que sea una versión exitosa de producción. Si falla la publicación o una comprobación posterior, el flujo intenta restaurar ese ID únicamente cuando el despliegue vigente pertenece al SHA y a la corrida que intentaron promoverlo.

## Primer despliegue controlado del backend

El workflow [de backend](../.github/workflows/backend-controlado.yml) exige un push nuevo en `sprint3/despliegue`, intento 1 y `RAIZ_BACKEND_CD_TARGET` igual al SHA exacto. El controlador espera `CI required checks` antes de operar en AWS. La ejecución reutiliza el digest aprobado y las definiciones ECS existentes. El change set solo puede modificar `TaskDefinition` de web, worker y scheduler, sin reemplazos.

La primera tarea Fargate consulta Valkey en lectura y ECS debe confirmar su detención antes de ejecutar el change set. La segunda inicia después de estabilizar las revisiones nuevas. Cada tarea tiene su propio límite inferior a cinco minutos y conserva la red del scheduler. En la fase posterior se cruzan el arranque de las tareas ECS, sus streams de CloudWatch y los registros de Valkey. La verificación exige renovación del heartbeat del scheduler y aumento del contador de trabajos completados del worker identificado. Una falla de esta fase o de las comprobaciones públicas activa la reversión a las revisiones anteriores.
