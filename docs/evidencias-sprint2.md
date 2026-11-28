# Evidencias del Sprint 2 · Raíz Andina

**Ing. Lizbeth Jaico Quispe · IS-488 Arquitectura de Software · UNSCH**

## Actividades

| Actividad | Estado | Evidencia | Comentario |
| --- | --- | --- | --- |
| 1. Implementar el estilo arquitectónico | Cumplido | [Diseño](../.kiro/specs/architecture.md#3-estilo-arquitectónico), [composición del backend](../backend/app/__init__.py) | Monolito modular por capas con un frontend React y una API Flask. |
| 2. Aplicar el patrón arquitectónico | Cumplido | [Regla de dependencias](../backend/tests/architecture/test_clean_dependencies.py), [línea base](../AGENTS.md) | Clean Architecture por módulo, con 13 pruebas de arquitectura registradas. |
| 3. Especificar las funcionalidades con SDD | Cumplido | [Requisitos](../.kiro/specs/requirements.md), [historias y criterios de aceptación](../.kiro/specs/user-stories.md), [tareas técnicas](../.kiro/specs/tareas-tecnicas.md) | El inventario enlaza las funcionalidades implementadas con las tareas y sus pruebas. Las diferencias de diseño pendientes siguen registradas. |
| 4. Implementar y documentar endpoints REST | Cumplido | [OpenAPI JSON](openapi/openapi.json), [avance](openapi/PROGRESO.md), [pruebas de Swagger](../backend/tests/integration/test_swagger.py) | Se documentaron 144 operaciones. Swagger UI está disponible en `/apidocs/` cuando se habilita. |
| 5. Analizar la base de datos y la caché | Cumplido | [Base de datos y caché](arquitectura/base-de-datos-y-cache.md) | Se documentaron persistencia, índices, transacciones, caché Redis por sede y degradación. El análisis no incluye mediciones en producción. |
| 6. Aplicar SOLID y patrones de diseño | Cumplido | [SOLID y patrones](arquitectura/solid-y-patrones.md) | Se muestran puertos y adaptadores, repositorios y unidad de trabajo. El análisis registra cumplimiento parcial en varios principios. |
| 7. Automatizar pruebas y cobertura | Cumplido | [Jest](evidencias/cobertura-frontend/RESUMEN.md), [cierre pytest](openapi/PROGRESO.md), [cobertura pytest](evidencias/cobertura-backend/RESUMEN.md), [línea base E2E](../AGENTS.md), [CI](../.github/workflows/ci.yml) | Jest ejecutó 184 pruebas y cubrió el 25,36 % de líneas. Pytest registró 2289 pruebas al cierre. La nueva medición del 26/11/2026 dio 95,55 % de líneas backend, con tres errores de pytest. Playwright registró 172 E2E sin `@mp` en local y 171 con una omitida en CI. GitHub Actions define ambos artefactos de cobertura. |
| 8. Validar atributos de calidad | Parcial | [Resultados de Locust](evidencias/carga/RESUMEN.md), [verificaciones de escenarios](evidencias/escenarios/RESUMEN.md) | S0, E1–E4, R1 y L1 en local. E3-B llegó a 1000 usuarios y E4-A a 2000. Se verificaron latencia Socket.IO, stock y reservas simultáneas. Queda pendiente medir la carga entre réplicas. |

## Entregables

| Entregable del Sprint 2 | Estado | Evidencia | Comentario |
| --- | --- | --- | --- |
| Código fuente organizado según la arquitectura | Cumplido | [Diseño y estructura](../.kiro/specs/architecture.md#51-estructura-de-carpetas), [reglas verificadas](../backend/tests/architecture/test_clean_dependencies.py) | Las capas y sus dependencias se pueden revisar en código. |
| Primera versión funcional | Cumplido | [Guía de ejecución](ci-docker.md), [línea base de pruebas](../AGENTS.md) | Versión funcional con defectos registrados y validación de producción pendiente. |
| Documentación de API mediante OpenAPI/Swagger | Cumplido | [OpenAPI JSON](openapi/openapi.json), [avance](openapi/PROGRESO.md) | Especificación exportada y documentación navegable con Swagger. |
| Pruebas con Jest y reporte de cobertura | Cumplido | [Resumen](evidencias/cobertura-frontend/RESUMEN.md), [JSON](evidencias/cobertura-frontend/coverage-summary.json) | Evidencia reproducible y artefacto configurado en CI. |
| Evidencias y resultados de atributos de calidad | Parcial | [Resumen y corridas de Locust](evidencias/carga/RESUMEN.md), [evidencia por escenario](evidencias/escenarios/RESUMEN.md) | Los resultados respaldan los veredictos locales de abajo. Quedan escenarios sin medición completa. |

## Resultados de los atributos de calidad

Veredictos reproducidos del [resumen de carga, §6](evidencias/carga/RESUMEN.md#6-veredictos-por-escenario-en-entorno-local).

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

### Verificaciones adicionales del 26/11/2026

| Escenario | Veredicto en entorno local | Evidencia y alcance |
| --- | --- | --- |
| ESC-03 · Latencia del pedido | **CUMPLE** para la latencia Socket.IO | [ESC-03](evidencias/escenarios/ESC-03.md). 100 conexiones y 1000/1000 entregas. p95 de 73,27 ms frente a 2000 ms. Queda por medir la actualización en pantalla. |
| ESC-05 · Dos réplicas | **PARCIAL** | [ESC-05](evidencias/escenarios/ESC-05.md). Redis propagó el evento de cancelación entre réplicas. Falta medir entregas y p95 entre réplicas bajo carga. |
| ESC-14 · Reservas simultáneas | **CUMPLE** | [ESC-14](evidencias/escenarios/ESC-14.md). Diez intentos sobre la misma mesa y horario en MySQL aislado produjeron una reserva y nueve conflictos 409 de disponibilidad. |
| ESC-15 · Stock simultáneo | **CUMPLE** la medida de stock | [ESC-15](evidencias/escenarios/ESC-15.md). 20 pagos, 21 movimientos y stock igual a la suma del kardex. Queda por ejercitar el marcado de agotado. |

## Limitaciones y trabajo pendiente

- Carga en entorno local, con una repetición por etapa y dos corridas de R1 que comparan antes y después del cortocircuito. Queda por medir la caída de una réplica (ESC-06) y completar los alcances pendientes de la tabla anterior. La comparación A/B tampoco controló la alimentación del equipo.
- Jest cubre cerca del 25 % de líneas del frontend. Quedan flujos completos de página, servicios e integración real. Los defectos conocidos están en [las notas de divergencias, §36](notas-divergencias-specs.md#36-carrito-rediseñado-y-usar-mi-ubicación-actual-p1p2).
- El **95,55 %** de líneas backend es provisional. El [XML archivado](evidencias/cobertura-backend/coverage.xml) acredita el **94,96 %** de la corrida exitosa del 24/11/2026, con 1857 pruebas. La [síntesis SDD](../.kiro/specs/especificaciones-raiz-andina.md#pruebas) distingue estos cortes del histórico de Fase 01.

## Actualización del 27/11/2026

Validación posterior al rediseño del frontend.

| Indicador | Resultado |
|---|---:|
| Pruebas Jest aprobadas | 188/188 |
| Suites aprobadas | 20/20 |
| Pruebas fallidas | 0 |
| Cobertura de líneas | 23.88 % |
| Cobertura de sentencias | 23.41 % |
| Cobertura de ramas | 23.16 % |
| Cobertura de funciones | 20.43 % |
| Contraste de colores | 25/25 |
| Compilación de producción | Exitosa |

### Evidencias actualizadas

- [Resumen de cobertura](evidencias/cobertura-frontend/2026-11-27/RESUMEN.md)
- [Reporte JSON de Jest](evidencias/cobertura-frontend/2026-11-27/coverage-summary.json)

### Estado de los entregables

Los cinco entregables cuentan con documentación y evidencias.
El quinto entregable dispone de resultados de validación,
aunque algunos escenarios de calidad mantienen resultados
parciales, negativos o pendientes de evaluación completa.

Se conservan las mediciones históricas para mantener la
trazabilidad. Las pruebas Playwright no se han repetido
después del rediseño.
