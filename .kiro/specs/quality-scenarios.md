# quality-scenarios.md — Raíz Andina

**Sistema Integral de Pedidos y Gestión — Cadena Raíz Andina (3 sedes, Ayacucho)**
Curso: Arquitectura de Software (IS488, G2) · Autor: Jhonatan Conde Taquiri (27221201) · Metodología: Scrum + SDD

> Convierte los requisitos no funcionales de `requirements.md` en **escenarios medibles**. Cada escenario indica qué táctica de `architecture.md` lo resuelve. Las metas numéricas son **metas técnicas propias del proyecto**, no impuestas por el docente, y se ajustan si la evidencia lo exige.

---

## 1. Analogía rápida

Un escenario de calidad es como decir **"en hora punta del domingo, con el local lleno, un mozo debe tomar el pedido en menos de 2 minutos"**. No basta con decir "el servicio debe ser rápido": se dice **quién** provoca la situación, **qué** pasa, **en qué condiciones**, **cómo** debe responder el sistema y **con qué número** se mide.

---

## 2. Formato

Cada escenario sigue las seis partes del modelo del SEI:

| Parte | Pregunta |
|-------|----------|
| Fuente | ¿Quién o qué genera el estímulo? |
| Estímulo | ¿Qué ocurre? |
| Artefacto | ¿Qué parte del sistema se ve afectada? |
| Entorno | ¿En qué condiciones? |
| Respuesta | ¿Qué hace el sistema? |
| Medida | ¿Cómo se comprueba que respondió bien? |

**Prioridad** en el árbol de utilidad: (Importancia para el negocio, Dificultad técnica), cada una Alta / Media / Baja.

---

## 3. Árbol de utilidad

| Atributo | Refinamiento | Escenario | Prioridad (I, D) |
|----------|--------------|-----------|------------------|
| Rendimiento | Lectura de la carta | ESC-01 | (A, M) |
| | Creación de pedidos | ESC-02 | (A, M) |
| | Latencia de tiempo real | ESC-03 | (A, A) |
| Escalabilidad | Pico de usuarios | ESC-04 | (A, A) |
| | Tiempo real con varias réplicas | ESC-05 | (A, A) |
| Disponibilidad | Caída de una réplica | ESC-06 | (A, M) |
| | Caída de Redis | ESC-07 | (M, A) |
| | Webhook de pago perdido | ESC-08 | (A, M) |
| Seguridad | Acceso a datos de otra sede | ESC-09 | (A, M) |
| | Fuerza bruta en login | ESC-10 | (A, B) |
| | Webhook falsificado | ESC-11 | (A, M) |
| | Uso de token revocado | ESC-12 | (M, B) |
| Integridad | Eventos duplicados | ESC-13 | (A, A) |
| | Reservas simultáneas | ESC-14 | (M, A) |
| | Consumo simultáneo de stock | ESC-15 | (M, M) |
| | Apertura simultánea de una mesa | ESC-22 | (M, M) |
| | Reembolso doble o contra una cancelación | ESC-23 | (A, M) |
| | Pago aprobado tras la expiración o la cancelación | ESC-24 | (A, M) |
| | Calificación, recomendado y favorito simultáneos | ESC-25 | (M, M) |
| Modificabilidad | Cambio de pasarela / nuevo método | ESC-16 | (M, M) |
| | Nuevo módulo | ESC-17 | (M, M) |
| Usabilidad | Pedido desde celular | ESC-18 | (A, B) |
| | Operación del KDS | ESC-19 | (A, B) |
| Observabilidad | Error en producción | ESC-20 | (M, B) |
| Portabilidad | Entorno reproducible | ESC-21 | (M, B) |

**Escenarios críticos** (A, A): ESC-03, ESC-04, ESC-05, ESC-13. Son los que más condicionan la arquitectura.

---

## 3.1 Estado de implementación y evidencia

Este estado distingue la cobertura verificable en código y pruebas de la validación que aún requiere carga, infraestructura o uso real. **No se marca CUMPLE sin evidencia ejecutada.** La puerta de salida histórica de Fase 01 (07/11/2026, Clean 6.77) registró 914 pruebas de backend (3 de arquitectura), build correcto y 92 E2E sin `@mp`.

