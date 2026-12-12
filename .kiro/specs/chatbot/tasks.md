# Asistente Raíz Andina · Tareas

| Tarea | Requisitos | Dependencia y condición de cierre | Estado |
|---|---|---|---|
| T1 Aislar rama, copia y SDD | CHAT-09 | Inventario y hashes verificados | Hecho |
| T2 Implementar reglas, puertos y caso de uso | CHAT-01–04, CHAT-06 | T1; reglas y suite unitaria | Hecho |
| T3 Integrar Groq, Redis, Flask y OpenAPI | CHAT-06–09 | T2; comprobaciones de errores, seguridad y arquitectura | Hecho |
| T4 Integrar widget público | CHAT-05 | T3; build y verificación responsive | Hecho |
| T5 Verificar regresión y habilitar vista local aislada | CHAT-09 | T2–T4; entorno habitual intacto y evidencia local | Hecho |

La verificación local cerró T2–T5 con 103 casos pytest (incluida la suite de arquitectura), 194 casos Jest, compilación Vite y la vista en Chromium a 1440×900 y 360×760. La llamada real a Groq queda pendiente para la prueba manual del usuario.

T6 · Diagnosticar HTTP 503 (CHAT-07). Verificar correlación, clasificación y privacidad con Groq y Redis simulados, manteniendo acceso anónimo y el mensaje público. Estado: verificado con 46 pruebas dirigidas, incluida la suite de arquitectura y el acceso anónimo.

T7 · Conversación natural fundamentada (CHAT-01–04, CHAT-06–09). Implementar respuestas directas, redacción con hechos y seguimiento de presupuesto. Validar contrato, privacidad, accesos, cuotas y diagnóstico con proveedores simulados. Estado: verificado. Pasaron 56 pruebas de chatbot y arquitectura con proveedor simulado. Se repitieron las 20 unitarias tras el ajuste final que ignora cifras no confirmadas al pedir algo más barato.

T8 · Generación con historial, herramientas y cambio de tema. Validar conversación completa, privacidad, hechos verificables, cuotas y diagnóstico con proveedor simulado. Estado: verificado con 58 pruebas dirigidas, incluida la suite de arquitectura. Una conversación de seis turnos comprobó cambios explícitos de tema, referencia al plato anterior, agradecimientos informales y mensajes ininteligibles con Groq simulado.

T9 · Integración pública en vivo. Verificar paridad, cambios en carta y sedes, disponibilidad, herramientas sucesivas y aislamiento. Estado: verificado. Pasaron 132 pruebas dirigidas de chatbot, arquitectura, pagos, Takeaway y reservas. En la base aislada se verificaron altas y cambios de categorías, productos, precios, fotos, sedes, horarios y disponibilidad. La comparación GET en vivo confirmó nueve categorías y ocho productos en Sede 1, incluidos Chicha Morada e Inca Kola con los mismos precios y disponibilidad.

T10 · Reutilizar el distintivo de portada y verificar paridad, cambio de ganador, separación por sede y privacidad con Groq simulado. Estado: verificado con 94 pruebas dirigidas, incluidos Clean Architecture, el ganador que cambia con ventas aisladas, separación por sede y exclusión de cifras. El distintivo observado en vivo fue Caldo de Mote, S/ 15.00, idéntico al de la carta de Sede 1.

## Controles de auditoría

T11 · Correcciones de auditoría A1–A4, M1–M5 y B1. Evidencias: concurrencia aislada, fallos simulados, privacidad, equivalencia de ocasiones y escenarios de saturación futuros. Estado: revisado. 183 pruebas de regresión y arquitectura pasaron con un Redis efímero para los casos distribuidos. Tras reforzar la validación de afirmaciones sin hechos, pasaron las 72 pruebas dirigidas del chatbot. A1 y M3 conservan las limitaciones del servidor compartido y el transporte. M4 queda documentado, sin validación AWS. Los 68 archivos habituales se verificaron por SHA-256. La carga k6 queda pendiente de autorización.

## Cierre y preparación k6

T12 · Cierre de segunda auditoría. Corregir OpenAPI, fechas, privacidad, confirmaciones, degradación y cuotas. Preparar simulador y k6. Ejecutar suites completas. Estado: verificado en local.

**Evidencia de T12**

- Backend: 2.634 aprobadas, 0 fallidas, 0 omitidas, 0 xfail. Verificación dirigida de OpenAPI, arquitectura y chatbot: 526 aprobadas, 0 fallidas, 0 omitidas, 0 xfail.
- OpenAPI: 129 rutas. Las 127 rutas previas conservan sus operaciones. Se verificaron la descripción HTTP 429, la etiqueta global Chatbot y el inventario de rutas.
- Frontend: 194 pruebas Jest aprobadas en 21 suites, 0 fallidas y 0 omitidas. Build de Vite aprobado.
- Laboratorio: adaptador HTTP con proveedor local simulado. Se verificaron conversación entre réplicas, aislamiento por origen, reserva sintética, errores 429 y 5xx, timeout, degradación y reapertura del tráfico tras la pausa del circuito.
- Integridad: los 68 archivos pendientes del entorno habitual conservan su SHA-256 previo. Ambos frontends responden desde localhost.
- La ejecución con k6 queda pendiente. El [procedimiento del laboratorio](../../../backend/tests/carga_chatbot/README.md) documenta los umbrales, los perfiles y el arranque aislado.

## T13 · Ejecución local de k6

- Evidencia del 9 de diciembre de 2026. [Resultados originales, tablas y gráficos](../../../docs/evidencias/chatbot-k6-2026-12-09/RESUMEN.md)
- Demanda normal, continuidad y recuperación se evalúan por separado. El nivel distribuido estable alcanzó 250 VU. El nivel de 500 VU falló por conexiones locales y detuvo la progresión.
- El control desde una segunda IP detectó un 429 al agotarse la cuota compartida por minuto. El criterio de equidad sigue abierto.
- Quedan pendientes la capacidad con 1.000 y 2.000 VU y cualquier validación en AWS. Este cierre conserva todas las corridas, incluidas las fallidas.

## T14 · Cierre de equidad

Se incorporó el límite atómico por minuto tanto para turnos como para llamadas al proveedor. Se mantuvo el límite diario por origen y los techos globales. Pasaron 11 pruebas dirigidas de cuotas, admisión y degradación, con el transporte simulado. Las 19 corridas de k6 conservan sus resultados históricos, incluida la prueba de IP fija previa al ajuste. [Informe de cierre y matriz](../../../docs/evidencias/chatbot-cierre-2026-12-09/RESUMEN.md)

## Recomendaciones por presupuesto y preferencias

T15 · Recomendaciones dinámicas. Cubrir presupuesto, categorías, personas, preferencias, exclusiones, continuidad de contexto, cálculo verificable y presentación de alternativas. Usar proveedores simulados.

Validación final de T15: 86 pruebas pytest dirigidas, 4 pruebas Jest del widget y compilación de Vite aprobadas. OpenAPI conserva las otras 128 rutas. La verificación local en 5173 usó solo consultas de estado y catálogo público.

## Activación en producción

- [ ] Aprobar las guardas locales y CI de la rama protegida.
- [ ] Confirmar la referencia de SSM sin leer su valor, preservar el digest y verificar el cambio exclusivo en Web.TaskDefinition.
- [ ] Comprobar servicio web estable, GET de estado habilitado y lanzador visible para invitados y clientes sin enviar mensajes.
