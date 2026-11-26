# Resumen de las pruebas de carga (corridas del 25 y 26/11/2026)

Todos los veredictos son **en entorno local**. No demuestran el comportamiento en producción.

## 1. Entorno y limitaciones

| Dato | Valor |
|---|---|
| Equipo | Laptop AMD Ryzen 7 5800H (8 núcleos, 16 hilos), 16 GB de RAM (15.4 GB utilizables). Conectada a la corriente según `entorno.md`, **salvo E3-A, que corrió con batería** (`Alimentacion: Offline`); S0 no lo registró |
| Docker | Servidor 28.0.4, Compose 2.34.0; 16 CPU y ~8 GB asignados |
| Servidor | A (la del Dockerfile): gunicorn gthread, 1 worker × 8 hilos. B (solo E3-B; no es la desplegada): 4 workers × 8 hilos. `FLASK_ENV=development` |
| Generador | Locust 2.44.4 en la misma laptop (un proceso; en E3-A, E3-B y E4, 1 maestro y 2 workers) |
| Código medido | Commit `0b6d8d9` **con cambios sin commit** (39 entradas hasta R1 r1; 42 en R1 r2 y L1; 43 en E3-B): no se reproduce solo con el commit |
| Datos | 50 productos sin imagen y 24 pedidos en cocina por sede; base recreada antes de E1–E4 (incluida E3-B) y R1 |
| Mezcla (supuesto del proyecto) | ~90 % carta, ~8 % seguimiento, ~2 % cocina; 50 pedidos por minuto |

* **Una sola repetición** por etapa: no hay mediana ni rango.
* No es producción: sin HTTPS, sin red real, sin autoescalado, sin pagos ni Socket.IO.
* S0 no guardó `entorno.md`: su configuración no quedó registrada.
* Hubo un intento `20261125-1720-E1-A` que solo dejó `entorno.md`; no se cuenta ni se copió.
* Que R1 r2 incluía el cortocircuito consta por quien la ejecutó; es coherente con las 3 entradas sin commit adicionales, pero `entorno.md` no lo registra.

## 2. Resultados por etapa

E3-B es la única corrida en configuración B; las demás filas son de la configuración A (en S0, sin `entorno.md`, no consta).

Percentiles de toda la corrida (rampa incluida), de `locust_stats.csv`. El RPS máximo es el de la ventana móvil de Locust.

| Etapa | Usuarios máx. | Peticiones | Errores | RPS media / máx. (media a usuarios máx.) | p50 / p95 / p99 agregado (ms) |
|---|---|---|---|---|---|
| S0 | 20 | 678 | 0 (0.00 %) | 5.7 / 6.6 (5.6) | 5 / 98 / 110 |
| E1 | 100 | 27 206 | 0 (0.00 %) | 44.0 / 47.4 (44.5) | 6 / 16 / 110 |
| E2 | 500 | 154 415 | 0 (0.00 %) | 220.8 / 244.8 (237.2) | 10 / 44 / 110 |
| E3 | 1 000 | 394 075 | 0 (0.00 %) | 255.8 / 359.4 (346.5) | 30 / 1700 / 2000 |
| E3-B | 1 000 | 489 108 | 0 (0.00 %) | 317.5 / 490.1 (478.4) | 7 / 27 / 76 |
| E4 | 2 000 | 568 339 | 0 (0.00 %) | 334.0 / 358.5 (342.2) | 160 / 7400 / 7600 |
| R1 r1 (antes) | 100 | 17 388 | 883 (5.08 %) | 25.6 / 47.5 (25.5) | 6 / 30000 / 30000 |
| R1 r2 (después) | 100 | 29 259 | 0 (0.00 %) | 43.1 / 46.9 (43.4) | 7 / 240 / 380 |
| L1 | 1 | 199 | 0 (0.00 %) | 1.7 / 2.0 (1.6) | 5 / 7 / 10 |

p50 / p95 / p99 en ms y errores por endpoint:

