# Raíz Andina — Estado del proyecto

**Corte:** 07 de noviembre de 2026 (actualizado tras Clean 6.77)
**Estado actual:** MVP, cuatro bloques de endurecimiento de calidad, migración a Clean Architecture (Clean 6.1 a 6.69) y los módulos de Atención en mesa, Fidelización y Reportes implementados. Las especificaciones de `.kiro/specs` son la referencia de diseño; este archivo resume el avance verificable. Las divergencias entre spec y código están en `docs/notas-divergencias-specs.md`.

## Validación vigente

| Área | Resultado |
|------|-----------|
| Suite backend (pytest) | **914** pruebas pasadas (incluye las 3 de arquitectura) |
| Arquitectura (`backend/tests/architecture`) | **3** pruebas pasadas; **0** excepciones heredadas |
| E2E Playwright sin `@mp` (escritorio y móvil 360 px) | **92** pruebas pasadas |
| Build frontend | Correcto |
| Migración de base de datos (Alembic head) | `f2a8d6c4b917` (14 revisiones) |

## Historial de trabajo

| Bloque | Alcance | Commits |
|--------|---------|---------|
| Base (Fase 2) y pasos 15 a 20 | MVP importado; recuperación de contraseña, parámetros y auditoría; autorización de salas, Redis para Socket.IO, IP real de proxy y resincronización al reconectar | `1668231`, `6c81fce`, `6a0ea15`, `24ee10f`, `8a8e826`, `aa701bd` |
| Endurecimiento 2 — caché, reservas, pagos y Redis caído | Caché de carta por sede; serialización de reservas; conciliación idempotente; modo degradado | `eb3ae63`, `29e9fc2`, `b739313`, `ceedd2e` |
| Endurecimiento 3 — frontend | Móvil 360 px, accesibilidad, mensajes, recuperación al recargar, flujo de cinco pantallas, historial en Mi cuenta | `5ed53c6`, `d3c056d`, `36b4367`, `915c29d`, `9ad85f7`, `e839423`, `aae1716`, `38d98f0` |
| Endurecimiento 4 — modificabilidad | Bus de eventos post-commit y pasarela intercambiable | `e86c693`, `4ac41be` |
| Clean 6.1 a 6.45 | Migración gradual de los módulos del MVP a capas (45 commits, de `a91c7d2` a `6ec42ac`) | `a91c7d2` … `6ec42ac` |
| Clean 6.46 a 6.49 | Alerta de pedido demorado (HU-25): núcleo, persistencia, notificación y pantalla | `80ec62d`, `ab60d56`, `84ce3d2`, `b333649` |
| Clean 6.50 | Reloj único America/Lima | `0f963ae` |
| Clean 6.51 a 6.55 | Atención en mesa (rol Mozo) y HU-39 (*Asistió*/No-show) | `25ce81d`, `9b16e54`, `8a901bc`, `7622c09`, `3a326e1` |
| Clean 6.56 a 6.63 | Fidelización: esquema, puntos, cupones, catálogo, niveles y pantallas | `a117f5c`, `a935daa`, `4b84844`, `daf1cfb`, `71e58aa`, `91cc5ba`, `42395b3`, `1f8e8aa` |
| Clean 6.64 a 6.68 | Reportes y administración; retiro de la última excepción heredada | `ed83801`, `c058bb0`, `732f739`, `2d24dfa`, `b67f3a8` |
| Clean 6.69 | Dashboard: reservas por sede e ingresos solo con pago confirmado | `f593012` |
| Clean 6.70 y 6.71 | Reservas: anticipación mínima de 60 min y horario de atención de la sede (RN-12) | `b21b541`, `08b9431` |
| Clean 6.72 | Cuatro índices de rendimiento respaldados por `EXPLAIN` (migración `e4b7c1a9d305`) | `86e86ba` |
| Clean 6.73 a 6.77 | Reservas para invitado y registrado: esquema (`f2a8d6c4b917`), núcleo, endpoints con token, avisos en vivo (RF-NOT-04) y frontend | `84e6f55`, `d6240bc`, `897bda6`, `a335323`, `a745d98` |

## Estado por módulo

