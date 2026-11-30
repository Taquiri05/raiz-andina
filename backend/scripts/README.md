# Verificaciones manuales de concurrencia

## ESC-14: reservas simultáneas

SQLite ignora `SELECT ... FOR UPDATE`. El script se ejecuta dentro del backend
del proyecto Docker `raiz-andina-carga` y exige MySQL 8 con `raiz_andina_e2e`
en `GET /api/health` y `SELECT DATABASE()`. Crea una sede temporal con una
única mesa y elimina solo sus propias filas al finalizar.

En PowerShell, desde la raíz del repositorio.

```powershell
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Get-Content -Raw -Encoding UTF8 backend/scripts/verificar_reservas_concurrentes.py |
    docker exec -i -w /app raiz-andina-carga-backend-1 python -B -u -
```

El resultado esperado de los diez intentos concurrentes es una reserva creada
en la franja solicitada y nueve conflictos `409` por falta de disponibilidad.

MySQL 8 no ofrece una restricción declarativa de exclusión de intervalos. Un
índice único por `(mesa_id, fecha, hora)` solo bloquearía horas idénticas y no
el solape entre, por ejemplo, 19:00 y 20:00 con bloques de dos horas; por eso no
es una defensa correcta. La aplicación bloquea la fila de `mesa` y las reservas
de esa mesa/fecha en una misma transacción. Si se necesitara defender también
inserciones que no pasan por el servicio, la alternativa es normalizar cada
reserva en bloques de 30 minutos (`reserva_bloques`) y aplicar un único sobre
`(mesa_id, fecha, hora_bloque)`.

## ESC-22: dos mozos abren la misma mesa

Veinte mozos de una sede tocan "Abrir cuenta" sobre la misma mesa libre al mismo tiempo.
Debe crearse exactamente una cuenta `ABIERTA` y los otros 19 intentos reciben 409
(bloqueo `SELECT ... FOR UPDATE` sobre `mesa` + índice único funcional
`uq_cuenta_abierta_por_mesa`). SQLite ignora `FOR UPDATE`, así que se comprueba en MySQL 8.

Sin variables, el script usa `DATABASE_URL_DEV`: inserta su propia sede, mesa y mozos
(`concurrencia`) y los elimina al terminar; no recrea ninguna tabla y no deja auditoría.
Con `DATABASE_URL_CONCURRENCIA` (BD terminada en `_test`, con permiso CREATE DATABASE) recrea esa BD aislada.

```powershell
$env:PYTHONPATH = "."
.\venv\Scripts\python.exe scripts\verificar_cuentas_concurrentes.py 20
```

Resultado esperado: `creadas=1 conflictos_409=19`, `cuentas_abiertas_en_bd=1`,
`estado_mesa=OCUPADA`, p95 del conflicto ≤ 1.5 s y la línea `ESC-22: CUMPLIDO`.

## ESC-13 aplicado a Fidelización: eventos duplicados

Lanza N eventos simultáneos de "pedido entregado" del mismo pedido y luego N de reembolso.
Debe quedar un solo movimiento `GANADO`, un solo `REVERTIDO` y el saldo coherente, sin errores
(`UNIQUE(pedido_id, tipo)` + bloqueo de la cuenta). Usa `DATABASE_URL_DEV` con filas propias que elimina al terminar.

```powershell
$env:PYTHONPATH = "."
.\venv\Scripts\python.exe scripts\verificar_puntos_concurrentes.py 10
```

## Lista de espera (HU-38): bloqueos de sede y entradas

`verificar_lista_espera_concurrente.py` corre contra el MySQL de **desarrollo** (pytest usa SQLite, que ignora
`FOR UPDATE`). Usa la sede fija `E2E Sede Concurrencia Lista Espera (no usar)` (la crea si falta, la reactiva si
existe y la deja desactivada), con mesas, reservas y entradas propias que limpia al terminar. Se niega a correr con
`FLASK_ENV=production`. Seis escenarios × 20 repeticiones con barrera de hilos y una sesión por hilo; termina con
código distinto de 0 si alguno falla: una mesa liberada y dos procesamientos (una sola avisada, la primera en FIFO),
dos mesas y tres entradas (dos avisadas), inscripciones simultáneas de la misma identidad (sin pasar duplicado ni
límite), inscripción concurrente con la liberación (no se pierde), franjas distintas del mismo día (se avisan las dos)
y reservar la persona avisada a la vez que un procesamiento (sin deadlock).

```powershell
$env:PYTHONPATH = "."
.\venv\Scripts\python.exe -u scripts\verificar_lista_espera_concurrente.py
# REPETICIONES=2 para una prueba rápida
```

## Reembolso (HU-30, HU-24): bloqueos pago → pedido

