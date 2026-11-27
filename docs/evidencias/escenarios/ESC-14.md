# ESC-14 · Reservas simultáneas

## Corrida válida del 26/11/2026, 8:25:12 p. m. (Lima)

**CUMPLE en entorno local.** Diez intentos concurrentes para una sola mesa en la misma fecha y hora produjeron una reserva y nueve errores de servicio con código 409 por falta de disponibilidad. Se verificó una sola fila en la franja solicitada.

Se usó el backend del proyecto Docker `raiz-andina-carga`, con MySQL 8.0.46. El script exigió `raiz_andina_e2e` en `GET /api/health` y `SELECT DATABASE()` antes de insertar la sede temporal y su mesa. Los diez hilos invocaron el mismo servicio de reservas que usa la API.

```powershell
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Get-Content -Raw -Encoding UTF8 backend/scripts/verificar_reservas_concurrentes.py |
    docker exec -i -w /app raiz-andina-carga-backend-1 python -B -u -
```

```text
Antes: 31 tablas, 4379 filas, 0 reservas.
Código de salida ESC-14: 0
Guardas HTTP y SQL: raiz_andina_e2e; MySQL 8.0.46.
{'resultados': ['sin_disponibilidad_409', 'sin_disponibilidad_409', 'sin_disponibilidad_409', 'sin_disponibilidad_409', 'sin_disponibilidad_409', 'sin_disponibilidad_409', 'sin_disponibilidad_409', 'sin_disponibilidad_409', 'sin_disponibilidad_409', 'creada'], 'reservas': 1, 'franja_correcta': True}
Limpieza verificada: 0 filas de esta corrida.
OK: ESC-14, una reserva y nueve conflictos 409 de disponibilidad.
Base alterna activa: raiz_andina_e2e (DB_NAME_OVERRIDE).
Después: 31 tablas, 4379 filas, 0 reservas.
Mismos conteos por tabla: True ; mismo contenedor y fecha de inicio: True
```

## Intento previo del 26/11/2026

**PARCIAL en entorno local.**

Se usó una instancia descartable MySQL 8.0.46, con directorio de datos nuevo, puerto de loopback propio y base `raiz_andina_esc14_test`. Se comprobó el nombre de la base y el directorio de esa instancia antes de ejecutar el script original.

Desde la copia aislada de `backend/`, con `DATABASE_URL_CONCURRENCIA` configurada en el proceso para la base descartable.

```powershell
.\venv\Scripts\python.exe -u scripts\verificar_reservas_concurrentes.py
```

El script terminó con código **1** antes de lanzar los diez intentos. La fila de la mesa de prueba carecía de `sede_id`, que el modelo y MySQL exigen. El extracto de salida conserva el error y omite las rutas locales del traceback.

```text
sqlalchemy.exc.IntegrityError: (pymysql.err.IntegrityError) (1048, "Column 'sede_id' cannot be null")
[SQL: INSERT INTO mesa (sede_id, numero, capacidad, tipo_ocasion, activo, estado) VALUES (%(sede_id)s, %(numero)s, %(capacidad)s, %(tipo_ocasion)s, %(activo)s, %(estado)s)]
[parameters: {'sede_id': None, 'numero': 1, 'capacidad': 4, 'tipo_ocasion': 'familiar', 'activo': 1, 'estado': 'LIBRE'}]
```

La corrida no llegó a medir reservas cruzadas. La instancia temporal se apagó y su almacenamiento se eliminó. Quedaron **0 filas** de esta prueba.
