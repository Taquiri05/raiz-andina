# Verificacion de la corrida L1 (entorno local)

- auth/login [401]: 10 peticiones, 0 fallos
- auth/login [429]: 189 peticiones, 0 fallos
- Limite configurado: 5 por minuto por IP. Las respuestas 401 son intentos NO bloqueados: compararlas con 5 por cada ventana de 1 minuto.
- ESC-10: veredicto pendiente de revision (como maximo PARCIAL: una sola IP). 201 y cache no aplican.

## Resultado de la ejecucion

- Fin: 2026-11-26 12:10:21 AM -05:00
- Codigo de salida de Locust: 0

### CPU del generador (100 % = un nucleo)

- local-13768: CPU maxima 0.0 %, racha maxima >= 85 %: 0 muestras
- local-18424: CPU maxima 25.7 %, racha maxima >= 85 %: 0 muestras

Sin motivos automaticos de invalidez. Los veredictos por escenario quedan pendientes de revision.
