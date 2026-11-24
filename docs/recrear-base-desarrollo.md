# Recrear la base de desarrollo (`raiz_andina_dev`)

Procedimiento **manual** para dejar la base de desarrollo limpia (sin pedidos ni cuentas de prueba acumulados).
No hay script: borrar una base es una decisión humana y solo la ejecuta quien la desarrolla, con una cuenta
administradora de MySQL. Esta guía es para **desarrollo local**; nunca se usa contra producción.

Consola: PowerShell en Windows. Contraseñas siempre **interactivas** (`-p` sin valor): no se escriben en la línea
de comandos, ni en archivos, ni en el historial.

```powershell
$mysql     = "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe"
$mysqldump = "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe"
```

## 0. Antes de empezar

- Detenga backend, frontend y cualquier script que use la base.
- Cierre las sesiones del navegador de la app (los tokens guardados apuntan a usuarios que dejarán de existir).
- Compruebe que nadie está conectado: `& $mysql -u root -p -e "SHOW PROCESSLIST;"` (solo debe verse su propia conexión).
- Mire qué se perderá: `python scripts\contar_datos_prueba.py` (solo lectura; pedidos por estado, sedes, cuentas, filas por tabla).

## 1. Respaldo (obligatorio antes de borrar)

El respaldo va a `backend\var\respaldos\`, carpeta ignorada por git (`backend/var/`). **Nunca** se commitea ni se pega
en chats o reportes. Sin `--databases`, para que el archivo no lleve `CREATE DATABASE` ni `USE` y no pueda restaurarse
sobre otra base por accidente.

```powershell
New-Item -ItemType Directory -Force backend\var\respaldos | Out-Null
$archivo = "backend\var\respaldos\raiz_andina_dev_$(Get-Date -Format 'yyyyMMdd-HHmm').sql"
& $mysqldump -u root -p --single-transaction --routines --triggers --result-file=$archivo raiz_andina_dev
```

Verifique que no está vacío ni truncado:

```powershell
(Get-Item $archivo).Length                      # > 0 (MB, no bytes sueltos)
Get-Content $archivo -Tail 2                    # debe terminar en: -- Dump completed on <fecha>
(Select-String -Path $archivo -Pattern "CREATE TABLE").Count   # una por tabla (30 al 09/11/2026)
(Select-String -Path $archivo -Pattern "CREATE DATABASE|^USE ").Count   # debe ser 0
```

Si algo no cuadra, **no continúe**. Opcional pero recomendable: restaurar el respaldo en una base temporal
(`raiz_andina_verif`) y comparar conteos por tabla antes de borrar.

## 2. Borrar y recrear

Con la cuenta administradora. El juego de caracteres debe ser el del proyecto:

```powershell
& $mysql -u root -p -e "DROP DATABASE raiz_andina_dev; CREATE DATABASE raiz_andina_dev CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;"
& $mysql -u root -p -e "SHOW CREATE DATABASE raiz_andina_dev;"
```

Los privilegios de la cuenta de la aplicación (`GRANT ... ON raiz_andina_dev.*`) son a nivel de base y **sobreviven** al
`DROP DATABASE`. Verifíquelo: `& $mysql -u root -p -e "SHOW GRANTS FOR 'raiz_andina'@'localhost';"` (si faltara, vuelva a
concederlos con `GRANT ALL PRIVILEGES ON raiz_andina_dev.* TO 'raiz_andina'@'localhost'; FLUSH PRIVILEGES;`).

## 3. Reconstruir el esquema y el seed

Desde `backend\`, con el entorno virtual activo y **sin** `DB_NAME_OVERRIDE`:

```powershell
flask db upgrade            # aplica la cadena completa de migraciones desde cero
flask db current            # debe mostrar la revisión head (f3b8d1e5a470 al 09/11/2026)
python seed.py              # sedes, categorías, productos, mesas, parámetros, cupones y cuentas-semilla
python scripts\contar_datos_prueba.py
```

Esperado al 09/11/2026: 30 tablas, 102 índices, 3 sedes activas, 18 productos, 10 cuentas-semilla, 0 pedidos.
El seed es idempotente: repetirlo no duplica nada.

Verificación de índices con la cuenta administradora:

```powershell
& $mysql -u root -p -e "SELECT COUNT(*) AS indices FROM (SELECT DISTINCT TABLE_NAME, INDEX_NAME FROM information_schema.STATISTICS WHERE TABLE_SCHEMA='raiz_andina_dev') x;"
```

## 4. Después

- Arranque backend y frontend y **regístrese de nuevo** por la interfaz (las cuentas reales no forman parte del seed).
- Las sesiones antiguas del navegador ya no sirven: cierre sesión / limpie el almacenamiento del sitio.
- En desarrollo no hay Redis local: los E2E usan `USE_FAKE_REDIS` y la base separada `raiz_andina_e2e`
  (ver `docs/pruebas-e2e-vigiladas.md`), por lo que la base de desarrollo ya no acumula pedidos de pruebas.
- Para recuperar datos del respaldo (solo si hace falta): restáurelo en una base **temporal**, nunca encima de
  `raiz_andina_dev` sin haberla vaciado: `& $mysql -u root -p raiz_andina_verif -e "source <ruta-del-respaldo>"`.

## Notas

- Si `flask db upgrade` falla a mitad de la cadena: **detenerse**, no inventar un baseline ni cambiar el orden o los
  ids de las migraciones; corregir la causa y repetir desde el paso 2.
- Validar la cadena de migraciones desde cero (base vacía → head) es el primer paso de una futura CI.
- Un `mysqldump` con la cuenta de la aplicación puede dar `Access denied (1045)` si los privilegios no cubren lo que
  pide el volcado; use la cuenta administradora (incidencia menor ya observada, sin modificar contraseñas).