| Etapa | carta/categorias | carta/recomendado | pedidos/crear | pedidos/estado | cocina/pedidos |
|---|---|---|---|---|---|
| S0 | 5 / 8 / 130; 0 err. | 4 / 6 / 9; 0 err. | 93 / 110 / 110; 0 err. | 8 / 33 / 57; 0 err. | 9 / 13 / 17; 0 err. |
| E1 | 7 / 13 / 23; 0 err. | 4 / 10 / 22; 0 err. | 110 / 170 / 470; 0 err. | 10 / 26 / 60; 0 err. | 12 / 23 / 52; 0 err. |
| E2 | 11 / 41 / 98; 0 err. | 9 / 26 / 56; 0 err. | 180 / 230 / 260; 0 err. | 26 / 88 / 150; 0 err. | 25 / 73 / 130; 0 err. |
| E3 | 1400 / 1800 / 2200; 0 err. | 19 / 62 / 120; 0 err. | 450 / 1900 / 2000; 0 err. | 1400 / 1800 / 2300; 0 err. | 63 / 130 / 230; 0 err. |
| E3-B | 7 / 25 / 68; 0 err. | 5 / 21 / 54; 0 err. | 62 / 180 / 300; 0 err. | 12 / 58 / 130; 0 err. | 14 / 51 / 120; 0 err. |
| E4 | 4500 / 7500 / 8100; 0 err. | 21 / 58 / 160; 0 err. | 4500 / 7600 / 8100; 0 err. | 4500 / 7500 / 8200; 0 err. | 68 / 160 / 260; 0 err. |
| R1 r1 (antes) | 7 / 21000 / 30000; 381 err. | 4 / 12000 / 30000; 335 err. | 100 / 30000 / 30000; 90 err. | 10 / 30000 / 30000; 60 err. | 12 / 58 / 30000; 17 err. |
| R1 r2 (después) | 10 / 310 / 460; 0 err. | 5 / 45 / 180; 0 err. | 120 / 230 / 330; 0 err. | 12 / 91 / 200; 0 err. | 13 / 82 / 220; 0 err. |

Pedidos, caché y recursos (CPU de contenedor y de proceso: 100 % = un núcleo; CPU de la laptop: 100 % = todos):

| Etapa | Pedidos: intentos / 201 / filas en BD / 201 sin fila | Acierto de caché | CPU backend media / máx. | RAM backend máx. (MiB) | CPU máx. de un proceso Locust | CPU laptop máx. / RAM usada máx. (GiB) |
|---|---|---|---|---|---|---|
| S0 | 100 / 100 / 100 / 0 | 98.32 % (234 aciertos, 4 fallos) | 4.7 % / 26.6 % | 149 | 23.5 % | 21.6 % / 12.94 |
| E1 | 520 / 520 / 520 / 0 | 99.91 % (12329 aciertos, 11 fallos) | 16.7 % / 41.5 % | 154 | 27.9 % | 66.5 % / 11.22 |
| E2 | 590 / 590 / 590 / 0 | 99.95 % (71180 aciertos, 37 fallos) | 73.9 % / 117.0 % | 164 | 40.3 % | 28.8 % / 11.64 |
| E3 | 1290 / 1290 / 1290 / 0 | 99.94 % (180817 aciertos, 100 fallos) | 89.8 % / 148.4 % | 165 | 40.3 % | 34.6 % / 10.21 |
| E3-B | 1290 / 1290 / 1290 / 0 | 99.95 % (225383 aciertos, 103 fallos) | 117.2 % / 468.8 % | 548 | 55.9 % | 75.0 % / 11.07 |
| E4 | 1420 / 1420 / 1420 / 0 | 99.96 % (261753 aciertos, 108 fallos) | 120.0 % / 153.6 % | 163 | 40.0 % | 44.7 % / 10.71 |
| R1 r1 (antes) | 420 / 330 / 420 / 0 | 99.89 % (7524 aciertos, 8 fallos) | 11.4 % / 50.0 % | 163 | 28.5 % | 24.3 % / 10.17 |
| R1 r2 (después) | 570 / 570 / 570 / 0 | 99.80 % (7358 aciertos, 15 fallos) | 49.9 % / 144.4 % | 160 | 25.7 % | 29.1 % / 11.90 |
| L1 | No aplica | No aplica | 4.8 % / 24.1 % | 132 | 25.7 % | 9.7 % / 11.25 |

