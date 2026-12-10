# Raíz Andina — Especificaciones del Proyecto Integrador (IS488, G2)

**Curso:** Arquitectura de Software (IS488), grupo G2. Docente: Ing. Richard Zapata Casaverde.
**Autor:** Jhonatan Conde Taquiri (código 27221201), UNSCH.
**Modalidad:** proyecto individual, sustentado, plazo de 4 meses. El sistema debe ser escalable y desplegarse en un entorno de producción real, "como si se fuera a vender".
**Base de código:** se parte del repositorio `polleria-lena-carbon` (Leña y Carbón), renombrándolo y ampliándolo — no se construye desde cero. El código se trabaja con **Claude Code** (extensión en VS Code, usando el mismo plan Claude Pro), no con Cursor.
**Metodología:** Scrum (gestión del proyecto, adaptado a un desarrollador) + Spec-Driven Development (SDD, construcción dentro de cada sprint) — las correcciones y cambios se hacen primero en las especificaciones, y luego se implementan en el código. Nada de "vibe coding".

## Visión

Que Raíz Andina pueda vender, cobrar y atender a sus clientes en sus tres sedes con un sistema real, sin que las horas de mayor demanda la desborden.

## Actores (5)

1. **Cliente** — consulta la carta, arma pedidos, paga, reserva mesa, acumula puntos. No requiere cuenta obligatoria (puede comprar como invitado); con cuenta accede a historial, favoritos y fidelización.
2. **Personal de Cocina** — usa el Panel de Cocina (KDS). Cuenta **compartida por sede** (no una por cada cocinero).
3. **Administrador de Sede** — gestiona menú, pedidos, inventario y reservas de su propia sucursal. Puede haber varios administradores por sede.
4. **Súper Administrador** — supervisa y gestiona las tres sucursales de forma consolidada.
5. **Mozo** — atiende el salón de su sede: ve el estado de las mesas, abre cuentas, toma pedidos en mesa, entrega los pedidos y cierra la cuenta cobrando en efectivo o con tarjeta. Una cuenta por mozo, asignada a una sede (la crea el Súper Administrador). No ve reportes, inventario, cuentas de usuario ni otras sedes.

No existe rol de recepcionista separado. La entrega de delivery y recojo sigue a cargo del Administrador de Sede; la atención en mesa la cubre el Mozo.

Control de acceso: JWT con rol y `sede_id`; el backend filtra automáticamente los datos según ese rol (RBAC).

## Módulos (10) + componente transversal

1. **Menú Digital** — categorías: Platos Criollos, Chifas, Alitas, Tallarines, Caldos (solo Caldo de Gallina), Bebidas (incluye cerveza), Postres. Sin Platos Marinos ni Ensaladas. El administrador puede agregar platos/bebidas nuevas o de temporada (no lista fija) y sube sus propias fotos vía **Cloudinary**. Incluye: buscador y filtros, etiquetas (más vendido/nuevo/picante), plato recomendado del día, favoritos del cliente, calificación por estrellas.
2. **Pedidos** — carrito, delivery, recojo o en mesa (ver módulo 10), cola de pedidos (Redis), seguimiento en tiempo real, estimación de tiempo de entrega. Incluye: repetir pedido anterior, cancelación con ventana de tiempo (solo en estado "Recibido"), historial de pedidos, alerta al administrador si un pedido lleva mucho tiempo sin cambiar de estado.
3. **Pagos** — pasarela real **Mercado Pago** (tarjeta de crédito/débito y Yape para nuevos intentos, con consulta y conciliación de PagoEfectivo histórico). Incluye: reintento/consulta de estado ante fallos de webhook, comprobante digital, reembolsos desde el panel de administrador. Los pedidos en mesa se cobran al cerrar la cuenta, en efectivo o tarjeta (cobro presencial, sin Mercado Pago).
4. **Reservas de Mesas** — calendario de disponibilidad en tiempo real, asignación automática de mesa, confirmación automática, cancelación por tiempo límite, lista de espera, vista de reservas del día para el administrador.
5. **Fidelización** — puntos por compra, canje por cupones, niveles de cliente (Bronce/Plata/Oro) con beneficios crecientes.
6. **Inventario** — descuento automático de insumos por venta, alerta de stock mínimo, marcado automático de plato agotado cuando falta el insumo, historial de movimientos, reposición manual.
7. **Administración Multisede** — gestión y reportes consolidados de las 3 sedes, dashboard de ventas con gráficos, exportar reportes a PDF/Excel, registro de auditoría (quién hizo qué cambio y cuándo).
8. **Notificaciones en tiempo real** — WebSockets (Socket.IO), para pedidos, pagos y reservas.
9. **Panel de Cocina (KDS)** — tablero de estados (recibido → en preparación → listo → entregado), sin papel. La tarjeta muestra "Mesa N" en los pedidos en mesa.
10. **Atención en Mesa** — rol Mozo: estado de las mesas (Libre, Reservada, Ocupada), cuentas que agrupan los pedidos de una mesa, pedido en mesa que entra a cocina sin pago previo, aviso al Mozo cuando cocina marca Listo, entrega por el Mozo, cierre de cuenta con cobro presencial y reglas de convivencia con las reservas. Reutiliza las mesas de Reservas. Pedido por QR del cliente: 2.ª etapa (backlog).

