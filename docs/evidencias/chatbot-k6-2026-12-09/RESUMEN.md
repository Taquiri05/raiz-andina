# Resultados de carga local del chatbot

El máximo nivel estable fue **250 VU distribuidos**. El ensayo de **500 VU** detectó un límite de conexiones locales y la progresión se detuvo. La prueba desde una sola IP incumplió el criterio de equidad a **10 VU**. No se iniciaron los niveles de 1.000 ni 2.000 VU. Las conclusiones corresponden al laboratorio Windows. La capacidad y el escalamiento de ECS requieren mediciones propias.

Grafana k6 **v2.4.0** se ejecutó en loopback con dos instancias Flask, una base SQLite por corrida, Redis efímero, un simulador HTTP de Groq y pagos de prueba sin red. [Método y alcance](Metodologia.md) · [Equipo y versiones](maquina.json)

## E1. Demanda normal

Durante 120,89 s se admitieron **13 turnos** y hubo 0 errores inesperados. Latencias de turnos admitidos p50 **211,57 ms**, p95 **240,35 ms** y p99 **262,45 ms**. El CSV incluye las corridas normal inicial e instrumentada. Los RPS totales de la segunda incluyen comprobaciones de infraestructura.

## E2 y E3. Protección y progresión

| IP | VU de chat | Solicitudes totales | RPS totales | p95 admitido (ms) | Admitidas | 429 esperados | Inesperadas de chat | Umbral |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| fija | 10 | 303 | 11,73 | 254,78 | 6 | 244 | 0 | Incumple |
| distribuida | 10 | 328 | 12,75 | 261,96 | 14 | 236 | 0 | Cumple |
| distribuida | 50 | 1.328 | 51,87 | 279,81 | 7 | 1.243 | 0 | Cumple |
| distribuida | 100 | 2.578 | 100,31 | 310,35 | 8 | 2.492 | 0 | Cumple |
| distribuida | 250 | 6.328 | 244,62 | 299,82 | 15 | 6.235 | 0 | Cumple |
| distribuida | 500 | 12.578 | 484,89 | 348,17 | 8 | 9.544 | 2.948 | Incumple |

- **E2.** Una IP consiguió 6 turnos y 244 rechazos controlados. La consulta desde otra IP recibió 429 a mitad de la etapa. El simulador registró 12 llamadas, el límite global por minuto, porque la cuota de llamadas al proveedor aplica un límite diario por IP pero comparte la ventana de minuto sin un límite por IP. [Resultado original](nivel-fija-10/resumen.json)
- **E3.** El máximo observado fue de cuatro cupos Redis compartidos y cuatro solicitudes simultáneas al simulador. A 250 VU se admitieron 15 de 6.250 turnos y hubo cero errores inesperados. A 500 VU las 2.948 respuestas inesperadas del chatbot fueron fallos de conexión local y el nivel incumplió el máximo de 1 %. CPU pico 39 % y mínimo de memoria libre 2.679 MiB. [Diagnóstico de red](diagnostico-red.md) · [Gráfico de niveles](carga.svg)

## E4. Continuidad con 10 VU de chatbot

Hubo **75 de 75 operaciones exitosas**, con cinco repeticiones por fase y ruta. Todos los p95 quedaron debajo del umbral absoluto de 1 s. La reserva pasó de 22,49 a 26,03 ms, un aumento del 15,7 % sobre la referencia que supera el criterio relativo de revisión del 10 %. Con cinco muestras por fase, ese cambio es indicativo.

| Operación | p95 antes (ms) | p95 durante (ms) | p95 después (ms) | Éxitos |
|---|---:|---:|---:|---:|
| Carta | 48,84 | 20,99 | 3,93 | 15/15 |
| Disponibilidad | 12,19 | 11,96 | 10,48 | 15/15 |
| Crear reserva | 22,49 | 26,03 | 18,66 | 15/15 |
| Pedido Takeaway | 25,92 | 20,51 | 14,56 | 15/15 |
| Pago simulado | 30,50 | 29,06 | 23,71 | 15/15 |

[Gráfico de continuidad](continuidad.svg) · [Datos por fase](continuidad.csv)

## E5. Fallos del proveedor simulado

| Modo | HTTP 200 de chat | HTTP 429 esperado | HTTP 503 simulado | Llamadas al simulador | Recuperación HTTP 200 | Umbral |
|---|---:|---:|---:|---:|---|---|
| lento | 5 | 0 | 0 | 10 | Sí | Cumple |
| timeout | 1 | 0 | 4 | 5 | Sí | Cumple |
| 429 | 1 | 4 | 0 | 6 | Sí | Cumple |
| 500 | 1 | 0 | 4 | 5 | Sí | Cumple |
| 503 | 1 | 0 | 4 | 5 | Sí | Cumple |
| malformado | 1 | 0 | 4 | 6 | Sí | Cumple |
| segunda_invalida | 5 | 0 | 0 | 10 | Sí | Cumple |

El criterio de apertura para timeout, HTTP 500 y HTTP 503 exige que cuatro turnos generen tres llamadas al simulador antes de la sonda de recuperación. El 503 simulado se contabiliza separado de errores inesperados. El modo de segunda herramienta inválida exige conservar los hechos públicos y responder 200. [Gráfico de resiliencia](resiliencia.svg)

## E6. Réplicas

El escenario con dos instancias registró **10 comprobaciones exitosas de continuidad** y 0 fallidas. El preflight comprobó el mismo identificador al cambiar de instancia con el mismo origen y un identificador nuevo al presentarlo desde otro origen. Esto verifica la sesión distribuida y su separación, no la calidad semántica de las respuestas de Groq real. [Resumen original de réplicas](replicas/resumen.json)

## Reproducción e integridad

- Cada carpeta de corrida conserva `configuracion.json`, `metricas.json.gz`, `resumen.json`, registros y muestras de recursos. [Secuencia reproducible](comandos.ps1) · [Tabla completa de métricas](resultados.csv)
- Se verificó el SHA-256 de los 68 archivos pendientes del entorno habitual antes y después de las pruebas. Se conservaron los procesos de 5173 y 5176.
- Las pruebas no midieron AWS, la red pública, Groq real ni Mercado Pago real. El trabajo quedó local en `sprint3/chatbot-groq`.

El manifiesto SHA-256 de esta entrega cubre los archivos publicados. Se conservan las 19 corridas, sus métricas originales y los errores relevantes. El paquete local original conserva sus 276 archivos sin normalizar.