En las corridas R1 los contadores de caché no avanzan mientras Redis está detenido.

**El generador no se saturó** en ninguna corrida: ningún proceso de Locust llegó al 85 % de un núcleo y las consolas no muestran avisos de CPU.

## 3. Degradación con la carga (E3 y E4)

Las columnas por endpoint son la **mediana de las muestras del p95 móvil** de `locust_stats_history.csv` en cada tramo (ms); no son el p95 exacto del tramo.

### E3 (200 → 1 000 usuarios)

| Tramo (s) | Usuarios | RPS | carta/categorias | pedidos/crear | pedidos/estado | carta/recomendado | cocina/pedidos | Errores |
|---|---|---|---|---|---|---|---|---|
| estable (40–340) | 200 | 93 | 13 | 130 | 27 | 11 | 27 | 0 |
| rampa (340–940) | 200→1 000 | 259 | 120 | 230 | 170 | 44 | 110 | 0 |
| sostenido (940–1541) | 1 000 | 346 | 1800 | 1800 | 1800 | 43 | 110 | 0 |

* El p95 de `carta/categorias` pasa de 500 ms por primera vez en el s 523 (440 usuarios, aislado) y **de forma sostenida (≥ 60 s) desde el s 797 (806 usuarios)**.
* El p95 de `pedidos/crear` pasa de 1.5 s desde el s 917 (967 usuarios).

### E4 (estrés, 1 000 → 2 000 usuarios)

| Tramo (s) | Usuarios | RPS | carta/categorias | pedidos/crear | pedidos/estado | carta/recomendado | cocina/pedidos | Errores |
|---|---|---|---|---|---|---|---|---|
| escalón (100–400) | 1 000 | 335 | 1900 | 1900 | 2000 | 47 | 140 | 0 |
| escalón (425–725) | 1 250 | 346 | 3200 | 3200 | 3200 | 44 | 120 | 0 |
| escalón (750–1050) | 1 500 | 341 | 4700 | 4700 | 4700 | 42 | 120 | 0 |
| escalón (1075–1375) | 1 750 | 338 | 6200 | 6200 | 6200 | 46 | 130 | 0 |
| escalón (1400–1701) | 2 000 | 343 | 7500 | 7600 | 7600 | 46 | 120 | 0 |

* **La latencia se degradó desde la primera rampa:** `carta/categorias` supera 500 ms de forma sostenida desde el s 89 (870 usuarios) y `pedidos/crear` 1.5 s desde el s 100 (990 usuarios). La rampa de E4 (10 usuarios/s) es mucho más rápida que la de E3.
* **No hubo errores** hasta 2 000 usuarios ni se activó el corte.
* El caudal se estanca en ~340 peticiones/s, con el backend en ~1.2 núcleos, y la latencia crece con los usuarios. Es compatible con saturación del único proceso del backend (inferencia, sin perfilado).
* Observación sin causa verificada: `carta/recomendado` y `cocina/pedidos` mantienen una mediana de p95 baja mientras `categorias`, `estado` y `crear` suben. Podría deberse a la espera al abrir conexiones nuevas (gunicorn o el reenvío de puertos de Docker); no se midió.

### E3-B (misma forma de carga que E3-A, 4 workers)

Configuración comprobada: `entorno.md` registra el comando del backend con `--workers 4 --threads 8` (el guion aborta si no coincide con la pedida) y la consola registra 2 workers de Locust. La consola de Locust no registra datos de gunicorn.

| Tramo (s) | Usuarios | RPS | carta/categorias | pedidos/crear | pedidos/estado | carta/recomendado | cocina/pedidos | Errores |
|---|---|---|---|---|---|---|---|---|
| estable (40–340) | 200 | 93 | 8 | 55 | 13 | 6 | 13 | 0 |
| rampa (340–940) | 200→1 000 | 280 | 30 | 89 | 70 | 22 | 49 | 0 |
| sostenido (940–1541) | 1 000 | 478 | 17 | 130 | 37 | 15 | 39 | 0 |