**Autenticación y Seguridad** (transversal, no es módulo de negocio): login de los actores con cuenta (incluido el Mozo), JWT con expiración/renovación, recuperación de contraseña por correo, límite de peticiones (Flask-Limiter), validación estricta de datos.

## Arquitectura

Estilo: **monolito modular en capas**, arquitectura cliente-servidor. Una sola aplicación desplegada como unidad, organizada internamente en módulos independientes. **Real:** cada módulo se organiza en `domain`, `application`, `infrastructure` y `presentation` con una regla de dependencia verificada automáticamente en CI (ADR-14 en `architecture.md`).

- **Backend:** Python + Flask + SQLAlchemy + Flask-JWT-Extended.
- **Frontend:** React + Vite + Tailwind + GSAP/ScrollTrigger (efecto parallax en la carta).
- **Base de datos:** MySQL 8.0 en local y Amazon RDS MySQL 8.4 LTS para despliegue.
- **Caché, colas y Pub/Sub:** Amazon ElastiCache Valkey 9.0 en `cache.t4g.small`, con protocolo Redis sobre TLS.
- **Tiempo real:** Socket.IO.
- **Imágenes:** Cloudinary.
- **Pagos:** Mercado Pago.
- **Contenedores:** Docker + Docker Compose.
- **CI/CD (26/11/2026):** el [workflow de GitHub Actions](../../.github/workflows/ci.yml) define pytest, la verificación de arquitectura, Jest, build de frontend y Playwright, además de los artefactos `backend-coverage` y `frontend-coverage`. El flujo de CD para ECS Fargate y Cloudflare Pages queda definido en la [guía de despliegue](../../docs/despliegue.md) y pendiente de validación contra AWS.

Capas: Presentación (React) → Lógica de Negocio (API REST Flask) → Datos (MySQL); más una capa transversal de Caché y Mensajería (Redis) que absorbe los picos de tráfico.

Alta concurrencia: caché del menú, cola de pedidos, backend sin estado (stateless) que permite el autoescalado de la plataforma en la nube. Objetivo base de 500 a 1000 usuarios conectados a la vez entre las tres sedes, con validación ampliada hasta 2000 concurrentes en AWS.

## Infraestructura y despliegue

- Backend en **ECS Fargate ARM64** en `us-east-2`, con web, worker RQ, scheduler y tarea de migración independientes.
- Entrada web por **Application Load Balancer** y escalado web de **2 a 10 tareas** por **Application Auto Scaling**.
- Datos en **Amazon RDS MySQL 8.4 LTS**. Caché, colas y eventos en **Amazon ElastiCache Valkey 9.0** (`cache.t4g.small`). Ambos se ubican en subredes privadas.
- **GitHub Actions** orquesta **AWS CodeBuild**, que publica la imagen ARM64 en **Amazon ECR**.
- Frontend en **Cloudflare Pages**. Cloudflare conserva el dominio, DNS y HTTPS.
- Topología en el [modelo C4](../../docs/arquitectura/c4-despliegue.md). Capacidad, tamaños, cuotas y costos pendientes de validación.

## Producto Mínimo Viable (MVP)

El MVP cubre el flujo completo de un pedido: Autenticación, Menú Digital, Pedidos, Pagos (Mercado Pago) y Panel de Cocina, funcionando en las tres sedes. El resto de los módulos (Reservas, Fidelización, Inventario, Administración Multisede, Notificaciones completas, Atención en Mesa y todas las funciones extra listadas arriba) se construyen después, como incremento sobre ese núcleo ya probado.

## Pruebas

