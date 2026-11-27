# Verificación local de escenarios de calidad

Corridas del **26/11/2026**, hora de Lima. Cada evidencia indica el comando, entorno y resultado.

| Escenario | Veredicto en entorno local | Resultado observado |
| --- | --- | --- |
| [ESC-03 · Latencia Socket.IO](ESC-03.md) | **CUMPLE** para la medida del evento | 100 conexiones WebSocket y 1000/1000 entregas. p50 56,32 ms, p95 73,27 ms y p99 76,15 ms. La prueba mide hasta la recepción del evento. |
| [ESC-05 · Dos réplicas](ESC-05.md) | **PARCIAL** | El verificador cruzó un evento por Redis en una prueba básica. Falta medir entregas y p95 entre réplicas bajo carga. |
| [ESC-14 · Reservas simultáneas](ESC-14.md) | **CUMPLE** | Diez intentos en la base Docker `raiz_andina_e2e` produjeron una reserva en la franja solicitada y nueve conflictos 409 de disponibilidad. |
| [ESC-15 · Stock simultáneo](ESC-15.md) | **CUMPLE** la medida de stock | 20 pagos confirmados y 21 movimientos. El stock final y la suma del kardex fueron 20,000. |

## Aislamiento y limpieza

En ESC-14, el proyecto `raiz-andina-carga` alojó únicamente la sede, mesa y reserva temporales de la corrida. Para los otros escenarios se consultó en modo de solo lectura. Conservó los mismos contenedores, sus fechas de inicio y los mismos conteos en las 31 tablas antes y después. Quedaron las **4379 filas preexistentes**, incluida la tabla de control de Alembic. Entre ellas había **1362 pedidos**, **150 productos**, **72 pagos** y **10 usuarios**.

Las instancias MySQL nuevas y los proyectos Docker usados para medir se apagaron y se eliminaron junto con su almacenamiento descartable. Quedaron **0 filas nuevas** de estas pruebas.