* **No apareció degradación sostenida:** ninguna muestra del p95 móvil superó 500 ms en `carta/categorias` (máximo 280 ms, s 1209) ni 1.5 s en `pedidos/crear` (máximo 350 ms, s 914).
* Respuesta más lenta de la corrida: 968 ms (`carta/categorias`, hacia el s 1207).
* Recursos: ningún proceso de Locust pasó del 55.9 % de un núcleo; CPU de la laptop 75.0 % como máximo (una muestra, s 1330; media 25.1 %); RAM usada 11.07 de 15.40 GiB como máximo. No se observó saturación del generador ni de la RAM.

### E3-A frente a E3-B

| Medida | E3-A (1 × 8) | E3-B (4 × 8) |
|---|---|---|
| p95 `carta/categorias`: corrida completa / a 1 000 usuarios* (ms) | 1800 / 1800 | 25 / 17 |
| p95 `pedidos/crear`: corrida completa / a 1 000 usuarios* (ms) | 1900 / 1800 | 180 / 130 |
| p50 / p99 `carta/categorias` (ms) | 1400 / 2200 | 7 / 68 |
| p50 / p99 `pedidos/crear` (ms) | 450 / 2000 | 62 / 300 |
| RPS media / máx. / media a 1 000 | 255.8 / 359.4 / 346.5 | 317.5 / 490.1 / 478.4 |
| Peticiones / errores | 394 075 / 0 | 489 108 / 0 |
| Pedidos perdidos | 0 de 1 290 | 0 de 1 290 |
| Acierto de caché | 99.94 % | 99.95 % |
| Degradación sostenida de la carta | s 797 (806 usuarios) | No apareció |
| CPU backend media / máx. | 89.8 % / 148.4 % | 117.2 % / 468.8 % |
| RAM backend máx. (MiB) | 165 | 548 |
| CPU máx. de un proceso Locust | 40.3 % | 55.9 % |
| CPU laptop máx. / RAM usada máx. (GiB) | 34.6 % / 10.21 | 75.0 % / 11.07 |
| Alimentación | **Batería** | Corriente |

\* "A 1 000 usuarios" es la mediana de las muestras del p95 móvil (s 940–1541).

* **La comparación no está controlada:** además de los workers cambian la alimentación (E3-A con batería) y las entradas sin commit (39 y 43), con una sola repetición. El tamaño de la diferencia no puede atribuirse solo a B.
* E4-A, conectada a la corriente, también dio un p95 móvil de ~1.9 s en carta y pedidos en su escalón de 1 000 usuarios y ~340 peticiones/s: el incumplimiento de A a 1 000 no se explica solo por la batería. Con B, el resultado es compatible con que el límite de A fuera su único proceso (inferencia, sin perfilado).

## 4. R1: antes y después del cortocircuito (ESC-07)

100 usuarios y Redis detenido unos 5 minutos. Peticiones y errores salen de los contadores acumulados y se cuentan en el tramo en que la petición **termina**. El historial no permite un p95 exacto por ventana: se dan la mediana y el máximo de las muestras del p95 móvil. «Fuera» es todo lo demás, incluida la recuperación; su p95 se toma desde el s 31.

