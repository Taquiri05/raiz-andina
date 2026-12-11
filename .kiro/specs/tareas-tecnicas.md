# Tareas técnicas realizadas · Raíz Andina

Inventario del cierre académico del Sprint 2 (26/11/2026). Las referencias de commits sitúan el trabajo en el historial. Las tareas de Swagger, Redis, Locust y Jest también se trazan por el árbol de trabajo y sus evidencias. Para los criterios de aceptación, véanse [las historias](user-stories.md) y [los escenarios](quality-scenarios.md).

| Funcionalidad | HU, RF o escenario | Tareas realizadas y rastro | Pruebas asociadas | Estado |
| --- | --- | --- | --- | --- |
| Autenticación y cuentas | HU-01–06, RF-AUT | Rutas de registro, sesión y recuperación, JWT y administración del personal. `b3163d0` para cuentas. | [Autenticación](../../backend/tests/integration/test_auth_routes.py), [usuarios](../../backend/tests/integration/test_usuarios_routes.py) | Implementado. SMTP de recuperación pendiente. |
| Sedes | HU-07, HU-48, RF-MEN-00, RF-ADM-01 | Selección y gestión de sedes, activación y portadas por sede. `3f0de1e` y `1f89ca3`. | [Rutas de sedes](../../backend/tests/integration/test_sede_routes.py) | Implementado. |
| Menú digital | HU-08–17, RF-MEN | Carta y categorías por sede, filtros, favoritos, calificaciones, recomendado y etiqueta de más vendido. `1f89ca3`, `72568ca`, `bbf622d`. | [Carta](../../backend/tests/integration/test_carta_routes.py), [recomendado](../../frontend/tests/recomendadoCarta.test.js) | Implementado en el alcance del incremento. Parallax en la cabecera. |
| Pedidos | HU-18–25, RF-PED | Carrito y checkout, tránsito de estados, seguimiento, historial, repetición y cancelación. `c0a83a0` para el flujo y la interfaz. | [Pedidos](../../backend/tests/integration/test_pedido_routes.py), [carrito](../../frontend/tests/carritoReglas.test.js) | Implementado. |
| Pagos y comprobantes | HU-26–30, RF-PAG, ESC-08 y ESC-11 | Integrar Mercado Pago, conciliar confirmaciones, generar comprobantes y gestionar reembolsos y devoluciones. `c0a83a0`, `6ba9436`. | [Pagos](../../backend/tests/integration/test_pago_routes.py), [comprobantes y correo](../../backend/tests/integration/test_comprobante.py) | Implementado en el alcance actual. Reembolso presencial pendiente. |
| Cocina / KDS | HU-31–33, RF-KDS | Consultar pedidos elegibles por sede en MySQL, avanzar estados y actualizar el tablero. `c0a83a0`, `7622c09`. | [Cocina](../../backend/tests/integration/test_cocina_routes.py) | Implementado. |
| Notificaciones | HU-34–35, RF-NOT, ESC-03 | Autorizar salas Socket.IO y emitir cambios y alertas operativas después del commit. `c0a83a0`. | [Socket.IO de pedidos](../../backend/tests/integration/test_pedido_socketio.py) | Implementado. Latencia bajo carga pendiente de medir. |
| Reservas | HU-36–37 y 39–40, RF-RES | Token de invitado, dueño registrado, disponibilidad, llegadas y No-show. `c0a83a0`. | [Reservas](../../backend/tests/integration/test_reservas_routes.py) | Implementado. |
| Lista de espera | HU-38, RF-RES-05 | Persistir solicitudes, calcular disponibilidad por franja, notificar y registrar conversión. `b156da0`. | [Lista de espera](../../backend/tests/integration/test_lista_espera.py) | Implementado. |
| Atención en mesa | HU-53–57, RF-MES | Abrir cuenta, añadir pedidos, enviar a cocina, registrar entrega y cerrar con cobro presencial. `7622c09`. | [Atención en mesa](../../backend/tests/integration/test_atencion_mesa.py) | Implementado. QR de HU-58 fuera del alcance. |
| Fidelización | HU-41–43, RF-FID | Acreditar y revertir puntos, configurar niveles y canjear cupones integrados al pedido. `af91368`. | [Eventos de puntos](../../backend/tests/integration/test_fidelizacion_eventos.py), [cupones](../../backend/tests/integration/test_fidelizacion_cupon_pedido.py) | Implementado. |
| Inventario | HU-44–47, RF-INV | Gestionar insumos y recetas, descontar stock por venta, registrar movimientos y exponer kardex. `47461ef`. | [Inventario y pagos](../../backend/tests/integration/test_inventario_pagos.py), [kardex](../../backend/tests/integration/test_inventario_kardex.py) | Implementado. |
| Administración y reportes | HU-49–50, RF-ADM-02–04 | Consultar ventas por rango y sede, mostrar desgloses y generar XLSX/PDF, con RQ y Redis para solicitudes largas. `6dff545`, `179fcd9`. | [API de reportes](../../backend/tests/integration/test_reportes_ventas.py), [dashboard](../../frontend/tests/reportesDashboard.test.js) | Funciones listadas implementadas. Estado de HU-49 y RF-ADM-02 en sus specs. |
| Auditoría | HU-51, RF-ADM-05 | Registrar operaciones y exponer filtros, detalle por acción y selector de usuario. `48437aa`. | [Auditoría](../../backend/tests/integration/test_auditoria.py) | Implementado. |
| Parámetros | HU-52, RF-ADM-06 | Consultar y editar parámetros con validación, alcance por sede y etiquetas legibles. `3f0de1e`. | [API de parámetros](../../backend/tests/integration/test_parametros_routes.py), [interfaz](../../frontend/tests/parametrosSistema.test.js) | Implementado. |
| Swagger / OpenAPI | RNF-13 | Anotar las rutas con YAML, servir Swagger UI y exportar el contrato de 144 operaciones. [Cierre](../../docs/openapi/PROGRESO.md). | [Swagger](../../backend/tests/integration/test_swagger.py) | Implementado. |
| Caché | RF-MEN-01, ESC-01 | Leer y cachear la carta por sede, invalidar al editar y conservar la lectura de MySQL en modo degradado. [Análisis](../../docs/arquitectura/base-de-datos-y-cache.md). | [Caché de carta](../../backend/tests/unit/test_cache_carta.py) | Implementado. La latencia se evalúa por configuración. |
| Cortocircuito de Redis | ESC-07 | Limitar tiempos de espera, abrir el circuito tras fallos y comprobar la recuperación. [Incidente y corrección](../../docs/notas-divergencias-specs.md#362-redis-caído-degradación-lenta-en-la-carga-r1-esc-07-corregido-en-parte-25112026). | [Cortocircuito](../../backend/tests/unit/test_cortocircuito_redis.py), [modo degradado](../../backend/tests/integration/test_redis_degradado.py) | Implementado. Persisten picos aislados sin causa confirmada. |
| Locust | ESC-01, ESC-02, ESC-04, ESC-07 y ESC-10 | Preparar escenarios y semillas aisladas. Ejecutar S0, E1–E4, R1, L1 y E3-B. `c093099` para pruebas de carga. | [Corridas y veredictos](../../docs/evidencias/carga/RESUMEN.md) | Ejecutado en local. Veredictos y escenarios pendientes en el informe. |
| Jest | HU-18, HU-19, RNF-08 | Migrar casos de Node, añadir reglas y componentes con dobles de HTTP, instrumentar JS/JSX y generar cobertura. | [Suites](../../frontend/jest.config.cjs), [informe](../../docs/evidencias/cobertura-frontend/RESUMEN.md) | Implementado. |
| CI/CD | RNF-12, RNF-15, ESC-21 | Automatizar pytest, reglas de arquitectura, Jest, build y E2E. Configurar artefactos de cobertura. `e2f0538`, `c093099` para la base del flujo. | [Workflow de CI](../../.github/workflows/ci.yml) | CI configurada. Despliegue automático pendiente de verificación. |

## CI/CD coordinado del Sprint 3

- [x] Validar el SHA de CI, el primer intento, la rama protegida, la exclusión de promociones independientes y la autorización excepcional.
- [x] Verificar la imagen por digest, el esquema y recuperación en RDS, la compatibilidad con las versiones anteriores y la estabilidad de ECS antes de Pages.
- [x] Ensayar localmente el éxito, bloqueos y secuencias de reversión con proveedores simulados.
- [ ] Confirmar con los responsables de AWS y GitHub las condiciones pendientes y habilitar los interruptores solo en una autorización posterior.

### Primera transición de checkout

- Verificar el contrato histórico y la persistencia del token por origen.
- Integrar cierre selectivo, comprobación de CORS y reapertura en el CD coordinado.
- Simular éxito, restauración y resultado ambiguo, y validar tarjeta y Yape con dobles.
