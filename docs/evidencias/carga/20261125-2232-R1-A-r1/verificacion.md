# Verificación de la corrida (entorno local)

- Corrida: `20261125-2232-R1-A-r1`
- Locust `pedidos/crear`: 420 peticiones, 90 fallos, 330 con 201.
- Códigos anotados con 201: 330
- Filas en la base para esta corrida: 420
- Pedidos confirmados con 201 que NO están en la base: 0
- Filas sin 201 anotado (respuesta no recibida a tiempo o en vuelo al cortar): 90
- Caché de la carta: 7524 aciertos, 8 fallos, tasa de acierto 99.89 % (ESC-01 pide ≥ 90 %).
- «0 pedidos perdidos»: CUMPLE en entorno local.

## Resultado de la ejecucion

- Fin: 2026-11-25 10:48:12 PM -05:00
- Codigo de salida de Locust: 1

### CPU del generador (100 % = un nucleo)

- local-27852: CPU maxima 28.5 %, racha maxima >= 85 %: 0 muestras
- local-34876: CPU maxima 0.0 %, racha maxima >= 85 %: 0 muestras

### Fases de R1 (segundos desde el inicio de Locust)

- 0 s (2026-11-25 10:35:36 PM -05:00): inicio de Locust (rampa)
- 21 s (2026-11-25 10:35:57 PM -05:00): normal (100 usuarios)
- 202 s (2026-11-25 10:38:57 PM -05:00): orden de detener Redis
- 202 s (2026-11-25 10:38:58 PM -05:00): Redis detenido
- 503 s (2026-11-25 10:43:58 PM -05:00): orden de iniciar Redis
- 503 s (2026-11-25 10:43:58 PM -05:00): recuperacion (Redis iniciado)
- 682 s (2026-11-25 10:46:58 PM -05:00): fin de Locust
- Contenedores en ejecucion al terminar: backend mysql redis worker

Sin motivos automaticos de invalidez. Los veredictos por escenario quedan pendientes de revision.