| Corrida | Ventana | Endpoint | Peticiones | Errores | p95 móvil: mediana / máximo (ms) |
|---|---|---|---|---|---|
| R1 r1 (antes) | Redis detenido (s 201–502) | Aggregated | 958 | 880 (91.86 %) | 30000 / 30000 |
| R1 r1 (antes) | Redis detenido (s 201–502) | carta/categorias | 427 | 381 (89.23 %) | 30000 / 30000 |
| R1 r1 (antes) | Redis detenido (s 201–502) | carta/recomendado | 355 | 333 (93.80 %) | 30000 / 30000 |
| R1 r1 (antes) | Redis detenido (s 201–502) | pedidos/crear | 90 | 90 (100.00 %) | 30000 / 30000 |
| R1 r1 (antes) | Redis detenido (s 201–502) | pedidos/estado | 65 | 59 (90.77 %) | 30000 / 30000 |
| R1 r1 (antes) | Redis detenido (s 201–502) | cocina/pedidos | 21 | 17 (80.95 %) | 30000 / 30000 |
| R1 r1 (antes) | Fuera | Aggregated | 16 238 | 3 (0.02 %) | 14 / 30000 |
| R1 r1 (antes) | Fuera | carta/categorias | 7 305 | 0 (0.00 %) | 11 / 30000 |
| R1 r1 (antes) | Fuera | carta/recomendado | 7 377 | 2 (0.03 %) | 8 / 30000 |
| R1 r1 (antes) | Fuera | pedidos/crear | 330 | 0 (0.00 %) | 110 / 29000 |
| R1 r1 (antes) | Fuera | pedidos/estado | 734 | 1 (0.14 %) | 21 / 30000 |
| R1 r1 (antes) | Fuera | cocina/pedidos | 488 | 0 (0.00 %) | 22 / 30000 |
| R1 r2 (después) | Redis detenido (s 201–502) | Aggregated | 12 851 | 0 (0.00 %) | 300 / 530 |
| R1 r2 (después) | Redis detenido (s 201–502) | carta/categorias | 5 819 | 0 (0.00 %) | 340 / 600 |
| R1 r2 (después) | Redis detenido (s 201–502) | carta/recomendado | 5 819 | 0 (0.00 %) | 81 / 330 |
| R1 r2 (después) | Redis detenido (s 201–502) | pedidos/crear | 250 | 0 (0.00 %) | 220 / 370 |
| R1 r2 (después) | Redis detenido (s 201–502) | pedidos/estado | 591 | 0 (0.00 %) | 140 / 410 |
| R1 r2 (después) | Redis detenido (s 201–502) | cocina/pedidos | 372 | 0 (0.00 %) | 130 / 8100 |
| R1 r2 (después) | Fuera | Aggregated | 16 205 | 0 (0.00 %) | 14 / 420 |
| R1 r2 (después) | Fuera | carta/categorias | 7 339 | 0 (0.00 %) | 11 / 580 |
| R1 r2 (después) | Fuera | carta/recomendado | 7 339 | 0 (0.00 %) | 9 / 230 |
| R1 r2 (después) | Fuera | pedidos/crear | 320 | 0 (0.00 %) | 130 / 280 |
| R1 r2 (después) | Fuera | pedidos/estado | 726 | 0 (0.00 %) | 23 / 180 |
| R1 r2 (después) | Fuera | cocina/pedidos | 477 | 0 (0.00 %) | 23 / 8000 |

| Corrida | CPU backend con Redis detenido (media / máx.) | CPU backend fuera (media / máx.) |
|---|---|---|
| R1 r1 (antes) | 4.3 % / 17.3 % | 17.3 % / 50.0 % |
| R1 r2 (después) | 91.2 % / 144.4 % | 18.8 % / 89.6 % |

| Indicador (corrida completa) | R1 r1 (antes) | R1 r2 (después) |
|---|---|---|
| Pedidos: filas en BD / sin respuesta al cliente / perdidos | 420 / 90 / 0 | 570 / 0 / 0 |
| Errores | 883 de 17 388 (5.08 %), por tiempo de espera de 30 s | 0 de 29 259 |
| Latencia máxima de `carta/categorias` | 30.0 s | 8.5 s |

* **Defecto y corrección:** §36.2 de [`notas-divergencias-specs.md`](../../notas-divergencias-specs.md). Cada comando Redis tardaba segundos en fallar y ocupaba los 8 hilos; ahora el cliente compartido usa tiempos de espera de 0.5 s y un cortocircuito de 5 s.
* Los 3 errores «fuera» de R1 r1 se registraron justo después de reiniciar Redis.
* Tras la corrección quedan algunas respuestas de hasta ~8 s (`carta/categorias` y `cocina/pedidos`), más que los ~2.5 s estimados para la sonda. Causa no determinada: E3-B no detuvo Redis y R1 no se ejecutó en B, así que no aporta información; el cortocircuito estaba activo en la corrida donde aparecen (R1 r2) y los datos no muestran qué las produce.
* Sin Redis el backend consume más CPU en R1 r2: sigue atendiendo y la carta se lee de MySQL.

## 5. L1: límite de login (ESC-10)

