# Dataset E2E de ventas - Paso 27

backend/scripts/sembrar_datos_ventas.py solo acepta raiz_andina_e2e, host
local y entorno no productivo. Comprueba SELECT DATABASE() antes de cada flush
y antes del commit; session.add() solo deja objetos en memoria y no emite SQL.
Se niega si ya existen pedidos. No usa casos de uso, eventos, correo,
inventario ni fidelizacion.

La semilla fija es 27027. Inserta 3.000 pedidos en los 90 dias previos, 15
casos manuales de hoy y dos bordes de fecha. Cubre pagos confirmados,
pendientes, fallidos, reembolsados y por devolver, varios metodos,
descuentos, delivery, pedidos cancelados y un segundo pago.

## Conjunto dorado de hoy

| Medida | Esperado |
|---|---:|
| Ventas netas | S/ 162.00 |
| Cantidad de ventas | 9 |
| Ticket promedio | S/ 18.00 |
| Reembolsos | 2 / S/ 26.00 |
| Cancelados | 2 |

La suma de pagos puede diferir de los subtotales: hay delivery, descuentos y
pagos secundarios. Esto prueba D1/D4: cada pago valido aporta dinero; un
pedido y sus detalles se cuentan una vez en su primer pago valido.

backend/scripts/verificar_totales_reportes.py calcula los mismos totales con
SQL crudo independiente, consulta la API como SUPER_ADMIN y como cada
ADMIN_SEDE, y termina con codigo distinto de cero ante una diferencia.
