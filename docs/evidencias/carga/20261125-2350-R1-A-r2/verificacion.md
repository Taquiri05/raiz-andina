# Verificación de la corrida (entorno local)

- Corrida: `20261125-2350-R1-A-r2`
- Locust `pedidos/crear`: 570 peticiones, 0 fallos, 570 con 201.
- Códigos anotados con 201: 570
- Filas en la base para esta corrida: 570
- Pedidos confirmados con 201 que NO están en la base: 0
- Filas sin 201 anotado (respuesta no recibida a tiempo o en vuelo al cortar): 0
- Caché de la carta: 7358 aciertos, 15 fallos, tasa de acierto 99.80 % (ESC-01 pide ≥ 90 %).
- «0 pedidos perdidos»: CUMPLE en entorno local.

## Resultado de la ejecucion

- Fin: 2026-11-26 12:06:14 AM -05:00
- Codigo de salida de Locust: 0

### CPU del generador (100 % = un nucleo)

- local-15836: CPU maxima 0.0 %, racha maxima >= 85 %: 0 muestras
- local-27072: CPU maxima 25.7 %, racha maxima >= 85 %: 0 muestras

### Fases de R1 (segundos desde el inicio de Locust)

- 0 s (2026-11-25 11:53:38 PM -05:00): inicio de Locust (rampa)
- 21 s (2026-11-25 11:53:59 PM -05:00): normal (100 usuarios)
- 201 s (2026-11-25 11:56:59 PM -05:00): orden de detener Redis
- 202 s (2026-11-25 11:56:59 PM -05:00): Redis detenido
- 502 s (2026-11-26 12:02:00 AM -05:00): orden de iniciar Redis
- 503 s (2026-11-26 12:02:00 AM -05:00): recuperacion (Redis iniciado)
- 682 s (2026-11-26 12:05:00 AM -05:00): fin de Locust
- Contenedores en ejecucion al terminar: backend mysql redis worker

Sin motivos automaticos de invalidez. Los veredictos por escenario quedan pendientes de revision.