| Respuesta | Cantidad |
|---|---|
| 429 | 189 |
| 401 (llegaron a validarse) | 10: 5 en los s 1–3 y 5 en los s 61–63 |
| 200 | 0 (se usa una cuenta inexistente) |
| Otras / fallos | 0 |

199 intentos en 2 minutos desde una IP (~100 por minuto; 1.67 por segundo según Locust). Límite configurado: 5 por minuto.

## 6. Veredictos por escenario (en entorno local)

Umbrales de `.kiro/specs/quality-scenarios.md`; la carga objetivo de ESC-02 es la de RNF-01 (500–1 000 usuarios).

| Escenario | Config. | Umbral | Dato clave | Veredicto (en entorno local) | Motivo |
|---|---|---|---|---|---|
| ESC-01 carta | A | p95 ≤ 500 ms; acierto de caché ≥ 90 %; 1 000 clientes | E3-A: p95 1.8 s; acierto 99.94 % | **NO CUMPLE** | La caché cumple; la latencia no. Con 500 usuarios (E2) el p95 fue 41 ms. E3-A corrió con batería; E4-A (corriente) coincide |
| ESC-01 carta | B | Igual | E3-B: p95 25 ms; acierto 99.95 % | **CUMPLE** | Una repetición; B no es la desplegada |
| ESC-02 pedidos | A | p95 ≤ 1.5 s; 0 perdidos; error < 1 % | E3-A: p95 1.9 s; 0 perdidos de 1 290; 0 % de error | **NO CUMPLE** | Cumple con 500 (E2: 230 ms), no con 1 000. Sin pagos |
| ESC-02 pedidos | B | Igual | E3-B: p95 180 ms; 0 perdidos de 1 290; 0 % de error | **CUMPLE** | Se cumple la medida; sin pagos; una repetición |
| ESC-04 pico 200 → 1 000 en 10 min | A | error < 1 %; ESC-01 y ESC-02 se mantienen | E3-A: 0 % de error; ESC-01 y ESC-02 incumplidos | **NO CUMPLE** | Además, sin autoescalado ni producción |
| ESC-04 pico 200 → 1 000 en 10 min | B | Igual | E3-B: 0 % de error; ESC-01 y ESC-02 se mantienen | **PARCIAL** | Cumple la medida, pero sin el autoescalado ni la producción que pide el escenario |
| ESC-07 sin Redis | A | 0 perdidos; carta p95 ≤ 2 s | R1 r2: 570/570; p95 móvil de la carta, máximo 0.6 s; 0 errores | **CUMPLE** | Se cumple la medida tras la corrección (antes: NO CUMPLE). No se ejercitaron pagos, Socket.IO ni el límite de login sin Redis, ni se comprobó el aviso único |
| ESC-10 fuerza bruta | A | 100 % del exceso bloqueado; otras IP no afectadas | L1: 10 validados (5 por minuto) y 189 respuestas 429 | **PARCIAL** | Se bloqueó todo el exceso; con una sola IP no se prueba el efecto en otros usuarios |

ESC-03, ESC-05 y ESC-06 **no se midieron**. Estas corridas no cubren los demás escenarios.

## 7. Qué NO se probó

* ESC-03 y ESC-05 (tiempo real con Socket.IO y varias réplicas) y ESC-06 (caída de una réplica).
* E4, R1 y L1 en configuración B.
* E3-A conectada a la corriente (corrió con batería).
* Repeticiones (el plan pedía tres de E1 y de E3).
* Pagos, webhooks, imágenes, autoescalado, producción y Redis colgado sin detenerse (`docker pause`).
* `GET /api/categorias` sin `sede_id` (ruta sin caché).

## 8. Evidencia

Una carpeta por corrida junto a este archivo, con los CSV, `reporte.html`, `consola.txt`, `verificacion.md`, `entorno.md` y `cache_*.json` que existan. No se copiaron `codigos_*.txt` ni `consola_worker_*.txt`, que siguen en `loadtests/resultados/` (ignorada por Git). Los CSV de fallos incluyen códigos de pedidos de prueba en las URL. En estas copias, el nombre del equipo se reemplazó por `<equipo>` y la carpeta del usuario de Windows por `<ruta-de-usuario>`; los originales de `loadtests/resultados/` no se modificaron.
