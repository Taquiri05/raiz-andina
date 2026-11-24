# Auditoría transversal — Paso 16

`registrar_auditoria(usuario_id, sede_id, accion, entidad, entidad_id=None,
datos_antes=None, datos_despues=None)` es el punto de integración para los
módulos siguientes. Pasar el identificador del actor autenticado desde la
ruta al servicio; nunca tomarlo del cuerpo HTTP. El motor comprueba en BD
que su rol sea ADMIN_SEDE o SUPER_ADMIN.

Capturar los datos anteriores antes de modificar el modelo y llamar después
del commit de negocio. La auditoría usa una sesión independiente; un error
se registra sin revertir ni interrumpir el negocio. Esta política best effort
puede perder registros cuando la BD falla: no es una garantía de escritura
atómica de negocio y auditoría. No existe reintento persistente en este paso.

Extender la lista de campos permitidos `CAMPOS` al integrar nuevas entidades.
No pasar cuerpos HTTP completos, contraseñas, hashes, tokens ni datos de
tarjeta. Las categorías y parámetros globales llevan sede nula; los demás
registros usan la sede del recurso afectado. Las entregas guardan únicamente
el estado y la fecha de entrega. LOGIN se emite tras validar credenciales,
cuenta activa y generar tokens, sin guardar los tokens.

Reembolsos: integrar REEMBOLSAR en el Paso 21, después de confirmar la
operación. El TODO está en `app/services/pago_service.py`.

La consulta es `GET /api/admin/auditoria`, exclusiva de SUPER_ADMIN. Filtros:
`usuario_id`, `sede_id`, `entidad`, `fecha_desde`, `fecha_hasta` (fechas
YYYY-MM-DD inclusivas). Paginación: `page` desde 1, `per_page` de 1 a 100
(20 por defecto). Respuesta: `items`, `total`, `page`, `per_page`, `pages`.
Orden: fecha descendente, desempate por ID descendente. No hay rutas ni
servicios de actualización o eliminación de auditoría.

La migración conserva el intento previo. `id` es BIGINT UNSIGNED en MySQL
y `entidad_id` es INT UNSIGNED. Las FK usuario_id/sede_id conservan INT con
signo porque las PK existentes de usuarios/sedes tienen ese tipo; MySQL
exige compatibilidad. Convertirlas a UNSIGNED exige una migración coordinada
de sus tablas y de todas las FK existentes, fuera del retrofit de este paso.

Revisión de escrituras fuera del alcance: `PUT /api/admin/configuracion`,
gestión de mesas y cambios administrativos de reservas requieren un retrofit
posterior si se aplica RN-16 a todo el legado. No se ampliaron esos módulos.
Se cubren ambas rutas existentes de entrega (`pedidos` y `takeaway`) y todas
las variantes de edición de productos, cuentas y sedes, además del DELETE
de categorías contemplado por el alcance de la Parte A.
