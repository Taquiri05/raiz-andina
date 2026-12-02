# CI/CD controlado · Raíz Andina

Procedimiento para `sprint3/despliegue`. El flujo reutiliza GitHub Actions, ECR, la pila de servicios de ECS Fargate y Cloudflare Pages Direct Upload. `buildspec.yml` conserva el procedimiento histórico de CodeBuild.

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
| `RAIZ_CD_VERIFY=<SHA>` | Ensayo puntual de lectura tras el CI del SHA exacto, con ambos interruptores de promoción desactivados. Retirar o restaurar el valor al terminar. |
| `RAIZ_CD_ENABLED=true` y `RAIZ_CD_AUTO=true` | Habilitan la promoción automática tras un push aprobado, en el primer intento y con protección activa de la rama. Ausentes o en `false`, la promoción queda desactivada. |
| `AWS_DEPLOY_ROLE_ARN`, `AWS_RDS_CA_SHA256` | Rol federado y checksum aprobado de la CA regional. El workflow fija la cuenta de AWS verificada en las corridas controladas. |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_PAGES_PROJECT`, `RAIZ_MP_PUBLIC_KEY_TEST` | Identidad del proyecto Direct Upload y clave **pública** Sandbox. La prueba de construcción usa un marcador. |
| Secreto `CLOUDFLARE_API_TOKEN` | Token dedicado con permiso de edición de Pages en la cuenta indicada. Disponible solo para la promoción. |

El ensayo de solo lectura se dispara mediante un push autorizado cuyo SHA coincida con `RAIZ_CD_VERIFY`. Ambos interruptores de promoción deben estar desactivados. [Eventos GitHub Actions](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)

## Controles compartidos

El workflow preserva la comprobación del SHA exacto de CI y de la punta de la rama. La promoción se serializa. El backend verifica la CA regional, arquitectura ARM64, usuario sin privilegios y ausencia de hallazgos altos o críticos en ECR. El frontend conserva el destino Direct Upload, la API HTTPS y el modo Sandbox. Los dos componentes conservan un punto de reversión. Las comprobaciones HTTP y WebSocket no crean pedidos ni verifican carga o escalamiento. [Validación de change sets](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/using-cfn-updating-stacks-changesets.html) · [Reversión de Pages](https://developers.cloudflare.com/pages/configuration/rollbacks/)

## Despliegue controlado del frontend

[CI](../.github/workflows/ci.yml) ejecuta [CD de frontend](../.github/workflows/cd-frontend.yml) después de `CI required checks` para un push en `sprint3/despliegue`, en el primer intento y solo si `RAIZ_FRONTEND_CD_TARGET` coincide exactamente con el SHA. `RAIZ_CD_ENABLED` y `RAIZ_CD_AUTO` deben estar desactivadas. Tras la corrida se retira la autorización de ese SHA.

El workflow verifica el CI y la punta de la rama, compila el frontend con la configuración pública de Mercado Pago Sandbox y transfiere únicamente el artefacto de Pages con su SHA-256. El token de cuenta de Cloudflare requiere edición de Pages y se inyecta solo en el paso que publica con Wrangler. El flujo tiene permisos de lectura en GitHub y comprueba el SHA, el bundle de pagos, los encabezados, CORS y Engine.IO por polling y WebSocket desde los dos orígenes públicos.

Antes de publicar se registra el ID del despliegue anterior y se comprueba que sea una versión exitosa de producción. Si falla la publicación o una comprobación posterior, el flujo intenta restaurar ese ID únicamente cuando el despliegue vigente pertenece al SHA y a la corrida que intentaron promoverlo.

## Primer despliegue controlado del backend

El workflow [de backend](../.github/workflows/backend-controlado.yml) exige un push nuevo en `sprint3/despliegue`, intento 1 y `RAIZ_BACKEND_CD_TARGET` igual al SHA exacto. El controlador espera `CI required checks` antes de operar en AWS. La ejecución reutiliza el digest aprobado y las definiciones ECS existentes. El change set solo puede modificar `TaskDefinition` de web, worker y scheduler, sin reemplazos.

La primera tarea Fargate consulta Valkey en lectura y ECS debe confirmar su detención antes de ejecutar el change set. La segunda inicia después de estabilizar las revisiones nuevas. Cada tarea tiene su propio límite inferior a cinco minutos y conserva la red del scheduler. En la fase posterior se cruzan el arranque de las tareas ECS, sus streams de CloudWatch y los registros de Valkey. La verificación exige renovación del heartbeat del scheduler y aumento del contador de trabajos completados del worker identificado. Una falla de esta fase o de las comprobaciones públicas activa la reversión a las revisiones anteriores.

## Operación de la promoción automática

1. Verificar que `sprint3/despliegue` tiene protección efectiva y exige `CI required checks` al integrar cambios. Restringir la escritura de workflows y el bypass a las cuentas autorizadas. Confirmar que no hay una corrida controlada activa. La configuración de GitHub del repositorio privado observada durante la implementación no ofrece reglas de rama con el plan actual.
2. En **Settings → Secrets and variables → Actions**, confirmar `AWS_DEPLOY_ROLE_ARN`, `AWS_RDS_CA_SHA256`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_PAGES_PROJECT`, `RAIZ_MP_PUBLIC_KEY_TEST` y el secreto `CLOUDFLARE_API_TOKEN`. El plan usa OIDC con una sesión restringida a lectura y verifica el proyecto Direct Upload y ambos orígenes antes de construir.
3. Para activar el flujo, poner `RAIZ_CD_ENABLED` y `RAIZ_CD_AUTO` en `true` después de verificar la protección y el ensayo. Un push ordinario inicia CI. El CD exige el SHA exacto, la punta vigente y el primer intento. Compara el backend y el frontend con sus respectivos SHA publicados. Si no hay cambios, conserva ambas publicaciones. Si detecta cambios de esquema, detiene la promoción y requiere una operación de migración y publicación autorizada por separado.
4. Confirmar el resumen de GitHub Actions. Cuando corresponde, el backend ARM64 pasa el escaneo ECR y se promueve por digest con dos sondas RQ independientes. El frontend conserva la API pública y la configuración Sandbox y usa Wrangler Direct Upload. Si fallan las comprobaciones de frontend después de promover ambos componentes, Pages intenta restaurar su despliegue anterior y el workflow restaura las revisiones previas de ECS.
5. Para suspender futuras promociones, poner ambos interruptores en `false` o retirarlos. Si hay una ejecución promoviendo, dejar que termine sus comprobaciones y su reversión automática. Si la reversión queda pendiente, cotejar el ID activo de Pages y las revisiones y la plantilla vigentes de CloudFormation con el resumen de la corrida antes de restaurar el despliegue anterior o aplicar un change set de reversión limitado a `TaskDefinition`. Verificar los dos orígenes web y readiness, catálogo, WebSocket y los servicios ECS tras restaurar. [Procedimiento de despliegue y reversión](despliegue.md#6-integración-y-despliegue-manual)