La [línea base vigente](../../AGENTS.md) y sus informes fechados se detallan en [Pruebas](especificaciones-raiz-andina.md#pruebas). Los veredictos de [Locust](../../docs/evidencias/carga/RESUMEN.md#6-veredictos-por-escenario-en-entorno-local) corresponden a las corridas locales del 25 y 26/11/2026.

| Estado | Escenarios |
|--------|------------|
| **CUMPLE con pruebas** | ESC-08, ESC-09, ESC-10 (integración; **PARCIAL** en carga local), ESC-11, ESC-12, ESC-16, ESC-17 |
| **CUMPLE, validado en MySQL de desarrollo con filas propias; falta repetir en una base aislada** | ESC-13, ESC-22 |
| **CUMPLE en carga local** | ESC-07 |
| **CUMPLE en entorno local, en la medida indicada** | ESC-03 (latencia Socket.IO), ESC-14 (reservas simultáneas), ESC-15 (stock) |
| **NO CUMPLE en carga local con la configuración desplegada (A)**; con B (4 workers) ESC-01 y ESC-02 cumplen y ESC-04 queda parcial | ESC-01, ESC-02, ESC-04 |
| **PARCIAL** | ESC-05, ESC-06, ESC-18, ESC-19 |
| **PENDIENTE** | ESC-20, ESC-21 |

**Actualización del 26/11/2026 (solo ESC-01, 02, 04, 07 y 10):** corridas de carga en entorno local (una laptop, `development`, configuración A y, solo en E3, también B; una repetición, con cambios sin commit; E3-A corrió con batería). Detalle y evidencia en `docs/evidencias/carga/RESUMEN.md`. No demuestran el comportamiento en producción.

| ESC | Estado | Evidencia real | Lo que falta |
|-----|--------|----------------|--------------|
| ESC-01 | En carga local: A no cumple; B cumple | `backend/tests/unit/test_cache_carta.py`; E3 (`docs/evidencias/carga/RESUMEN.md`), 1 000 usuarios, meta p95 ≤ 500 ms: A (1 worker, con batería) p95 1.8 s; B (4 workers, no desplegada) p95 25 ms; acierto de caché 99.94 % y 99.95 % | Decidir la configuración de despliegue; repetir A y B en iguales condiciones (3 corridas) |
| ESC-02 | En carga local: A no cumple; B cumple (sin pagos) | E3 (`docs/evidencias/carga/RESUMEN.md`), meta p95 ≤ 1.5 s: `pedidos/crear` A 1.9 s, B 180 ms; en ambas 0 pedidos perdidos de 1 290 y 0 % de error | Repetir y medir con pagos |
| ESC-03 | Cumple en entorno local para la latencia Socket.IO medida | [ESC-03](../../docs/evidencias/escenarios/ESC-03.md), 26/11/2026. 100 conexiones WebSocket simultáneas y diez cambios de Cocina. 1000/1000 eventos, p50 56,32 ms, p95 73,27 ms y p99 76,15 ms | Medir el renderizado en pantalla, el flujo del administrador y la red de producción |
| ESC-04 | En carga local: A no cumple; B parcial | E3, 200 → 1 000 en 10 min (`docs/evidencias/carga/RESUMEN.md`), 0 % de error en ambas: en A no se mantienen ESC-01 y ESC-02; en B sí | Autoescalado y prueba de pico en un entorno de producción |
| ESC-05 | Parcial en entorno local | [ESC-05](../../docs/evidencias/escenarios/ESC-05.md), 26/11/2026. El perfil `socketio-multireplica` propagó el evento de la réplica 2 a la 1 con Redis compartido. El script salió con código 0 | Medir entregas y p95 entre réplicas bajo carga. El script verifica una cancelación, sin medir una transición de Cocina ni la pantalla |
| ESC-06 | Parcial | Reconexión y resincronización del cliente (commit `aa701bd`); E2E `recarga-pedido.spec.js` | Prueba real de caída de una réplica con ≥ 2 réplicas; medir reconexión ≤ 10 s |
| ESC-07 | Cumple en carga local (la medida) | R1 r2 (`docs/evidencias/carga/RESUMEN.md`): 570 de 570 pedidos, 0 errores y p95 móvil de la carta ≤ 0.6 s sin Redis; antes del cortocircuito (R1 r1) no cumplía (`docs/notas-divergencias-specs.md` §36.2); `test_redis_degradado.py`, `test_cortocircuito_redis.py` | Pagos, Socket.IO y límite de login sin Redis bajo carga; repetir. La reconstrucción de la cola no aplica: el KDS lee MySQL (`architecture.md` §8.3) |
| ESC-08 | Cumple con pruebas | `backend/tests/unit/test_pago_jobs.py` (conciliación periódica idempotente) | — |
| ESC-09 | Cumple con pruebas | `test_rbac_sede.py`, `test_aislamiento_reservas_sede.py`, `test_seguimiento_autorizacion.py`, `test_pedido_socketio.py`, `test_cocina_socketio.py`, `test_carta_service.py`, `test_pedido_service.py`, `test_reservas_invitado_registrado.py` (un invitado o un cliente no ve ni cancela la reserva de otro; token inválido = 404 idéntico), `test_reservas_socketio.py` (salas de reserva por dueño y por sede) | — |
| ESC-10 | Cumple con pruebas; parcial en carga local | `backend/tests/integration/test_rate_limiting.py`; IP real solo desde proxy confiable (Clean, commit `8a8e826`); L1 (`docs/evidencias/carga/RESUMEN.md`): 100 intentos/min, 5 validados por minuto y el resto 429 | En carga, comprobar que otras IP no se ven afectadas |
| ESC-11 | Cumple con pruebas | `backend/tests/unit/test_pago_service.py` (firma y confirmación contra la pasarela), `backend/tests/integration/test_pago_routes.py`, `backend/tests/integration/test_webhook_seguridad.py` | El webhook real de Mercado Pago solo se prueba en los E2E `@mp` opcionales |
| ESC-12 | Cumple con pruebas | `backend/tests/integration/test_auth_routes.py` (`test_token_revocado_no_sirve_tras_logout`, `test_refresh_con_token_revocado_falla`); `test_autenticacion_application.py`; en modo degradado, `test_redis_degradado.py` (acceso hasta expirar y renovación bloqueada) | — |
| ESC-13 | Cumple; validado en MySQL de desarrollo con filas propias; falta repetir en base aislada | Pagos: `test_pago_service.py`, `test_pago_jobs.py`; stock: `test_inventario_pagos.py`; puntos: `backend/scripts/verificar_puntos_concurrentes.py` (MySQL de desarrollo, 4 corridas limpias tras corregir un deadlock) | Repetir el script en una base aislada `_test` |
| ESC-14 | Cumple en entorno local | [ESC-14](../../docs/evidencias/escenarios/ESC-14.md), 26/11/2026. En MySQL 8.0.46, base Docker `raiz_andina_e2e`, diez intentos sobre la misma mesa y horario produjeron una reserva en la franja y nueve conflictos 409 por falta de disponibilidad | — |
| ESC-15 | Cumple en entorno local la medida de stock | [ESC-15](../../docs/evidencias/escenarios/ESC-15.md), 26/11/2026. MySQL 8.0.46 descartable. 20 pagos confirmados, 21 movimientos y stock = suma de movimientos = 20,000 | Verificar el marcado de agotado en una corrida que consuma el stock. Esta corrida terminó con stock positivo |
| ESC-16 | Cumple con pruebas | `backend/tests/unit/test_pasarela_pago.py` (protocolo `PasarelaPago`, selección por `PAGO_GATEWAY_CLASS`) | Ver nota de ubicación abajo |
| ESC-17 | Cumple con pruebas | `backend/tests/unit/test_domain_events.py` (bus post-commit con aislamiento de errores) | — |
| ESC-18 | Parcial | E2E móvil 360 px (`calidad-movil.spec.js`) y accesibilidad (`accesibilidad.spec.js`) | Medir ≤ 3 min y ≤ 5 pantallas con usuarios reales |
| ESC-19 | Parcial | E2E `paso12-kds-cocina` (un toque por estado) | Medir legibilidad a 1.5 m con usuarios reales |
| ESC-20 | Pendiente | — | Sentry (RNF-14), Fase 4 |
| ESC-21 | Pendiente | Existen `Dockerfile`, `docker-compose.yml` y `docs/ci-docker.md` | Medir el arranque en ≤ 10 min en una máquina limpia, Fase 4 |
| ESC-25 | Cumple; validado en MySQL de desarrollo con filas propias; falta repetir en base aislada | `backend/scripts/verificar_menu_concurrente.py` (3 escenarios × 20 repeticiones); `backend/tests/integration/test_favoritos_calificaciones.py`, `test_etiquetas_recomendado.py` (SQLite) | Repetir en una base aislada `_test` |
| ESC-24 | Cumple; validado en MySQL de desarrollo con filas propias; falta repetir en base aislada | `backend/scripts/verificar_pago_tardio_concurrente.py` (5 escenarios × 20 repeticiones; el 5.º, de V18c, cruza dos devoluciones manuales, la cancelación del cliente y el avance de cocina sobre un pedido con PagoEfectivo); `backend/tests/integration/test_pago_tardio.py`, `test_cancelar_pedido_pagado_patch.py` (SQLite) | Repetir en una base aislada `_test` |
| ESC-23 | Cumple; validado en MySQL de desarrollo con filas propias; falta repetir en base aislada | `backend/scripts/verificar_reembolso_concurrente.py` (3 escenarios × 20 repeticiones); `backend/tests/integration/test_reembolso.py` (SQLite) | Repetir en una base aislada `_test` |
| ESC-22 | Cumple; validado en MySQL de desarrollo con filas propias; falta repetir en base aislada | `backend/scripts/verificar_cuentas_concurrentes.py`: 20 intentos simultáneos → 1 cuenta creada y 19 × 409; prueba de la rama del índice único (`docs/notas-divergencias-specs.md` §9); E2E `paso20-atencion-mesa` | Repetir en base aislada `_test`; no se midió el p95 ≤ 1.5 s de la respuesta |

**Notas.** (1) **Pytest corre sobre SQLite**, que ignora `SELECT … FOR UPDATE`: por eso la concurrencia real de ESC-13, 14, 15 y 22 se verifica solo con los scripts de `backend/scripts` (ver su `README.md`). (2) **ESC-16:** la medida habla de `integrations/`; en el código actual el adaptador de Mercado Pago vive en `modules/pagos/infrastructure/` y `app/integrations/` solo conserva fachadas, así que la medida real es "0 archivos modificados fuera de `modules/pagos/` y del frontend de pago". (3) **ESC-17:** la medida habla de `services.py`; los casos de uso están ahora en `application/service.py` de cada módulo. (4) La estructura de capas se verifica automáticamente (`tests/architecture`), lo que respalda RNF-12 pero no corresponde a un escenario numerado.

---

## 4. Escenarios

### 4.1 Rendimiento

#### ESC-01 · Carta en hora punta
| Parte | Valor |
|-------|-------|
| Fuente | 1 000 clientes conectados entre las 3 sedes |
| Estímulo | Abren la carta de su sede |
| Artefacto | Módulo Menú, API |
| Entorno | Operación normal, hora punta, caché activa |
| Respuesta | La carta se sirve desde Redis sin consultar MySQL |
| Medida | p95 ≤ 500 ms; tasa de acierto de caché ≥ 90 % |
| Tácticas | Caché por sede con TTL e invalidación (arch. §9), imágenes en Cloudinary/CDN |
| Trazabilidad | RNF-02, RF-MEN-01 |

#### ESC-02 · Creación de pedidos concurrentes
| Parte | Valor |
|-------|-------|
| Fuente | Clientes en hora punta |
| Estímulo | 50 pedidos por minuto entre las 3 sedes |
| Artefacto | Módulos Pedidos y Pagos, MySQL |
| Entorno | Carga objetivo (RNF-01) |
| Respuesta | Cada pedido se registra con precios congelados y queda listo para pagar |
| Medida | p95 ≤ 1.5 s; 0 pedidos perdidos; tasa de error < 1 % |
| Tácticas | Transacción única por pedido, índices por sede/estado, trabajo pesado al worker (arch. §6, §9) |
| Trazabilidad | RNF-02, RF-PED-03 |

#### ESC-03 · Estado del pedido en tiempo real
| Parte | Valor |
|-------|-------|
| Fuente | Personal de Cocina |
| Estímulo | Cambia un pedido a "En preparación" |
| Artefacto | Módulo Notificaciones, Socket.IO |
| Entorno | Carga objetivo, cliente conectado |
| Respuesta | El cliente y el administrador ven el nuevo estado sin recargar |
| Medida | ≤ 2 s entre el toque en el KDS y la actualización en pantalla del cliente (p95) |
| Tácticas | Salas por sede y por pedido, Redis como message queue de Socket.IO (arch. §7.2) |
| Trazabilidad | RNF-03, RF-PED-05, RF-NOT-02 |

### 4.2 Escalabilidad

#### ESC-04 · Pico de usuarios
| Parte | Valor |
|-------|-------|
| Fuente | Clientes (ej. promoción de fin de semana) |
| Estímulo | Los usuarios conectados suben de 200 a 1 000 en 10 minutos |
| Artefacto | Proceso web |
| Entorno | Producción con autoescalado habilitado |
| Respuesta | La plataforma agrega réplicas del backend sin intervención manual |
| Medida | Tasa de error < 1 % durante el pico; ESC-01 y ESC-02 se siguen cumpliendo |
| Tácticas | Backend sin estado, sesión en JWT, estado compartido en Redis/MySQL (arch. §9) |
| Trazabilidad | RNF-01, RNF-05 |

#### ESC-05 · Tiempo real con varias réplicas
| Parte | Valor |
|-------|-------|
| Fuente | Personal de Cocina conectado a la réplica A |
| Estímulo | Cambia el estado de un pedido cuyo cliente está conectado a la réplica B |
| Artefacto | Socket.IO, Redis |
| Entorno | 2 o más réplicas web activas |
| Respuesta | El evento llega al cliente aunque esté en otra réplica |
| Medida | 100 % de eventos entregados; se sigue cumpliendo ESC-03 |
| Tácticas | Redis pub/sub como message queue, transporte WebSocket directo (arch. §7.2) |
| Trazabilidad | RNF-03, RNF-05 |

### 4.3 Disponibilidad

#### ESC-06 · Caída de una réplica
| Parte | Valor |
|-------|-------|
| Fuente | Falla interna de la plataforma |
| Estímulo | Una réplica web se detiene |
| Artefacto | Proceso web |
| Entorno | Operación normal con ≥ 2 réplicas |
| Respuesta | Las demás réplicas atienden; los clientes Socket.IO se reconectan solos y resincronizan su estado |
| Medida | Reconexión ≤ 10 s; 0 pedidos perdidos |
| Tácticas | Backend sin estado, reconexión automática del cliente, MySQL como fuente de verdad |
| Trazabilidad | RNF-04 |

#### ESC-07 · Redis no disponible
| Parte | Valor |
|-------|-------|
| Fuente | Falla del servicio ElastiCache Valkey |
| Estímulo | Redis deja de responder |
| Artefacto | Caché, cola de pedidos |
| Entorno | Operación normal |
| Respuesta | Modo degradado: la carta se lee de MySQL, los pedidos y pagos se siguen guardando en MySQL; la comprobación de revocación del access token admite degradación hasta su vencimiento, el refresh se bloquea con 503 y el límite de login usa respaldo local por proceso; el KDS consulta MySQL y puede resincronizarse al recargar |
| Medida | 0 pedidos perdidos; la carta sigue respondiendo (p95 ≤ 2 s en modo degradado) |
| Tácticas | Redis no es fuente de verdad. La cola del KDS se consulta en MySQL (arch. §8.3; database §5). El cortocircuito limita la espera al fallar Redis ([análisis](../../docs/arquitectura/base-de-datos-y-cache.md#54-cuando-redis-cae)). |
| Trazabilidad | RNF-04 |

> El tiempo real (Socket.IO entre réplicas) y los límites de peticiones dependen de Redis. En modo degradado el KDS se actualiza al recargar. La sonda de disponibilidad devuelve 503 durante la caída y la sonda de proceso se mantiene disponible.

#### ESC-08 · Webhook de pago perdido
| Parte | Valor |
|-------|-------|
| Fuente | Mercado Pago |
| Estímulo | El pago se aprueba pero la notificación (webhook) nunca llega |
| Artefacto | Módulo Pagos, worker |
| Entorno | Operación normal |
| Respuesta | La tarea de conciliación consulta el pago a Mercado Pago y lo confirma |
| Medida | Pago confirmado ≤ 7 min después del cobro (5 min de espera + 2 min de ciclo de la tarea) |
| Tácticas | Webhook + conciliación periódica (ADR-06, arch. §8.2) |
| Trazabilidad | RF-PAG-04 |

### 4.4 Seguridad

#### ESC-09 · Acceso a datos de otra sede
| Parte | Valor |
|-------|-------|
| Fuente | Administrador de la Sede 1 (usuario autenticado) |
| Estímulo | Pide pedidos o productos enviando `sede_id=2` o el ID de un recurso de otra sede |
| Artefacto | API, RBAC |
| Entorno | Operación normal |
| Respuesta | El backend ignora el `sede_id` enviado y usa el del token; el recurso ajeno responde 403/404 |
| Medida | 0 datos de otra sede expuestos |
| Tácticas | `@same_sede`, filtro por sede en servicios (arch. §10) |
| Trazabilidad | RF-AUT-05, RNF-06 |

#### ESC-10 · Fuerza bruta en el login
| Parte | Valor |
|-------|-------|
| Fuente | Atacante externo |
| Estímulo | 100 intentos de login por minuto desde una misma IP |
| Artefacto | Módulo Auth |
| Entorno | Operación normal |
| Respuesta | Tras 5 intentos por minuto, el sistema responde 429 |
| Medida | 100 % de intentos por encima del límite bloqueados; usuarios legítimos de otras IP no afectados |
| Tácticas | Flask-Limiter con contador en Redis, IP real validada detrás de proxy y respaldo en memoria por proceso si Redis falla (arch. §9 y §10) |
| Trazabilidad | RNF-07 |

> **Nota:** el límite de 5 intentos de login por minuto (ESC-10) es una meta técnica propia del proyecto, no un requisito impuesto por el docente. Es un valor ajustable como parámetro de configuración (Flask-Limiter).

#### ESC-11 · Webhook falsificado
| Parte | Valor |
|-------|-------|
| Fuente | Atacante que conoce la URL del webhook |
| Estímulo | Envía un aviso de "pago exitoso" falso |
| Artefacto | Módulo Pagos |
| Entorno | Operación normal |
| Respuesta | El sistema verifica la firma (`x-signature`) y confirma consultando el pago a Mercado Pago antes de aceptarlo; al no validarse, lo rechaza |
| Medida | 0 pedidos pasan a cocina sin pago real |
| Tácticas | Verificación del webhook (arch. §8.2) |
| Trazabilidad | RNF-09 |

#### ESC-12 · Uso de token revocado
| Parte | Valor |
|-------|-------|
| Fuente | Tercero con un token copiado |
| Estímulo | Usa el token después de que el dueño cerró sesión |
| Artefacto | Módulo Auth |
| Entorno | Operación normal |
| Respuesta | El token se rechaza con 401 |
| Medida | 100 % de tokens revocados rechazados |
| Tácticas | Lista de revocación en Redis, JWT de vida corta (arch. §10) |
| Trazabilidad | RF-AUT-04 |

### 4.5 Integridad

#### ESC-13 · Eventos duplicados
| Parte | Valor |
|-------|-------|
| Fuente | Mercado Pago / tarea de conciliación |
| Estímulo | El mismo pago llega 2 o más veces (notificación repetida + conciliación) |
| Artefacto | Pagos, Inventario, Fidelización |
| Entorno | Operación normal |
| Respuesta | El pago se confirma una sola vez; el stock se descuenta una sola vez; los puntos se acreditan una sola vez |
| Medida | 0 duplicados |
| Tácticas | UQ en `webhook_eventos.evento_id`, `pagos.mp_payment_id`, `movimientos_inventario(insumo_id, pedido_id, tipo)` y `movimientos_puntos(pedido_id, tipo)` (database §3) |
| Trazabilidad | RNF-10 |

#### ESC-14 · Reservas simultáneas de la misma mesa
| Parte | Valor |
|-------|-------|
| Fuente | Dos clientes |
| Estímulo | Reservan en el mismo segundo la última mesa disponible para el mismo horario |
| Artefacto | Módulo Reservas, MySQL |
| Entorno | Operación normal |
| Respuesta | Una reserva se confirma; la otra recibe "sin disponibilidad" y la opción de lista de espera |
| Medida | 0 reservas cruzadas en la misma mesa |
| Tácticas | `SELECT … FOR UPDATE` por mesa y fecha (database §3.6) |
| Trazabilidad | RN-11 |

#### ESC-15 · Consumo simultáneo de stock
| Parte | Valor |
|-------|-------|
| Fuente | Varios pedidos pagados al mismo tiempo |
| Estímulo | Consumen el mismo insumo |
| Artefacto | Módulo Inventario |
| Entorno | Hora punta |
| Respuesta | Todos los descuentos se aplican sin perder ninguno; si el insumo no alcanza para otra unidad, el producto se marca agotado |
| Medida | `stock_actual` = stock inicial + suma de movimientos, siempre |
| Tácticas | `UPDATE … SET stock_actual = stock_actual - ?` atómico en la transacción (database §3.8) |
| Trazabilidad | RF-INV-03, RF-INV-05 |

#### ESC-22 · Dos mozos abren la misma mesa a la vez
| Parte | Valor |
|-------|-------|
| Fuente | Dos Mozos de la misma sede |
| Estímulo | Ambos tocan "Abrir cuenta" en la misma mesa Libre en el mismo segundo |
| Artefacto | Módulo Atención en mesa (`cuentas`), MySQL |
| Entorno | Operación normal, con 2 o más réplicas web activas |
| Respuesta | Se crea una sola cuenta `ABIERTA` y la mesa pasa a Ocupada; el segundo Mozo recibe 409 "la mesa ya tiene una cuenta abierta" e indicación de la cuenta existente. Ningún pedido queda en una cuenta duplicada |
| Medida | 0 mesas con más de una cuenta `ABIERTA`; en una prueba con 20 intentos simultáneos sobre la misma mesa se crea exactamente 1 cuenta y los otros 19 reciben 409; la respuesta al segundo Mozo llega en p95 ≤ 1.5 s |
| Tácticas | Bloqueo de fila: `SELECT … FOR UPDATE` sobre la fila de la mesa dentro de la transacción de apertura; índice único funcional `uq_cuenta_abierta_por_mesa` como última defensa (arch. §9, database §3.10 y §6) |
| Trazabilidad | RN-17, RF-MES-02, RNF-10 |

#### ESC-23 · Reembolso doble, contra una cancelación o con la pasarela lenta
| Parte | Valor |
|-------|-------|
| Fuente | Dos administradores (o un administrador y el cliente) sobre el mismo pago |
| Estímulo | Doble clic o dos peticiones simultáneas de reembolso, o un reembolso contra la cancelación del cliente, con Mercado Pago tardando 1 a 2 s |
| Artefacto | Módulo Pagos (`pagos`, `pedidos`), MySQL, pasarela de reembolso |
| Entorno | Operación normal; la pasarela responde lento pero dentro de su tiempo de espera |
| Respuesta | Se hace un solo reembolso: el segundo recibe 409 `YA_REEMBOLSADO` (o un error de estado 409/422 si perdió contra la cancelación) sin segunda llamada a la pasarela ni segundo evento; el stock y el cupón se revierten una sola vez; ningún cambio de estado del pedido se cuela a mitad del reembolso |
| Medida | En 20 repeticiones de cada escenario: 1 reembolso, 1 evento `pago_reembolsado`, 1 llamada a la pasarela, 0 interbloqueos |
| Tácticas | Orden de bloqueos fijo pago → pedido (`SELECT … FOR UPDATE`), idempotencia por estado persistido y clave de idempotencia derivada del pago, evento tras el commit (arch. «Reembolso de pagos») |
| Trazabilidad | RF-PAG-06, RN-05, RN-08, RNF-10 |

#### ESC-24 · Un pago se aprueba después de que el pedido expiró o se canceló
| Parte | Valor |
|-------|-------|
| Fuente | Mercado Pago (webhook o conciliación), el job de expiración y el personal |
| Estímulo | La aprobación de un pago llega al mismo tiempo que la expiración de 30 min, o después de cancelarse el pedido; o dos avisos de la misma aprobación; o el personal cancela un pedido ya pagado; o (V18c) dos devoluciones manuales del administrador cruzadas con la cancelación del cliente y el avance de cocina |
| Artefacto | Módulo Pagos y Pedidos (`pagos`, `pedidos`), MySQL, pasarela |
| Entorno | Operación normal, con 2 o más réplicas web activas y la pasarela lenta o caída |
| Respuesta | Gana una sola: o el pedido sigue vivo con el pago confirmado, o el pedido queda cancelado y el dinero se devuelve (sin stock, cocina ni correo); nunca «pagado sobre cancelado» sin devolver salvo que quede explícitamente «por devolver» con UNA alerta; un solo reembolso y un solo evento aunque lleguen varios avisos |
| Medida | En 20 repeticiones de cada escenario: 0 estados intermedios, 1 reembolso, 1 `pago_reembolsado`, 0 `pago_confirmado` en la ruta tardía, 0 interbloqueos |
| Tácticas | Orden único de bloqueos pago → pedido, expiración por pedido con revalidación bajo bloqueo, reembolso tras el commit con job de reintento y tope de intentos persistido, alerta única por UPDATE condicional |
| Trazabilidad | RF-PAG-06, RN-03, RN-05, RNF-10 |

#### ESC-25 · Calificaciones, recomendado y favoritos simultáneos
| Parte | Valor |
|-------|-------|
| Fuente | Dos o más peticiones del mismo usuario o del mismo administrador de sede |
| Estímulo | Dos calificaciones simultáneas del mismo usuario y producto; dos recomendados simultáneos de la misma sede y día; `PUT` y `DELETE` de favorito simultáneos del mismo par |
| Artefacto | Módulo Menú (`menu`), MySQL (claves únicas), caché de la carta |
| Entorno | Operación normal, con 2 o más réplicas web activas |
| Respuesta | Una sola fila por clave única; gana una de las peticiones (la última); ninguna responde 500; el estado final es coherente |
| Medida | En 20 repeticiones de cada escenario: 1 fila, valor final entre los enviados, 0 errores, 0 interbloqueos sin recuperar |
| Tácticas | Upsert de una sola sentencia sobre la clave única más reintento ante interbloqueo (`menu/infrastructure/upsert.py`); invalidación de la caché de la sede al calificar |
| Trazabilidad | RF-MEN-08, RF-MEN-09, RF-MEN-10, RN-14, RNF-10 |

### 4.6 Modificabilidad

#### ESC-16 · Cambio de pasarela o nuevo método de pago
| Parte | Valor |
|-------|-------|
| Fuente | Dueño del negocio |
| Estímulo | Pide agregar un método nuevo o cambiar de pasarela |
| Artefacto | Módulo Pagos |
| Entorno | Tiempo de desarrollo |
| Respuesta | El cambio se limita a una implementación de `PasarelaPago` en `integrations/`, su selección por configuración y al módulo Pagos |
| Medida | 0 archivos modificados fuera de `integrations/` y `modules/pagos/` (más el frontend de pago) |
| Tácticas | Interfaz `PasarelaPago` y adaptadores para servicios externos (ADR-08) |
| Trazabilidad | RNF-12 |

#### ESC-17 · Agregar un módulo nuevo
| Parte | Valor |
|-------|-------|
| Fuente | Desarrollador |
| Estímulo | Agrega un módulo nuevo que reacciona a pedidos (ej. recomendaciones) |
| Artefacto | Backend |
| Entorno | Tiempo de desarrollo |
| Respuesta | El módulo se suscribe a eventos existentes sin editar los módulos que los publican |
| Medida | 0 cambios en `services.py` de otros módulos |
| Tácticas | Bus síncrono `app/core/events.py` con publicación post-commit y aislamiento de errores de suscriptores (arch. §5.2, ADR-04) |
| Trazabilidad | RNF-12 |

### 4.7 Usabilidad

#### ESC-18 · Primer pedido desde el celular
| Parte | Valor |
|-------|-------|
| Fuente | Cliente nuevo, sin cuenta |
| Estímulo | Quiere pedir un plato desde su celular |
| Artefacto | Frontend cliente |
| Entorno | Pantalla de 360 px, conexión móvil |
| Respuesta | Elige sede, agrega al carrito, confirma como invitado y paga |
| Medida | ≤ 3 min y ≤ 5 pantallas desde la entrada hasta el pago confirmado |
| Tácticas | Compra como invitado, diseño responsivo (RF-AUT-06, RNF-11) |
| Trazabilidad | RNF-11 |

#### ESC-19 · Operación del KDS en hora punta
| Parte | Valor |
|-------|-------|
| Fuente | Personal de Cocina |
| Estímulo | Necesita avanzar un pedido mientras cocina |
| Artefacto | Panel de Cocina |
| Entorno | Tablet en la cocina, hora punta |
| Respuesta | Avanza el pedido con un solo toque; el texto se lee a distancia |
| Medida | 1 toque por cambio de estado; texto legible a 1.5 m |
| Tácticas | Tarjetas grandes, sin formularios (RF-KDS-03) |
| Trazabilidad | RNF-11 |

### 4.8 Observabilidad

#### ESC-20 · Error en producción
| Parte | Valor |
|-------|-------|
| Fuente | Backend o frontend |
| Estímulo | Ocurre una excepción no controlada |
| Artefacto | Todo el sistema |
| Entorno | Producción |
| Respuesta | El error se registra en Sentry con traza, ruta y usuario (sin datos sensibles); el usuario ve un mensaje genérico |
| Medida | Error visible en Sentry ≤ 1 min |
| Tácticas | Integración de Sentry, formato único de errores (arch. §7.1) |
| Trazabilidad | RNF-14 |

### 4.9 Portabilidad

#### ESC-21 · Entorno reproducible
| Parte | Valor |
|-------|-------|
| Fuente | Desarrollador o evaluador |
| Estímulo | Clona el repositorio en una máquina nueva |
| Artefacto | Configuración Docker |
| Entorno | Máquina con Docker instalado |
| Respuesta | Un solo comando levanta web, worker, MySQL y Redis con datos de ejemplo |
| Medida | ≤ 10 min hasta tener el sistema funcionando |
| Tácticas | Docker Compose, seed de datos (database §7) |
| Trazabilidad | RNF-15 |

---

## 5. Trazabilidad RNF → escenarios

| RNF | Escenarios |
|-----|-----------|
| RNF-01 Escalabilidad | ESC-02, ESC-04 |
| RNF-02 Rendimiento | ESC-01, ESC-02 |
| RNF-03 Tiempo real | ESC-03, ESC-05 |
| RNF-04 Disponibilidad | ESC-06, ESC-07 |
| RNF-05 Elasticidad | ESC-04, ESC-05 |
| RNF-06 Seguridad | ESC-09 |
| RNF-07 Rate limiting | ESC-10 |
| RNF-08 Validación | (cubierto en criterios de aceptación de `user-stories.md`) |
| RNF-09 Pagos | ESC-11 |
| RNF-10 Idempotencia | ESC-13, ESC-22 |
| RNF-11 Usabilidad | ESC-18, ESC-19 |
| RNF-12 Mantenibilidad | ESC-16, ESC-17 |
| RNF-13 OpenAPI | (entregable, no escenario) |
| RNF-14 Observabilidad | ESC-20 |
| RNF-15 Portabilidad | ESC-21 |
| RNF-16 Idioma y moneda | (restricción, no escenario) |

---

## 6. Compromisos (trade-offs)

| Decisión | Gana | Cede |
|----------|------|------|
| Caché de la carta con TTL de 5 min | Rendimiento (ESC-01) | Un cambio puede tardar en verse si falla la invalidación |
| Redis concentra caché, cola, eventos y límites | Simplicidad y costo | Redis es un punto sensible (ESC-07); se vigila el consumo en el plan gratuito |
| Monolito completo que escala en bloque | Simplicidad (1 desarrollador) | No se puede escalar solo el módulo más cargado |
| Conciliación periódica de pagos | Disponibilidad del flujo de pago (ESC-08) | Hasta ~7 min de espera en el peor caso |
| Límite de 5 intentos de login por minuto | Seguridad (ESC-10) | Un usuario legítimo que se equivoca mucho debe esperar |
| Bloqueo de fila al abrir una cuenta de mesa | Integridad: nunca dos cuentas abiertas en una mesa (ESC-22) | El segundo mozo espera unos milisegundos y recibe un 409 que debe resolver (unirse a la cuenta existente) |


## 7. Corrección de los controles de CI del Sprint 3

### Requisitos

- La auditoría de producción debe pasar y la de desarrollo debe conservar su política vigente. Resolver los avisos de las dependencias transitivas de Jest y de su instrumentación de cobertura sin actualizar las dependencias principales de la interfaz.
- Las pruebas de confirmación, consulta, cancelación y pago deben comprobar la interfaz vigente y conservar sus validaciones funcionales.
- Los escenarios de lista de espera deben usar turnos independientes y limpiar las reservas creadas incluso si una comprobación de la pantalla falla.

### Diseño

- Resolver `cross-spawn`, `glob` y `minimatch` mediante los overrides de npm y actualizar el lockfile. Usar una versión de `test-exclude` compatible con la API moderna de `glob`; el consumidor anterior requería la API de `glob@7`.
- Usar el identificador de reserva que ya expone la confirmación y el encabezado vigente de pago. Registrar la reserva de la lista de espera a partir de la respuesta de creación antes de las comprobaciones visuales. Ejecutar las pruebas solo con la guarda `raiz_andina_e2e` y la pasarela E2E existente.

### Tareas y criterios de aceptación

| Tarea | Criterio de aceptación |
| --- | --- |
| Regenerar el lockfile y verificar ambas auditorías | `npm ci`, `npm audit --omit=dev` y `npm run audit:dev` pasan sin cambiar la política. |
| Actualizar las pruebas de reserva y pago | Los cinco casos afectados pasan con las aserciones funcionales vigentes. El caso con HTTP 409 pasa en repeticiones consecutivas en la base de pruebas, sin ampliar esperas ni omitir escenarios. |
| Verificar Jest, Vite y CI | Jest con cobertura y la compilación pasan. El SHA publicado obtiene `CI required checks` aprobado con la promoción deshabilitada. |

## 8. Aceptación de la promoción coordinada

| Escenario | Resultado exigido |
| --- | --- |
| CI fallido, CI de otro SHA, intento repetido o SHA obsoleto | Bloqueo previo a publicar. La excepción solo admite el SHA vigente aprobado. |
| Autorización puntual tras fusionar un PR | La ejecución por `workflow_dispatch` usa la punta protegida. Los tres selectores coinciden con el SHA integrado y el primer CI del push ya aprobó. La ejecución reutiliza ese resultado. |
| Dos pushes durante una promoción | El primero conserva su fase crítica. La siguiente promoción vuelve a verificar la punta y las líneas base. |
| Esquema admitido y respaldo verificado | Se confirma la revisión real, se ejecuta una sola transición si corresponde y se valida el índice único antes de promover ECS. |
| Inspección y migración de Alembic | Ambas invocaciones puntuales de ECS llevan `assignPublicIp=ENABLED` y `RaizDiagnostico=alembic` con las subredes y los grupos autorizados. |
| Revisión desconocida, esquema parcial, incompatibilidad o fallo de migración | ECS y Pages conservan la publicación anterior. El informe conserva el estado de la tarea. |
| ECS reordena las variables de entorno | La comparación acepta el mismo conjunto de entradas por nombre si los nombres son únicos. Los cambios de valor, los duplicados y las diferencias en secretos siguen bloqueando la promoción. |
| Backend no saludable | Pages conserva su publicación. ECS solo se revierte con compatibilidad comprobada. |
| Pages falla o su publicación es incierta | Restaurar y comprobar Pages antes de revertir ECS. Si el resultado es incierto, detener la corrida y registrar el último estado seguro. |
| Publicación coordinada | Evidencia del SHA, CI, digest, revisiones ECS y Alembic e ID de Pages. Los componentes sin cambios conservan la versión vigente. |

### Aceptación de la ventana de checkout

- Un SHA distinto, una ruta de ingreso ambigua o una regla de otra corrida bloquean la transición.
- Los POST de creación reciben HTTP 503 con la marca de la ventana. Seguimiento, webhooks y otras operaciones conservan sus rutas.
- La reapertura requiere ECS saludable, los dos orígenes de Pages en la versión esperada y preflight CORS de `X-Seguimiento-Token`. En una reversión, se comprueba Pages antes de restaurar ECS. Si el estado es ambiguo, la barrera queda cerrada.
- El contrato de pagos conserva tarjeta y Yape para invitados y clientes autenticados, y rechaza un token inválido sin crear un cobro.