`verificar_reembolso_concurrente.py` corre contra el MySQL de **desarrollo** (pytest usa SQLite, que ignora
`FOR UPDATE`). Usa la sede fija `E2E Sede Reembolso (no usar)` (la crea si falta, la reactiva si existe y la deja
desactivada) y reutiliza una categoría, un producto, un insumo con receta, un cliente (`reembolso.concurrente@example.com`,
que queda inactivo) y un cupón de catálogo de nombre fijo. Los pedidos, pagos `dev-…`, cupones usados, movimientos de
stock y auditorías que crea se borran al terminar. La pasarela es simulada (no llama a Mercado Pago). Se niega a correr
con `FLASK_ENV=production`. Tres escenarios × 20 repeticiones con barrera de hilos y una sesión por hilo; termina con
código distinto de 0 si alguno falla: dos reembolsos del administrador del mismo pago, reembolso del administrador
contra la cancelación del cliente, y pasarela lenta con una segunda petición y un cambio de estado esperando.

```powershell
$env:PYTHONPATH = "."
.\venv\Scripts\python.exe -u scripts\verificar_reembolso_concurrente.py
# REPETICIONES=2 para una prueba rápida
```

## Pago tardío (V18): expiración, aprobación, reintento y PATCH

`verificar_pago_tardio_concurrente.py` corre contra el MySQL de **desarrollo** (pytest usa SQLite, que ignora
`FOR UPDATE`). Reutiliza la sede fija `E2E Sede Reembolso (no usar)` y los datos fijos del script de reembolso (categoría,
producto, insumo con receta, cliente inactivo y cupón de catálogo inactivo); no crea sedes nuevas y la deja desactivada.
Borra los pedidos, pagos `dev-…` y auditorías que crea. La pasarela de reembolso y la de anulación son simuladas. Solo
opera sobre sus propios pedidos (no ejecuta el job completo de expiración). Se niega a correr con `FLASK_ENV=production`.
Cinco escenarios × 20 repeticiones con barrera de hilos y una sesión por hilo; termina con código distinto de 0 si alguno
falla: expiración contra aprobación simultáneas, aprobación tardía duplicada (webhook ×2 + conciliación), aprobación tardía
con pasarela lenta y el job a la vez, `PATCH` de cancelar contra reembolso del administrador contra cancelación del cliente y (V18c) dos devoluciones manuales del administrador contra la cancelación del cliente y el avance de cocina a EN_PREPARACION sobre un pedido RECIBIDO con PagoEfectivo (una sola devolución; stock y cupón revertidos a lo sumo una vez; sin `pago_reembolsado`).

```powershell
$env:PYTHONPATH = "."
.\venv\Scripts\python.exe -u scripts\verificar_pago_tardio_concurrente.py
# REPETICIONES=2 para una prueba rápida
```

## Menú incremento (Paso 26): calificaciones, recomendado y favoritos

`verificar_menu_concurrente.py` corre contra el MySQL de **desarrollo** (pytest usa SQLite, que no reproduce las carreras
reales de MySQL). Reutiliza la sede fija `E2E Sede Reembolso (no usar)` (la reactiva y la deja DESACTIVADA; no crea sedes
nuevas) y crea una sola vez dos productos fijos, el cliente `menu.concurrente@example.com` y UN pedido ENTREGADO de ese
cliente que se reutiliza (no acumula pedidos). Al terminar borra las filas que crea (calificaciones, favoritos,
recomendados) y deja el cliente **DESACTIVADO**, nunca borrado (tiene calificaciones y la FK es RESTRICT). Se niega a
correr con `FLASK_ENV=production`. Tres escenarios × 20 repeticiones con barrera de hilos y una sesión por hilo; termina
con código distinto de 0 si alguno falla: dos calificaciones simultáneas del mismo usuario y producto (una fila), dos
recomendados simultáneos de la misma sede y día (una fila, gana uno) y favoritos `PUT`/`DELETE` simultáneos del mismo par
(estado coherente, sin duplicados). Sin 500 ni interbloqueos sin recuperar.

```powershell
$env:PYTHONPATH = "."
.\venv\Scripts\python.exe -u scripts\verificar_menu_concurrente.py
# REPETICIONES=2 para una prueba rápida
```


## Higiene de datos de prueba: bases, conteo y reinicio de la base E2E

Tres bases locales (`raiz_andina_dev`, `raiz_andina_e2e`, `raiz_andina_verif`); ver `.kiro/specs/architecture.md`.

* **`contar_datos_prueba.py`** (solo lectura; sesión `READ ONLY`, solo `SELECT`): base conectada, pedidos por estado, sedes
  (total/activas/inactivas), cuentas (semilla / e2e / otras) y filas por tabla. No imprime credenciales. Respeta `DB_NAME_OVERRIDE`.

  ```powershell
  .\venv\Scripts\python.exe scripts\contar_datos_prueba.py
  $env:DB_NAME_OVERRIDE = "raiz_andina_e2e"; .\venv\Scripts\python.exe scripts\contar_datos_prueba.py; Remove-Item Env:DB_NAME_OVERRIDE
  ```

