# PC3 · Compatibilidad de migraciones y adaptación del CD

## Migración c9d4e1f7a6b2

El inventario local de PC3 registra un fallo MySQL 1832 y una reanudación sobre `f6c8d2e4a901` con las tablas de aplicación vacías. El script de contingencia copiaba el directorio de migraciones y reemplazaba en memoria de trabajo el `upgrade` para separar la FK del cambio de nulabilidad. El último intento llegó a `d4a9c1e7b3f2` con 31 tablas. Las tareas aisladas web, worker y scheduler terminaron con código 0. Este inventario registró el clúster activo con cero servicios ECS y sin endpoint público.

La revisión versionada ahora rellena `sede_id`, comprueba los nulos y aplica `NOT NULL` antes de crear la FK. Si encuentra la FK esperada sobre una columna todavía nullable, la retira para ese cambio y la restaura con los controles referenciales activos. Comprueba los índices ya creados para reanudar una ejecución parcial y mantiene el UNIQUE anterior hasta que existe el nuevo. El downgrade retira las restricciones y columnas sin un cambio de nulabilidad intermedio. Alembic conserva el identificador y las bases que ya aplicaron la revisión siguen en su versión. El SQL offline corresponde al esquema previo limpio. Para recuperar DDL parcial usar ejecución online y revisar primero el esquema y la revisión registrados.

## Cambios requeridos en GitHub Actions

| Flujo | Estado y adaptación |
| --- | --- |
| `.github/workflows/ci.yml` | `ci-ok` agrupa auditorías, backend, frontend y E2E. Ambos servicios MySQL de E2E usan 8.0. Mantener la compatibilidad 8.0 y añadir una comprobación de migraciones aislada con 8.4 como puerta de promoción. El CD debe comprobar `ci-ok` para el mismo SHA seleccionado. |
| `.github/workflows/cd.yml` | El workflow manual aún usa Azure OIDC y ACR, arranca el job de migración sin esperar su resultado y actualiza web y worker. Reemplazarlo por un CD manual con aprobación por entorno, rol AWS federado con GitHub OIDC y concurrencia por entorno. |
| CodeBuild → ECR | Iniciar CodeBuild con el SHA aprobado, esperar `SUCCEEDED` del build exacto y comprobar `resolvedSourceVersion`. Usar contexto `backend`, objetivo `produccion` y `linux/arm64`. Reproducir el bundle CA de RDS de PC3 con una fuente oficial, hash esperado y ruta coherente con `MYSQL_SSL_CA`. Publicar una etiqueta por SHA y resolver su digest en ECR. Gate de escaneo sobre ese digest con política aprobada. |
| ECR → ECS Fargate | Usar región `us-east-2` y preservar los roles, secretos, comandos, red privada y plataforma ARM64 de las cuatro familias de PC3. Registrar revisiones con el digest. Ejecutar la tarea puntual Alembic con el rol de migración, esperar `STOPPED` para su ARN exacto y exigir código 0 antes de promover web, worker y scheduler. Comprobar la existencia y estabilidad de los servicios, la revisión efectiva, el heartbeat del scheduler y el endpoint de salud una vez habilitado. |

El inventario usado acredita familias y tareas puntuales de PC3. La existencia de un proyecto CodeBuild operativo y los servicios ECS disponibles para promoción requieren comprobación antes de activar el workflow. Las credenciales de aplicación se mantienen en AWS y el repositorio no necesita copias. [CodeBuild BatchGetBuilds](https://docs.aws.amazon.com/codebuild/latest/APIReference/API_BatchGetBuilds.html) · [ECS RunTask](https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_RunTask.html)

## CVE-2026-91094

El informe ECR de PC3 terminó en `COMPLETE` y registró un hallazgo `MEDIUM`. Debian atribuye el CVE a `dpkg`, en el desempaquetado de paquetes **fuente** de formato quilt. Trixie figura vulnerable y sin versión corregida publicada. Debian lista `1.23.12` para ramas posteriores. El Dockerfile instala paquetes binarios APT desde repositorios Debian y los procesos de ejecución no usan el desempaquetado de paquetes fuente Debian. La exposición directa de esos procesos se considera baja según ese uso. El hallazgo queda abierto hasta disponer de corrección compatible o cambiar la base en una revisión aprobada. [Debian Security Tracker](https://security-tracker.debian.org/tracker/CVE-2026-91094)

## Verificación dirigida

- **MySQL 8.4.13**. Reanudación desde la columna nullable y FK de mesa que dejó PC3. Con datos ficticios comprobó el backfill de ambas tablas, las FK activas, el índice único compuesto, la repetición del upgrade, el downgrade y el avance hasta `d4a9c1e7b3f2`.
- **MySQL 8.0.46**. Los mismos controles desde el estado anterior limpio de la revisión y con filas ficticias.
- **SQL offline**. En ambos escenarios se comprobó que el SQL generado aplica `NOT NULL` antes de crear ambas FK.

Los ensayos usaron contenedores sin puertos publicados, datos temporales en memoria y el directorio de migraciones montado en solo lectura. El primer intento se detuvo en la comprobación de arranque del contenedor sin ejecutar migraciones. Los dos ensayos definitivos usaron una consulta autenticada de disponibilidad. No se ejecutaron suites completas ni se accedió a RDS.

## Implementación local del CD AWS

El workflow de Azure se reemplazó por un CD manual AWS. Las variables de GitHub, el proyecto CodeBuild y los servicios ECS requeridos se enumeran en la [guía de despliegue](../../../despliegue.md#6-cicd-migración-y-reversión). Pasaron las verificaciones de sintaxis y los escenarios simulados de promoción, bloqueo por CI de imagen, fallo de migración y ausencia de servicios. La guarda de Alembic aprobó sus comprobaciones simuladas de destino, TLS, bloqueo y revisión final. Quedan pendientes el build en CodeBuild y la primera ejecución autorizada contra AWS.
