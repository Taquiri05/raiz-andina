# Pruebas de carga: resumen de resultados (Sprint 2, IS-488)

> **Plantilla superada.** Los resultados medidos y los veredictos están en [`RESUMEN.md`](RESUMEN.md); las tablas de
> abajo no se completan.

Todos los veredictos son **en entorno local** (una sola laptop: generador y sistema en el mismo equipo, configuración
`development` en Docker). No demuestran el comportamiento en producción.

Veredictos admitidos: `CUMPLE`, `NO CUMPLE`, `PARCIAL`, `NO CONCLUYENTE`.

- `PARCIAL`: se midió solo una parte de lo que pide el escenario.
- `NO CONCLUYENTE`: la corrida no sirve para decidir (por ejemplo, generador saturado, datos incompletos o fallo del
  propio guion).

## Entorno

| Dato | Valor |
|---|---|
| Equipo | AMD Ryzen 7 5800H (8 núcleos, 16 hilos), 15.4 GB de RAM |
| Alimentación y plan de energía | |
| Docker / Compose y recursos asignados | |
| Commit medido (y cambios sin commit) | |
| Locust | 2.44.4 |
| Configuración A | gunicorn gthread, 1 worker × 8 hilos (la del Dockerfile) |
| Configuración B | gunicorn gthread, 4 workers × 8 hilos (solo carga HTTP) |
| Mezcla de visitantes (supuesto del proyecto) | ~90 % carta, ~8 % seguimiento, ~2 % cocina (tope 20) |
| Espera entre visitas a la carta | 2–6 s (2 peticiones por visita) |
| Pedidos | 50 por minuto en total, entre 3 sedes |
| Datos | 50 productos y 24 pedidos en cocina por sede |

## Veredictos por escenario

| Escenario | Umbral | Etapa y config. | Medido | Veredicto (en entorno local) | Carpeta |
|---|---|---|---|---|---|
| ESC-01 carta, 1 000 clientes | p95 ≤ 500 ms (`carta/categorias`) | E3-A | Sin ejecutar | | |
| ESC-01 caché | acierto ≥ 90 % | E3-A | Sin ejecutar | | |
| ESC-02 pedidos, 50/min | p95 ≤ 1.5 s (`pedidos/crear`) | E3-A | Sin ejecutar | | |
| ESC-02 pedidos perdidos | 0 | E3-A | Sin ejecutar | | |
| ESC-02 errores | < 1 % | E3-A | Sin ejecutar | | |
| ESC-04 pico 200 → 1 000 en 10 min | error < 1 %; ESC-01 y ESC-02 se mantienen (**sin autoescalado: como máximo PARCIAL**) | E3-A | Sin ejecutar | | |
| ESC-07 sin Redis | 0 pedidos perdidos; carta p95 ≤ 2 s | R1-A | Sin ejecutar | | |
| ESC-10 fuerza bruta | 100 % de excedentes con 429 (**una sola IP: como máximo PARCIAL**) | L1-A | Sin ejecutar | | |

No cubiertos por estas pruebas: ESC-03, ESC-05, ESC-06 (necesitan clientes Socket.IO o varias réplicas) y ESC-22
(concurrencia).

## Sin umbral definido (solo se informa)

| Etapa | Config. | Usuarios | Peticiones/s | Error % | p50 | p95 | p99 | CPU del generador | Carpeta |
|---|---|---|---|---|---|---|---|---|---|
| E1 | A | 100 | | | | | | | |
| E2 | A | 500 | | | | | | | |
| E3 | A | 200 → 1 000 | | | | | | | |
| E4 | A | 1 000 → 2 000 | | | | | | | |
| E3 | B | 200 → 1 000 | | | | | | | |
| E4 | B | 1 000 → 2 000 | | | | | | | |

E1 y E3 se repiten tres veces: informar la mediana y el rango.

## Punto de quiebre (E4)

Los 2 000 usuarios son el pedido del curso; ningún escenario define umbral para ellos.

| Config. | Último escalón con error ≤ 1 % y p95 dentro de ESC-01/02 | Escalón donde se degradó | ¿Hubo corte (> 10 % durante 1 min)? | ¿Generador saturado? |
|---|---|---|---|---|
| A | Sin ejecutar | | | |
| B | Sin ejecutar | | | |

## Observaciones y limitaciones

- Generador, API, MySQL y Redis compartieron la misma máquina.
- Los usuarios esperan cada respuesta: si el servidor se vuelve lento, la carga ofrecida baja.
- No se ejercitaron pagos reales, Socket.IO ni imágenes.
- (Añadir aquí las corridas fallidas y sus causas.)