* **`reiniciar_base_e2e.py`**: deja `raiz_andina_e2e` sin tablas previas, migrada hasta `head` y con el seed. Solo toca esa
  base: fija él mismo `DB_NAME_OVERRIDE=raiz_andina_e2e`, se niega con `FLASK_ENV=production` o con un host de MySQL no local,
  verifica HTTP 200 y la base exacta en `/api/health`, confirma la cuenta efectiva y sus permisos exclusivos y conserva `SELECT DATABASE()` antes de cada `DROP TABLE`. El modo `--verificar` solo ejecuta lecturas. Si `partial_revokes` está desactivado, el permiso de esquema debe escapar los guiones bajos para evitar coincidencias por patrón. [Reglas de MySQL para comodines y revocaciones](https://dev.mysql.com/doc/refman/8.0/en/partial-revokes.html)
* **`monitorear_rq.py`**: diagnóstico privado de la cola, trabajos fallidos, reintentos, heartbeat del scheduler y workers registrados. Usa el cliente Redis TLS del worker en producción y emite solo conteos.
* ESC-14 usa `raiz_andina_e2e` dentro del backend Docker de carga. Para los otros scripts de concurrencia, consulte el entorno especificado en cada sección.
* La base de desarrollo se recrea a mano: `docs/recrear-base-desarrollo.md`.


## Primer arranque en un clon limpio

La configuración ya no trae contraseñas ni claves por defecto: sin las variables obligatorias la aplicación no arranca
(`development` exige `DATABASE_URL_DEV`; `production` exige `DATABASE_URL`, `SECRET_KEY` y `JWT_SECRET_KEY`; `testing` no exige nada).
En PowerShell, desde la raíz del repositorio:

```powershell
# 1. Variables locales (los archivos .env están ignorados por git; reemplaza TODOS los marcadores <...>)
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env
notepad backend\.env
notepad frontend\.env

# 2. Bases de datos (una cuenta administradora de MySQL; contraseña interactiva, sin escribirla en la línea)
mysql -u <USUARIO_ADMIN> -p -e "CREATE DATABASE raiz_andina_dev CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci; CREATE DATABASE raiz_andina_e2e CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;"
# (el GRANT para la cuenta de la aplicación está en docs/recrear-base-desarrollo.md)

# 3. Backend: dependencias, migraciones y datos de ejemplo
cd backend
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\flask.exe db upgrade
.\venv\Scripts\python.exe seed.py

# 4. Frontend
cd ..\frontend
npm install
```

* Solo para los E2E con Mercado Pago (`@mp`): copia `frontend\.env.example` a `frontend\.env.local` y pega tu Public Key de
  **prueba** en `MP_PUBLIC_KEY_TEST`. Sin ella esos specs se omiten con un aviso; el resto de la suite no la necesita.
* Si arrancas y ves «Falta la variable de entorno obligatoria…», define la variable que nombra el mensaje en `backend\.env`.

## guardar_secretos_ssm.ps1

Guarda como `SecureString` en SSM las credenciales de prueba de Mercado Pago y las de Cloudinary, pidiéndolas sin mostrarlas. `-Verificar` solo consulta qué parámetros existen. Escribir en AWS requiere autorización. Uso y permisos en [integraciones](../../docs/integraciones.md#3-secretos-en-ssm).

## Prueba local de pagos en el sandbox de Mercado Pago

`iniciar_prueba_pagos.ps1` levanta backend y frontend contra `raiz_andina_e2e` (se detiene si `/api/health` no la confirma) y `-Detener` los termina. `verificar_sandbox_mp.py` es de solo lectura: `previo` revisa pasarela, catálogo y token; `pago [CODIGO]` comprueba que el pago existe en Mercado Pago, no es `dev-` y tiene `live_mode` en falso. Ninguno muestra credenciales.

```powershell
& '.\backend\scripts\iniciar_prueba_pagos.ps1'
& '.\backend\venv\Scripts\python.exe' '.\backend\scripts\verificar_sandbox_mp.py' previo
& '.\backend\venv\Scripts\python.exe' '.\backend\scripts\verificar_sandbox_mp.py' pago
& '.\backend\scripts\iniciar_prueba_pagos.ps1' -Detener
```

## Rotación y despliegue sin CodeBuild

`verificar_cloudinary.py` (solo lectura) inventaría las imágenes y comprueba que ninguna se pierda al rotar la clave. `construir_imagen_aws.ps1` construye la imagen ARM64 desde el commit actual y solo publica con `-Publicar`. `preparar_despliegue_ecs.py` genera revisiones y plantilla sin escribir en AWS. Orden y autorizaciones en el [plan de despliegue](../../docs/despliegue-sandbox.md).

## probar_subida_aws.py

Prueba funcional contra la API desplegada: pide credenciales de administrador sin mostrarlas, agrega una portada de prueba tras escribir `SUBIR`, la retira de la sede y comprueba que las imágenes publicadas no cambien. La imagen de prueba permanece en Cloudinary. Escribe en RDS y Cloudinary: requiere autorización.

## activar_mp_sandbox.ps1

Pide la Public Key y, sin mostrarlo, el Access Token de prueba; exige un pago de comprobación `approved` con `live_mode` en falso; solo entonces guarda el token en SSM para web y worker y compila el frontend fuera del repositorio. No redespliega ni publica. Rechaza el prefijo `TEST-` salvo con `-PermitirPrefijoTest`, para credenciales nuevas que lo usen. Escribe en AWS: requiere autorización.
