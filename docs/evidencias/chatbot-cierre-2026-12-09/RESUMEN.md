# Cierre técnico del chatbot · 9 de diciembre de 2026

## Equidad del presupuesto

La prueba histórica de IP fija obtuvo 244 rechazos esperados y bloqueó también al visitante de control. Ese origen había generado las 12 llamadas permitidas por la ventana global. El resultado original se conserva en [k6](../chatbot-k6-2026-12-09/RESUMEN.md).

La admisión de turnos y la de llamadas al proveedor aplican, cada una, un techo por IP de la mitad de su presupuesto global por minuto y un cuarto del diario, con redondeo hacia abajo y mínimo de una unidad. Para turnos se preservan también los límites previos por conversación y por IP. Los contadores por conversación, IP y servicio que correspondan se comprueban e incrementan en una sola transacción Redis. Las cuotas globales por defecto siguen siendo 12 por minuto y 300 por día. Una IP puede usar hasta 6 por minuto y 75 por día en cada contador. Con un global configurado en 1, solo cabe una operación en esa ventana. Si varias personas comparten la misma IP, comparten su presupuesto.

El escenario dirigido agotó las seis llamadas de una IP con tres turnos completos de dos llamadas. El cuarto turno recibió HTTP 429 sin llamar al transporte, y otra IP completó un turno en el mismo minuto. Las pruebas parametrizadas comprobaron ambos contadores por minuto y por día en dos clientes de Redis simulado, conservación de las cuotas globales y recuperación al cambiar de ventana. Se conserva la degradación con hechos verificados al quedarse sin presupuesto para redactar.

**Validación de esta corrección:** 11 aprobadas, 0 fallidas en la corrida final, 49 fuera del filtro dirigido. La primera ejecución detectó que una frase del caso de prueba activaba el filtro existente de pedidos personales. Se usó una consulta pública de medios de pago para ejercer el adaptador ficticio. Las suites completas y las pruebas de carga son evidencias previas.

## Inventario consolidado

| Evidencia | Resultado y alcance | Ubicación |
|---|---|---|
| Backend | 2.634 pytest aprobadas antes de este ajuste. La selección previa de OpenAPI, arquitectura y chatbot aprobó 526 casos incluidos en la suite. | [Evidencia T12](../../../.kiro/specs/chatbot/tasks.md) · [Pruebas de arquitectura](../../../backend/tests/architecture/) · [Integración del chatbot](../../../backend/tests/integration/test_chatbot_routes.py) |
| Frontend | 194 pruebas Jest aprobadas en 21 suites y Vite compilado. La interfaz se verificó en ocho resoluciones con Chromium. | [Presentación y evidencia](../../../.kiro/specs/chatbot/presentacion.md#evidencia-local) · [Pruebas del widget](../../../frontend/tests/asistenteRaiz.test.jsx) |
| E2E del sistema | Playwright, entornos aislados, cinco roles y tiempo real. Son resultados históricos del sistema principal. | [Validación E2E](../sprint3/actividad-1-validacion-e2e.md) · [Regresión final](../sprint3/actividad-2/08-validacion-final.md) |
| SDD | Requisitos, diseño, tareas y aceptación visual del chatbot, además de las especificaciones generales. | [Requisitos](../../../.kiro/specs/chatbot/requirements.md) · [Diseño](../../../.kiro/specs/chatbot/design.md) · [Tareas](../../../.kiro/specs/chatbot/tasks.md) |
| k6 | 19 corridas y 276 archivos verificados por SHA-256. Se conservan el humo inicial fallido, el fallo de equidad original en IP fija y los errores de conexión a 500 VU. Nivel estable 250 VU distribuidos. | [Informe original](../chatbot-k6-2026-12-09/RESUMEN.md) · [Métricas](../chatbot-k6-2026-12-09/resultados.csv) · [SHA-256](../chatbot-k6-2026-12-09/SHA256SUMS.txt) |
| Locust | Corridas históricas de 20 a 2.000 usuarios, fallos, latencias, caché y diferencias de configuración, incluido p95 agregado de 7,4 s a 2.000 usuarios. | [Resumen Locust y originales](../carga/RESUMEN.md) |
| Bulkhead y Rate Limiting | Dos cupos por proceso y hasta cuatro compartidos. Series por IP, 429 esperados y prueba dirigida de equidad posterior. | [k6 E2/E3](../chatbot-k6-2026-12-09/RESUMEN.md#e2-y-e3-protección-y-progresión) · [Controles y pruebas](../../../backend/tests/unit/test_chatbot_protecciones.py) |
| Circuit Breaker | Siete modos de fallo simulado. Timeout y 5xx abrieron el circuito, inhibieron la cuarta llamada y recuperaron HTTP 200 tras la pausa. | [k6 E5 y datos](../chatbot-k6-2026-12-09/RESUMEN.md#e5-fallos-del-proveedor-simulado) |
| Operaciones y réplicas | 75 de 75 operaciones sintéticas. La reserva superó la referencia relativa del 10 %, con p95 absoluto menor de 1 s. Hubo 10 de 10 comprobaciones del identificador de sesión entre réplicas y separación por origen. | [Continuidad](../chatbot-k6-2026-12-09/continuidad.csv) · [Réplicas](../chatbot-k6-2026-12-09/replicas/resumen.json) |

Los ensayos de carga son locales. La arquitectura desplegada y su configuración de escala se acreditan con evidencia de infraestructura. Las métricas de elasticidad en AWS quedan sin verificar.

[Plan de integración](INTEGRACION.md) · [Matriz de los 16 criterios](CRITERIOS-ZAPATA.md) · [Inventario de archivos](inventario-publicacion.csv)
