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
| `RAIZ_CD_ENABLED`, `RAIZ_CD_AUTO`, `RAIZ_CD_TARGET` | Autorización general, modo automático y excepción por SHA. El modo excepcional requiere autorización general y la misma verificación de CI, punta y protección. |
| `RAIZ_FRONTEND_CD_AUTO` | Habilita Pages dentro del flujo coordinado. |
| `AWS_DEPLOY_ROLE_ARN`, `AWS_RDS_CA_SHA256` | Rol federado y checksum aprobado de la CA regional. El workflow fija la cuenta de AWS verificada en las corridas controladas. |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_PAGES_PROJECT`, `RAIZ_MP_PUBLIC_KEY_TEST` | Identidad del proyecto Direct Upload y clave **pública** Sandbox. La prueba de construcción usa un marcador. |
| Secreto `CLOUDFLARE_API_TOKEN` | Token dedicado con permiso de edición de Pages en la cuenta indicada. El plan lo usa para consultar Pages. La promoción lo usa para Direct Upload y recuperación. |

El ensayo de solo lectura se dispara mediante un push autorizado cuyo SHA coincida con `RAIZ_CD_VERIFY`. Ambos interruptores de promoción deben estar desactivados. [Eventos GitHub Actions](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)

## Controles compartidos

El workflow preserva la comprobación del SHA exacto de CI y de la punta de la rama. La promoción se serializa. El backend verifica la CA regional, arquitectura ARM64, usuario sin privilegios y ausencia de hallazgos altos o críticos en ECR. El frontend conserva el destino Direct Upload, la API HTTPS y el modo Sandbox. Los dos componentes conservan un punto de reversión. Las comprobaciones HTTP y WebSocket no crean pedidos ni verifican carga o escalamiento. [Validación de change sets](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/using-cfn-updating-stacks-changesets.html) · [Reversión de Pages](https://developers.cloudflare.com/pages/configuration/rollbacks/)

## Evidencia histórica del frontend

El primer despliegue controlado de Pages usó Wrangler después del CI del mismo SHA. El workflow histórico sigue disponible como referencia y ya carece de un llamador independiente en CI. Las publicaciones posteriores se coordinan en `ci.yml → cd.yml`. [Primera publicación verificada](https://github.com/Taquiri05/raiz-andina/actions/runs/46975455817)

## Primer despliegue controlado del backend

El workflow [de backend](../.github/workflows/backend-controlado.yml) exige un push nuevo en `sprint3/despliegue`, intento 1 y `RAIZ_BACKEND_CD_TARGET` igual al SHA exacto. El controlador espera `CI required checks` antes de operar en AWS. La ejecución reutiliza el digest aprobado y las definiciones ECS existentes. El change set solo puede modificar `TaskDefinition` de web, worker y scheduler, sin reemplazos.

La primera tarea Fargate consulta Valkey en lectura y ECS debe confirmar su detención antes de ejecutar el change set. La segunda inicia después de estabilizar las revisiones nuevas. Cada tarea tiene su propio límite inferior a cinco minutos y conserva la red del scheduler. En la fase posterior se cruzan el arranque de las tareas ECS, sus streams de CloudWatch y los registros de Valkey. La verificación exige renovación del heartbeat del scheduler y aumento del contador de trabajos completados del worker identificado. Una falla de esta fase o de las comprobaciones públicas activa la reversión a las revisiones anteriores.

## Activación y recuperación

Mantener la promoción desactivada mientras falte cualquiera de las condiciones de activación.

1. **GitHub.** Proteger `sprint3/despliegue` y exigir `CI required checks` como control de rama antes de activar. Limitar los permisos de escritura y bypass. Mantener ausentes `RAIZ_BACKEND_CD_TARGET`, `RAIZ_FRONTEND_CD_TARGET` y `RAIZ_ECR_CANDIDATE_SHA`. El ensayo remoto de lectura continúa disponible con `RAIZ_CD_VERIFY=<SHA>` y los interruptores apagados. El ensayo local de los controladores no exige acceso externo.
2. **Líneas base.** Confirmar por lectura el SHA identificado por ECR y el marcador de los dos orígenes de Pages. El frontend histórico `0ec9c9248c6070ec3c2ed655b12c2997759e1b6e` no adjunta el token de seguimiento al crear pagos de invitados. Si sigue publicado con un backend anterior al contrato nuevo, la publicación combinada requiere la ventana excepcional descrita abajo. Una línea base distinta e incompatible bloquea la promoción.
3. **AWS.** Confirmar una revisión existente de `raiz-andina-migration` en `AWS_ECS_MIGRATION_TASK_DEFINITION` y sus subredes y grupos de seguridad en `AWS_ECS_MIGRATION_SUBNETS` y `AWS_ECS_MIGRATION_SECURITY_GROUPS`. La red vigente requiere `assignPublicIp=ENABLED` en la tarea puntual. El `RunTask` adjunta `RaizDiagnostico=alembic` al crearla, tanto al inspeccionar como al aplicar la revisión. Validar OIDC y el acceso efectivo a registro y tareas ECS, CloudWatch, CloudFormation, ECR y `elasticloadbalancing:DescribeTargetHealth`. La tarea usa los roles, red y referencias SSM existentes. Verificar `ecs:StopTask` para la limpieza de la tarea de migración. Introducir solo el ARN del parámetro existente en `RAIZ_GROQ_SSM_PARAMETER_ARN`. La sesión de GitHub verifica su tipo con `ssm:DescribeParameters`, sin obtener valores. El rol de ejecución ECS debe poder inyectar ese SecureString y descifrarlo si usa una clave gestionada por el cliente. El proceso web conserva `CHATBOT_ENABLED=false` y `GROQ_MODEL=openai/gpt-oss-20b`. [Secretos de ECS mediante SSM](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/secrets-envvar-ssm-paramstore.html)
4. **Alembic.** La imagen aprobada debe contener exactamente `f1e6c4a9047b`, con la huella y la revisión padre admitidas. El modo `--verificar` de la tarea informa la revisión actual por CloudWatch y comprueba TLS, MySQL 8.4, el estado de las columnas y el índice único. Para escribir, autorizar el SHA con `RAIZ_CD_MIGRATION_SHA` y confirmar un snapshot manual cifrado de la misma instancia, disponible y creado durante las últimas 24 horas. Configurar su identificador en `RAIZ_CD_RDS_SNAPSHOT`. El rol OIDC necesita `rds:DescribeDBSnapshots` y `rds:DescribeDBInstances` para cotejarlo. La escritura usa `--aplicar-checkout` en una tarea independiente con bloqueo consultivo, y exige código de salida cero y la revisión exacta. Si la base ya está en el estado compatible, se omite la escritura. El CD conserva el esquema aditivo al restaurar ECS. [Metadatos de snapshots de RDS](https://docs.aws.amazon.com/AmazonRDS/latest/APIReference/API_DBSnapshot.html)
5. **Habilitación posterior.** Con las comprobaciones resueltas y autorización expresa, publicar primero el código con interruptores apagados. Para la primera promoción excepcional, fusionar el PR con los interruptores apagados y esperar el CI del push integrado. Fijar `RAIZ_CD_TARGET`, `RAIZ_CD_MIGRATION_SHA` y `RAIZ_CD_CHECKOUT_WINDOW_SHA` a ese SHA. Mantener `RAIZ_CD_AUTO=false`, habilitar Pages y luego `RAIZ_CD_ENABLED=true`. Ejecutar `ci.yml` mediante `workflow_dispatch` sobre `sprint3/despliegue` con el SHA integrado en `release_sha` y el ID del CI aprobado en `ci_run_id`. Al finalizar, apagar `RAIZ_CD_ENABLED` y `RAIZ_FRONTEND_CD_AUTO` y retirar los selectores del SHA puntual. Cuando se apruebe la automatización permanente, retirar `RAIZ_CD_TARGET` y activar `RAIZ_CD_AUTO`. El CI del mismo SHA, la punta y la protección siguen siendo obligatorios. Si Pages tiene cambios y su interruptor está apagado, se pospone Pages y se bloquea una publicación combinada.
6. **Seguimiento.** Revisar el resumen de Actions con SHA, CI, digest, Alembic, revisiones ECS y Pages. La concurrencia de GitHub no cancela la promoción en curso. Puede sustituir una ejecución pendiente por otra más nueva, que verificará nuevamente la punta de la rama. [Concurrencia en GitHub Actions](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)
7. **Reversión.** Si falla ECS o su verificación, Pages conserva el frontend previo. ECS puede volver a las revisiones previas únicamente sobre el esquema verificado. Si falla Pages, se espera la confirmación del ID anterior y su SHA en los dos orígenes antes de revertir ECS. Un resultado ambiguo detiene la corrida. Suspender siguientes promociones retirando los interruptores y el SHA excepcional, sin cancelar la corrida crítica. Revisar la publicación canónica de Pages, la plantilla y las tareas ECS y el último resultado de Alembic antes de autorizar otro intento. Un DDL parcial requiere conciliación separada. La recuperación de RDS debe ensayarse en una instancia apartada con autorización. [Reversión de Pages](https://developers.cloudflare.com/pages/configuration/rollbacks/)

## Ensayo local

Las pruebas de `.github/tests/test_cd.py` simulan GitHub, ECR, RDS, ECS y Pages. Cubren la publicación coordinada, control de SHA y concurrencia, esquema parcial y fallos de migración, salud de ECS, publicación ausente y reversión de Pages confirmada o ambigua. Ejecutar desde la raíz con `python -B -m unittest discover -s .github/tests -v`. El 10/12/2026 aprobaron **31 pruebas dirigidas** con conexiones de red y subprocesos externos bloqueados. También se validaron el YAML, la sintaxis de Bash y el AST de los scripts Python. El ensayo simula el DDL y no acredita permisos ni migración real de RDS.

La lectura de GitHub del 10/12/2026 confirmó que la rama no está protegida y no exige `CI required checks`. Los tres interruptores automáticos y los tres selectores de las rutas históricas están ausentes. El rol OIDC, el checksum de la CA de RDS y la configuración de Pages están declarados. Quedan pendientes la referencia SSM de Groq y las variables de definición y red de la tarea Alembic. La autorización de escritura y el snapshot se configuran únicamente para la transición pendiente, si la lectura de Alembic confirma que todavía es necesaria.


## Ventana excepcional para el primer checkout coordinado

La versión histórica ya guarda en `localStorage` el token que recibe por pedido. Omite enviarlo al crear el pago. La versión nueva lee la misma clave, pero el JavaScript ya cargado en una pestaña no se actualiza por publicar Pages. Durante el orden ECS → Pages no hay una pareja intermedia compatible para el invitado. La ventana evita aceptar solicitudes de creación en ese intervalo sin sustituir la autorización por una cabecera de versión ni emitir tokens nuevos.

1. **Antes del push excepcional autorizado.** Confirmar el frontend histórico en ambos dominios, el digest de ECS anterior al contrato y el SHA nuevo que contiene estos cambios. `ba6c32b` es la línea base de código y no contiene la ventana. Fijar `RAIZ_CD_CHECKOUT_WINDOW_SHA` y `RAIZ_CD_TARGET` al SHA nuevo, junto con las guardas normales y `RAIZ_FRONTEND_CD_AUTO=true`. Confirmar que el listener HTTP 80 del ALB interno es el único ingreso a las tareas web, que el target group no permite conexiones directas fuera de esa ruta y que la prioridad 1 está libre. Validar con el rol existente `DescribeTargetGroups`, `DescribeLoadBalancers`, `DescribeListeners`, `DescribeRules` y `DescribeTags`, además de `CreateRule`, etiquetado al crear y `DeleteRule` restringidos al listener y las reglas de la ventana. El código comprueba la topología del ALB y las sondas públicas. La ausencia de un acceso directo por red debe corroborarse en AWS antes de autorizar. [Reglas de listeners de AWS](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/listener-rules.html)
2. **Dentro de CI → CD.** Validar ambos artefactos del mismo SHA, la salud previa, la revisión de Alembic y, si procede, el respaldo. Cerrar con una sola regla temporal de prioridad 1 etiquetada para la corrida. Sus sondas usan JSON inválido y un ID no válido. Los POST de creación de pedidos, Takeaway e intentos de pago reciben 503. Las consultas, el webhook, la conciliación, las devoluciones y los cambios de estado conservan sus rutas. Las solicitudes ya aceptadas antes del cierre se dejan terminar.
3. **Reapertura.** Confirmar digest y revisiones en ECS, health y targets, RQ, API pública y preflight de `X-Seguimiento-Token` desde ambos orígenes. Publicar Pages y cotejar ID, marcador SHA y corrida, HTML, artefacto de pago y cabeceras. Confirmar la revalidación de `/checkout/pago` en ambos dominios antes de eliminar únicamente la regla de la corrida. Verificar la carga del checkout con la misma pestaña recargada antes de reintentar. Si el pedido ya existe, abrir su seguimiento en el mismo navegador y dominio para conservar el token. Si se perdió el almacenamiento, cambiar de dominio o conocer el código de pedido no recupera el secreto. Los clientes registrados conservan su acceso por JWT. [Cabeceras de Cloudflare Pages](https://developers.cloudflare.com/pages/configuration/headers/)
4. **Rollback.** Mantener la regla durante la reversión. Si Pages llegó a publicarse, confirmar primero el ID y contenido anteriores en ambos orígenes. Restaurar ECS al digest y las revisiones previas sobre un esquema compatible. Reabrir solo tras confirmar y comprobar la salud de ambas líneas base. Si la migración, la publicación o la reversión queda incierta, conservar el cierre y registrar la regla para recuperación autorizada. Confirmar el ARN, etiqueta y estado de las dos versiones antes de eliminar la regla o volver a ejecutar el CD. Los despliegues compatibles siguientes omiten la ventana y no necesitan `RAIZ_CD_CHECKOUT_WINDOW_SHA`.

El ensayo del 11/12/2026 aprobó 36 pruebas del CD sin red ni subprocesos externos y 54 pruebas dirigidas de pagos, seguimiento y checkout en SQLite con pasarela simulada. La compilación pública aislada generó la regla de revalidación. Los casos de tarjeta y Yape cubren invitado y cliente registrado, un token inválido o sin JWT y la reutilización del intento pendiente sin repetir el llamado a la pasarela.

El 11/12/2026 la API de GitHub confirmó que la protección de `sprint3/despliegue` está activa y exige `CI required checks`. Las promociones y los selectores históricos siguen deshabilitados.

## Evidencia del criterio 12

La primera publicación coordinada promovió `b433c8ca6e78ff9c512f7ce92e14774d2ff19eeb`. CloudFormation estabilizó web `:7`, worker `:6` y scheduler `:5`. La ejecución verificó Alembic `f1e6c4a9047b` y el despliegue de Pages `fbef650a-e5ad-45db-a6c3-a9ce9b02e4cc` en ambos dominios antes de reabrir checkout. [CI aprobado](https://github.com/Taquiri05/raiz-andina/actions/runs/48943025028) · [Promoción y comprobaciones](https://github.com/Taquiri05/raiz-andina/actions/runs/48944239882)

Un push a `sprint3/despliegue` en modo automático ejecuta el CI del mismo SHA y llama a CD tras `CI required checks`. Este cambio exclusivo de documentación permite verificar el disparo automático. El resultado esperado del plan es conservar los dos componentes publicados, con las etapas de construcción y promoción omitidas. [Historial de pushes de la rama protegida](https://github.com/Taquiri05/raiz-andina/actions/workflows/ci.yml?query=branch%3Asprint3%2Fdespliegue+event%3Apush)