| Módulo | Estado | Evidencia principal |
|--------|--------|---------------------|
| Autenticación y seguridad | Implementado (SMTP real pendiente) | `modules/autenticacion`, `test_auth_routes.py` |
| Menú Digital | Núcleo implementado; buscador, etiquetas, recomendado, favoritos y calificaciones pendientes | `modules/menu`, E2E `paso09-menu-cliente` |
| Pedidos | Implementado; repetir pedido pendiente | `modules/pedidos`, E2E `paso10`, `recarga-pedido` |
| Pagos | Implementado (Mercado Pago, webhook, conciliación, cobro presencial); comprobante y reembolsos pendientes | `modules/pagos`, `test_pago_service.py` |
| Reservas | Implementado para invitado y registrado (token de seguimiento, "Mis reservas", avisos en vivo); lista de espera pendiente | `modules/reservas`, E2E `paso18-reservas-sede` y `paso22-reservas-invitado-registrado` |
| Atención en mesa | Implementado; pedido por QR (HU-58) fuera de alcance | `modules/atencion_mesa`, E2E `paso20-atencion-mesa` |
| Fidelización | Implementado | `modules/fidelizacion`, E2E `paso21-fidelizacion` |
| Inventario | Implementado | `modules/inventario`, E2E `paso17-inventario` |
| Reportes y administración | Sedes, parámetros, auditoría y métricas del día; reportes por rango y exportación pendientes | `modules/reportes`, `modules/sedes` |
| Notificaciones y KDS | Implementado | `modules/notificaciones`, `modules/cocina`, E2E `paso12-kds-cocina` |

> **Numeración de pasos.** La lista original de la Fase 3 (pasos 15 a 27) no está en este repositorio; los nombres de los E2E (`paso08` a `paso21`), los commits "Paso 15-20" y `backend/AUDITORIA.md` usan numeraciones que no coinciden entre sí. Por eso este estado se organiza por módulo y se respalda con archivos concretos, no con números de paso.

## Escenarios de calidad

Detalle y evidencia en `.kiro/specs/quality-scenarios.md`. **Cumplen con pruebas:** ESC-08, 09, 10, 11, 12, 16, 17. **Cumplen validados en MySQL de desarrollo con filas propias** (falta repetir en base aislada): ESC-13 y ESC-22. **Parciales:** ESC-01, 03, 05, 06, 07, 18, 19. **Pendientes:** ESC-02, 04, 14, 15, 20, 21.

## Pendientes

**Defectos del código frente a la spec**
- No existe la cola de pedidos en Redis (el KDS lee MySQL), el formato de error `{error:{code,message,details}}` ni OpenAPI.

**Funcionalidad no implementada**
- Menú: buscador y filtros, etiquetas, plato recomendado, favoritos, calificaciones (RF-MEN-06 a 10).
- Pedidos: repetir un pedido (RF-PED-09).
- Pagos: comprobante digital y reembolsos (RF-PAG-05 y 06); el consumidor de Fidelización de `pago_reembolsado` está listo, sin publicador.
- Reservas: lista de espera (RF-RES-05, HU-38), también para el invitado; incluye el aviso de mesa liberada de RF-NOT-04.
- Administración: gráficos, reportes por rango y exportación PDF/Excel (RF-ADM-02 a 04).
- Atención en mesa: pedido por QR e identificación del cliente en mesa (HU-58, RN-23); relevo de turno entre mozos.
- Correo: proveedor SMTP real.

**Calidad y operación (Fase 4)**
- Pruebas de carga y autoescalado (ESC-02, ESC-04), Sentry (ESC-20), arranque en 10 minutos con Docker (ESC-21), CD a Azure/Vercel y revisión de los diagramas C4.
- Ejecutar con concurrencia real en una base aislada: ESC-14 y ESC-15, y repetir ESC-13 y ESC-22; ejecutar y registrar el script de ESC-05.

**Notas de la base de desarrollo**
- Los E2E crean datos (clientes y pedidos de prueba y cupones de catálogo que se desactivan); la base de desarrollo acumula filas inactivas de prueba.

## Siguiente paso

Actualizar las especificaciones (Fase 01, en curso) y después decidir el orden de los pendientes: completar Pagos (comprobante y reembolsos) y los pendientes de Menú, y abordar la Fase 4.