- Corte histórico del 07/11/2026: **914** pruebas backend (incluidas **3** de arquitectura) y **92** E2E sin `@mp`.
- Línea base del 26/11/2026: **2289** pytest en el [cierre de OpenAPI](../../docs/openapi/PROGRESO.md), **13** pruebas de arquitectura y **184** Jest, con **25,36 %** de líneas frontend ([informe](../../docs/evidencias/cobertura-frontend/RESUMEN.md)). La [línea base registrada](../../AGENTS.md) incluye **172** E2E sin `@mp` en local y **171** con una omitida en CI.
- [Cobertura de líneas del backend](../../docs/evidencias/cobertura-backend/RESUMEN.md): **95,55 % provisional** el 26/11/2026, con 3 errores entre 2289 casos. El **94,96 %** archivado corresponde a la corrida exitosa del 24/11/2026, de 1857 pruebas.
- Concurrencia real contra MySQL: scripts manuales en `backend/scripts` (ESC-05, 13, 14, 15 y 22); ver `quality-scenarios.md` para el estado de cada uno.
- Carga: **Locust**, corridas locales del 25 y 26/11/2026. E3-B llegó a 1000 usuarios y E4-A a 2000. Los [veredictos](../../docs/evidencias/carga/RESUMEN.md#6-veredictos-por-escenario-en-entorno-local) distinguen configuraciones y medidas pendientes.

## Estado actual de implementación

Corte actualizado al 26/11/2026. Véanse [requisitos](requirements.md#511-estado-de-implementación-fase-01-corte-07112026), [historias](user-stories.md), [escenarios](quality-scenarios.md) y [tareas técnicas con sus pruebas](tareas-tecnicas.md).

| Módulo | Estado |
|--------|--------|
| Autenticación y seguridad | Implementado (correo de recuperación en bandeja de desarrollo; SMTP pendiente) |
| 1. Menú Digital | Implementado: buscador y filtros, etiquetas, recomendado, favoritos y calificaciones, además de la carta por sede |
| 2. Pedidos | Implementado el flujo, incluida la repetición del pedido anterior (HU-23) |
| 3. Pagos | Implementados cobro en línea y presencial, webhook, conciliación, comprobante digital y reembolso en línea dentro del alcance de HU-30 |
| 4. Reservas de Mesas | Implementadas para invitado y cliente registrado, con anticipación, horario, avisos, llegada, No-show y lista de espera (HU-38) |
| 5. Fidelización | Implementado |
| 6. Inventario | Implementado |
| 7. Administración Multisede | Implementadas sedes, parámetros, auditoría y métricas del día, más [reportes por rango con gráficos y exportación PDF/Excel](../../docs/reportes-ventas.md) |
| 8. Notificaciones en tiempo real | Implementado (salas por sede, pedido, mozo y usuario) |
| 9. Panel de Cocina (KDS) | Implementado |
| 10. Atención en Mesa | Implementado; **pendiente** el pedido por QR (2.ª etapa) |

Fases de endurecimiento de calidad ya cerradas:

1. Socket.IO y seguridad de red: autorización de salas, tokens de seguimiento de invitado, Redis como *message queue* opcional, IP real de proxy confiable y resincronización.
2. Caché, reservas, pagos y Redis caído: carta por sede, reservas serializadas, conciliación idempotente y modo degradado.
3. Frontend usable: soporte móvil 360 px, accesibilidad, mensajes en español, flujo de invitado de cinco pantallas e historial en `/mi-cuenta`.
4. Modificabilidad: bus síncrono de eventos post-commit y pasarela intercambiable mediante `PasarelaPago`.
5. **Migración a Clean Architecture** (commits Clean 6.1 a 6.69): módulos con capas, `UnitOfWork`, reloj único America/Lima y prueba automática de dependencias sin excepciones heredadas.

OpenAPI documenta **144 operaciones** al 26/11/2026. La UI se sirve en `/apidocs/` al habilitarla y el [contrato JSON](../../docs/openapi/openapi.json) está en el repositorio.

Pendientes de producto y operación: los listados en la tabla anterior, verificación de Sentry y CD en producción, mediciones de carga aún pendientes y validación de ESC-14 y ESC-15 con concurrencia real en una base aislada.

## Fuera de alcance

- Aplicación móvil nativa (el sistema es una web responsiva).
- Automatización de compras a proveedores.
- Soporte a otros rubros de negocio.

## Documento de la propuesta

El documento formal de la propuesta (Word, formato APA, 7 páginas) ya está generado y entregado, con: requerimientos, alcance, actores, módulos, solución conceptual, arquitectura por capas, arquitectura de alta concurrencia, infraestructura, MVP, pruebas y conclusión.

> **Nota sobre pagos:** el documento formal entregado nombra Culqi como pasarela. El cambio a Mercado Pago se decidió después de la entrega (Culqi exige RUC de persona natural con negocio o de empresa, requisito que el proyecto académico no cumplía). El código aún no dependía de Culqi de forma real (todo mockeado en tests), así que el cambio no afecta trabajo ya construido.

## Trabajo en fases / chats separados

Este documento es la fuente de verdad para retomar el proyecto en cualquier chat nuevo dentro de este mismo Project de claude.ai. Al abrir un chat nuevo, basta con decir en qué fase se está trabajando (por ejemplo "Fase 2: Reservas y Fidelización") y pedir que se lea este documento del proyecto antes de continuar.
