# ESC-15 · Consumo simultáneo de stock

**26/11/2026 · CUMPLE en entorno local la igualdad entre stock y movimientos.**

Se ejecutó el script original sobre MySQL 8.0.46 en una instancia descartable. Se verificó directamente la base `raiz_andina_esc15_test` y el directorio de esa instancia antes de la ejecución.

Desde la copia aislada de `backend/`, con `DATABASE_URL_CONCURRENCIA` configurada en el proceso para la base descartable.

```powershell
.\venv\Scripts\python.exe -u scripts\verificar_inventario_concurrente.py
```

Código de salida **0**. Los 20 pagos quedaron confirmados. El kardex registró 21 movimientos, una entrada inicial y 20 consumos. El stock y la suma de movimientos quedaron en 20,000. Esta corrida terminó con stock positivo.

```text
{'resultados': [<EstadoPago.CONFIRMADO: 'CONFIRMADO'>, <EstadoPago.CONFIRMADO: 'CONFIRMADO'>, <EstadoPago.CONFIRMADO: 'CONFIRMADO'>, <EstadoPago.CONFIRMADO: 'CONFIRMADO'>, <EstadoPago.CONFIRMADO: 'CONFIRMADO'>, <EstadoPago.CONFIRMADO: 'CONFIRMADO'>, <EstadoPago.CONFIRMADO: 'CONFIRMADO'>, <EstadoPago.CONFIRMADO: 'CONFIRMADO'>, <EstadoPago.CONFIRMADO: 'CONFIRMADO'>, <EstadoPago.CONFIRMADO: 'CONFIRMADO'>, <EstadoPago.CONFIRMADO: 'CONFIRMADO'>, <EstadoPago.CONFIRMADO: 'CONFIRMADO'>, <EstadoPago.CONFIRMADO: 'CONFIRMADO'>, <EstadoPago.CONFIRMADO: 'CONFIRMADO'>, <EstadoPago.CONFIRMADO: 'CONFIRMADO'>, <EstadoPago.CONFIRMADO: 'CONFIRMADO'>, <EstadoPago.CONFIRMADO: 'CONFIRMADO'>, <EstadoPago.CONFIRMADO: 'CONFIRMADO'>, <EstadoPago.CONFIRMADO: 'CONFIRMADO'>, <EstadoPago.CONFIRMADO: 'CONFIRMADO'>], 'pagos_confirmados': 20, 'movimientos': 21, 'stock_actual': '20.000', 'suma_movimientos': '20.000'}
OK: ESC-15 confirmado con 20 pagos simultáneos.
```

Se descartaron 86 filas de la base temporal al apagar la instancia y eliminar su almacenamiento. Quedaron **0 filas** de esta prueba.
