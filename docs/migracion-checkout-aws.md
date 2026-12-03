# Migración controlada del checkout en AWS

## Evidencia local

La revisión `f1e6c4a9047b` parte de `d4a9c1e7b3f2`. Añade `checkout_clave` y `checkout_huella` como `VARCHAR(64) NULL` en `pedidos`, con el índice único `uq_pedidos_checkout_clave`. No actualiza los pedidos anteriores. MySQL admite múltiples `NULL` en el índice único.

En MySQL **8.0.46** desechable, la guarda de `GET /api/health` y `SELECT DATABASE()` confirmó `raiz_andina_e2e` antes de escribir. Se ejecutó la cadena desde cero hasta `d4a9c1e7b3f2` y se sembraron datos sintéticos con el código anterior. Se verificó el ciclo de subida, bajada y segunda subida. En las tres etapas se conservaron los recuentos y las huellas SHA-256 de todas las filas y columnas previas. Se inspeccionó el índice, los pedidos antiguos conservaban ambas columnas nuevas en `NULL` y MySQL rechazó una clave de checkout repetida con el error 1062 en una transacción revertida.

| Registros de prueba | Antes y después |
| --- | ---: |
| Pedidos de invitado y cliente registrado | 2 |
| Pagos pendiente y confirmado | 2 |
| Usuarios | 1 |
| Productos | 18 |
| Insumos y movimientos de inventario | 1 y 1 |
| Detalles e historial de pedidos | 2 y 2 |
| Total en 30 tablas de aplicación | 53 |

Regresión local dirigida: **225 pytest** con Flask-SocketIO 5.6.1, incluida arquitectura, y **191 Jest**. El ensayo no utilizó RDS. Repetir el preflight de esquema y el ciclo sobre MySQL 8.4 con una copia aislada autorizada antes de aplicar la revisión al RDS publicado.

## Preparación y respaldo

1. Mantener `RAIZ_CD_ENABLED` y `RAIZ_CD_AUTO` desactivadas. Registrar el SHA aprobado por **CI required checks**, el digest publicado, las revisiones ECS de web, worker y scheduler y el ID publicado en Pages. Confirmar que no hay publicaciones concurrentes.
2. Reservar una ventana sin escrituras de pedidos y pagos. Coordinar la pausa de clientes, escrituras externas y trabajos que cambien datos y el tratamiento de webhooks y pagos pendientes durante la ventana. Registrar recuentos y totales de control. Confirmar por TLS el esquema `raiz_andina`, la revisión `d4a9c1e7b3f2` y la ausencia del índice y de las dos columnas nuevas. Detenerse ante cualquier discrepancia.
3. Con autorización de producción, verificar el último punto restaurable de RDS y crear un snapshot manual. Esperar `available` y registrar el identificador, el cifrado, las horas UTC y la revisión capturada. [Snapshot manual](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_CreateSnapshot.html) · [Recuperación a un punto en el tiempo](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_PIT.html)
4. Preparar una publicación puntual. El [CD automático](../.github/scripts/publicar_automatico.py) bloquea cambios de migraciones. El [workflow de la imagen candidata](../.github/workflows/ecr-candidata.yml) filtra rutas y el [promotor controlado](../.github/scripts/promover_backend_controlado.py) fija un SHA y un digest anteriores y rechaza diferencias de esquema. La próxima etapa debe adaptar puntualmente esos controles bajo autorización separada. La validación debe fijar el SHA aprobado, el digest nuevo y la revisión esperada de RDS antes de promover. Conservar la guarda de migraciones del flujo automático.

## Publicación

1. Construir el objetivo Docker `aws` para `linux/arm64` desde el SHA aprobado. Publicar en `raiz-andina/backend`, verificar la correspondencia SHA/digest y exigir cero hallazgos altos y críticos en ECR. Preparar también el artefacto del frontend del mismo SHA con la configuración vigente de Sandbox y su checksum.
2. En la ventana, ejecutar una sola tarea ECS de migración con ese digest, la definición y red privadas existentes y las referencias SSM en `us-east-2`. `python -m scripts.migrar_aws` comprueba destino, usuario de migración, TLS, claves foráneas y bloqueo consultivo. Registrar el ARN y exigir estado `STOPPED`, `exitCode=0`, revisión `f1e6c4a9047b`, columnas anulables, índice y conservación de los controles de datos. [Procedimiento ECS](despliegue.md#6-integración-y-despliegue-manual)
3. Publicar el frontend por Direct Upload mediante Wrangler y luego el backend con la sesión sin escrituras. El frontend nuevo envía el token de seguimiento en los pagos de invitado y el backend nuevo lo exige. Confirmar que el SHA correcto se sirve desde ambos orígenes de Pages antes de reabrir el checkout.
4. Reutilizar la configuración ECS vigente y registrar las revisiones con la imagen por digest. Ejecutar la sonda Fargate previa y confirmar su detención. En `raiz-andina-pc4-services`, exigir que el change set modifique solo `TaskDefinition` de web, worker y scheduler sin reemplazos. Tras estabilizar ECS, ejecutar la sonda independiente posterior y verificar el heartbeat y la actividad de las revisiones nuevas, readiness, catálogo, CORS y WebSocket. En una prueba autorizada con Sandbox, verificar recuperación de pago pendiente y descarga autorizada del comprobante. Retirar las guardas puntuales del SHA antes de dar por cerrada la publicación. [Controles de CI/CD](cicd-controlado.md)

## Reversión y recuperación

- Si falla la migración, detener la publicación. MySQL puede haber confirmado una sentencia DDL anterior al fallo. Comparar `alembic_version`, las columnas y el índice y revisar los logs antes de reintentar. Una reparación del esquema parcial requiere revisión y autorización separadas. [DDL de MySQL 8.4](https://dev.mysql.com/doc/refman/8.4/en/innodb-online-ddl-operations.html)
- Si falla la publicación, mantener la ventana y restaurar primero las revisiones anteriores de ECS mediante CloudFormation y después el ID anterior de Pages. Conservar el esquema ampliado. El `downgrade` elimina las marcas de idempotencia de los pedidos nuevos. Verificar los servicios y ambos orígenes y conciliar pagos pendientes antes de reanudar escrituras.
- Ante pérdida o corrupción, restaurar el snapshot o el punto acordado **en una instancia privada separada**, con autorización. Validar revisión, recuentos, relaciones, montos y permisos en esa instancia. Conciliar pedidos y pagos posteriores al respaldo mediante las referencias del proveedor sin volver a cobrar. Autorizar el cambio de destino solo tras validar la recuperación. [Restauración de un snapshot](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_RestoreFromSnapshot.html)
