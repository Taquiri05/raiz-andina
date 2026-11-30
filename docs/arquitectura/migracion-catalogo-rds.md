# Traslado selectivo del catálogo a RDS MySQL 8.4

El [script](../../backend/scripts/transferir_catalogo_demo.py) extrae únicamente las columnas autorizadas de `raiz_andina_dev` y prepara su carga en `raiz_andina` de RDS en `us-east-2`. Mantiene IDs, importes, cantidades, horarios de Lima y referencias públicas a imágenes. Registrar conteos y SHA-256. El paquete JSON es privado y debe permanecer fuera del repositorio.

## Alcance y orden

| Orden | Tablas | Dependencias y decisiones |
| --- | --- | --- |
| 1 | `sedes` | Raíz de la estructura. Se conservan dirección comercial y horarios. El teléfono se deja sin importar para evitar copiar contactos no revisados. |
| 2 | `categorias`, `productos` | Categoría global o de su sede. Producto exige categoría y sede. Se conservan precio, disponibilidad y referencias públicas de Cloudinary. Los agregados de calificación se inicializan en cero. |
| 3 | `mesa`, `sede_portadas`, `insumos` | Dependen de sede. Mesas en estado `LIBRE`. Portadas conservan orden, URL y `public_id`. Se conservan unidades, clasificación y stock de apertura, excluyendo movimientos. |
| 4 | `recetas`, `producto_etiquetas`, `recomendaciones_dia` | Receta vincula producto e insumo de la misma sede. Etiquetas dependen de producto. Recomendación depende de producto y sede. Se conserva su fecha, por lo que para el día de la demo puede requerir una fecha nueva en RDS. |
| 5 | `parametros`, `catalogo_cupones` | Solo se exportan parámetros numéricos conocidos, globales o por sede. Se conserva el catálogo de recompensas, excluyendo cupones emitidos. |

Quedan excluidos usuarios, hashes de contraseñas, sesiones, tokens de recuperación y seguimiento, reservas y lista de espera, pedidos, cuentas de mesa, pagos y webhooks, auditoría, inventario histórico, puntos, favoritos y calificaciones personales. También se excluyen cuentas y privilegios MySQL, archivos `.env`, claves de proveedores, Redis/Valkey y credenciales Cloudinary. Antes de aprobar el paquete, revisar los campos libres de nombres, descripciones y direcciones por información privada. El script no descarga, sube ni borra imágenes. Si una URL no es una entrega pública Cloudinary HTTPS admitida, se detiene sin imprimirla.

## Diagnóstico antes de reintentar

Si la conexión devuelve 1045, el servidor rechazó la autenticación antes de leer el catálogo.
Verificar desde la sesión administrativa local que la cuenta se creó **en la misma instancia**
que escucha en TCP 3306 y que su combinación usuario/host admite el acceso desde el bucle local.
Consultar solo el host, el plugin, los indicadores de bloqueo y expiración y el requisito TLS.
Revisar también las cuentas anónimas locales que puedan afectar la selección de cuenta.
No consultar hashes ni copiar contraseñas a los registros.
Si la autenticación funciona, el exportador distingue por separado el acceso al esquema (1044),
la ausencia de esquema (1049) y los controles posteriores de revisión y de permisos. [Diagnóstico MySQL](https://dev.mysql.com/doc/refman/8.0/en/problems-connecting.html)

## Ejecución

1. Usar una cuenta local existente dedicada a lectura, con `SELECT` sobre las 11 tablas y `alembic_version`. Ejecutar la exportación en la máquina que aloja `raiz_andina_dev`. El script comprueba esquema y revisión mediante la conexión y lee una instantánea InnoDB de solo lectura. Si el origen está en otra revisión, revisar primero la correspondencia de columnas y preparar una copia de trabajo autorizada.
2. Guardar el paquete en un directorio privado fuera del repositorio, no sincronizado. Revisar el catálogo y sus textos sin compartir el paquete ni el contenido por chat. Validar la integridad con el SHA-256 emitido por la exportación. Un revisor autorizado debe registrar el hash aprobado por separado.
3. **Tras aprobación de la importación**, usar un equipo autorizado con acceso privado a RDS y el endpoint exacto del inventario AWS. Verificar la identidad RDS con el bundle CA regional y contar con un punto de recuperación. Aplicar previamente las migraciones Alembic por su flujo independiente, con actividad de escritura detenida en el destino. El script exige MySQL 8.4, TLS, esquema `raiz_andina`, Alembic `d4a9c1e7b3f2`, SQL estricto e InnoDB. La cuenta de carga necesita `SELECT` e `INSERT` limitados a las tablas seleccionadas, más `SELECT` sobre `alembic_version`. La autenticación se establece en RDS, independientemente de las cuentas del origen. [RDS y verificación de identidad](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_ConnectToInstanceSSL.CLI.html) · [Autenticación MySQL 8.4](https://dev.mysql.com/doc/refman/8.4/en/native-pluggable-authentication.html)
4. La carga exige que las tablas seleccionadas estén vacías y conserva las comprobaciones FK. Inserta filas en orden, compara conteos y verifica la lectura exacta antes del único commit. Ante fallo revierte la transacción. Una ejecución repetida en un destino poblado se detiene. Revisar los conflictos de collation, índices únicos, ENUM, fechas cero y tipos antes de corregir datos. Resoluciones sobre una copia, con revisión y hash nuevo. Se preservan `DECIMAL` como cadenas exactas y `DATETIME` sin cambio de zona.
5. Tras confirmar la carga, comprobar carta por sede, categorías, precios, recetas, mesas libres y entrega de imágenes públicas. Crear cuentas y datos operativos de demostración nuevos, por un procedimiento autorizado independiente. Ajustar el rol de la cuenta de carga según la política del entorno.

Desde la raíz del repositorio, usando Python del entorno backend que ya tiene PyMySQL. El lanzador PowerShell oculta la captura y transmite los bytes UTF-8 exactos al exportador por entrada estándar. La contraseña no se añade a argumentos, al entorno ni a archivos. El último comando queda comentado hasta la aprobación.

```powershell
$python = '.\backend\venv\Scripts\python.exe'
$script = '.\backend\scripts\transferir_catalogo_demo.py'
$directorioPrivado = Read-Host 'Ruta absoluta al directorio privado ya existente'
$paquete = Join-Path $directorioPrivado 'catalogo-raiz-andina.json'
$lector = Read-Host 'Usuario local dedicado de solo lectura'
& '.\backend\scripts\exportar_catalogo_demo.ps1' -Archivo $paquete -Usuario $lector -Python $python
if ($LASTEXITCODE -ne 0) { throw 'Falló la exportación' }

$shaAprobado = Read-Host 'SHA-256 registrado al aprobar el paquete'
& $python $script validar $paquete --sha256 $shaAprobado
if ($LASTEXITCODE -ne 0) { throw 'El paquete no pasó la validación' }

# En el equipo con acceso privado a RDS y tras la aprobación de importación
# $rds = Read-Host 'Endpoint exacto de RDS verificado en el inventario'
# $ca = Read-Host 'Ruta al bundle CA oficial de RDS'
# $cuentaCarga = Read-Host 'Usuario RDS dedicado de carga'
# & $python $script importar $paquete --host $rds --ca $ca --usuario $cuentaCarga --sha256 $shaAprobado --aplicar
```

Si el entorno backend activo es un venv anidado, ajustar `$python` a su ejecutable. [Versiones MySQL en RDS](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/MySQL.Concepts.VersionMgmt.html)
