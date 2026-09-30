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
3. **Pagos** — pasarela real **Mercado Pago** (tarjeta de crédito/débito, Yape, PagoEfectivo). Incluye: reintento/consulta de estado ante fallos de webhook, comprobante digital, reembolsos desde el panel de administrador. Los pedidos en mesa se cobran al cerrar la cuenta, en efectivo o tarjeta (cobro presencial, sin Mercado Pago).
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
- **Base de datos:** MySQL 8.0.
- **Caché y colas:** Redis (Upstash).
- **Tiempo real:** Socket.IO.
- **Imágenes:** Cloudinary.
- **Pagos:** Mercado Pago.
- **Contenedores:** Docker + Docker Compose.
- **CI/CD:** GitHub Actions. CI: en cada push se ejecutan pytest y Playwright, con Dockerfile y Docker Compose en el repositorio. CD: si las pruebas pasan, se construye la imagen Docker del backend y se actualiza Azure Container Apps (web y worker) automáticamente; el frontend se despliega con la integración Vercel–GitHub; Cloudflare queda delante.

Capas: Presentación (React) → Lógica de Negocio (API REST Flask) → Datos (MySQL); más una capa transversal de Caché y Mensajería (Redis) que absorbe los picos de tráfico.

Alta concurrencia: caché del menú, cola de pedidos, backend sin estado (stateless) que permite el autoescalado de la plataforma en la nube. Objetivo: 500–1,000 usuarios conectados a la vez entre las tres sedes.

## Infraestructura y despliegue

- Backend → **Azure Container Apps** (autoescala, nivel gratuito mensual).
- Base de datos → **Azure Database for MySQL** (gratis 12 meses).
- Caché/colas → **Upstash** (Redis serverless, gratis).
- Frontend → **Vercel** (gratis, CDN global).
- Capa de borde → **Cloudflare** (dominio `.com` con Cloudflare Registrar, DNS, HTTPS, protección DDoS/WAF y CDN) delante del frontend y de la API, por recomendación del docente. No cambia el resto de la infraestructura.

## Producto Mínimo Viable (MVP)

El MVP cubre el flujo completo de un pedido: Autenticación, Menú Digital, Pedidos, Pagos (Mercado Pago) y Panel de Cocina, funcionando en las tres sedes. El resto de los módulos (Reservas, Fidelización, Inventario, Administración Multisede, Notificaciones completas, Atención en Mesa y todas las funciones extra listadas arriba) se construyen después, como incremento sobre ese núcleo ya probado.

## Pruebas

- Unitarias e integración: **pytest**, con **914** pruebas backend pasadas en el corte del 07/11/2026 (incluidas **3** pruebas de arquitectura (`backend/tests/architecture`, regla de dependencias de Clean Architecture, también paso propio de CI)).
- E2E: Playwright, con **92** pruebas pasadas en escritorio y móvil 360 px, excluyendo los casos `@mp` como en CI. Los casos `@mp` (sandbox real de Mercado Pago) son opcionales y no bloquean CI.
- Concurrencia real contra MySQL: scripts manuales en `backend/scripts` (ESC-05, 13, 14, 15 y 22); ver `quality-scenarios.md` para el estado de cada uno.
- Carga: **Locust**, simulando 500–1,000 usuarios concurrentes. **Pendiente** (Fase 4).

## Estado actual de implementación

Corte del 07/11/2026. El detalle por requisito está en `requirements.md` §5.11, por historia en `user-stories.md`, por escenario en `quality-scenarios.md` y el avance cronológico en `raiz-andina-estado-proyecto.md`.

| Módulo | Estado |
|--------|--------|
| Autenticación y seguridad | Implementado (correo de recuperación en bandeja de desarrollo; SMTP pendiente) |
| 1. Menú Digital | Implementado el núcleo; **pendientes** buscador/filtros, etiquetas, recomendado del día, favoritos y calificaciones |
| 2. Pedidos | Implementado; **pendiente** repetir pedido anterior |
| 3. Pagos | Implementado el cobro con Mercado Pago, webhook, conciliación y cobro presencial; **pendientes** comprobante digital y reembolsos |
| 4. Reservas de Mesas | Implementado para invitado y cliente registrado (token de seguimiento, anticipación y horario de la sede, avisos en vivo, *Asistió* y No-show); **pendiente** la lista de espera |
| 5. Fidelización | Implementado |
| 6. Inventario | Implementado |
| 7. Administración Multisede | Implementado: sedes, parámetros, auditoría y métricas del día; **pendientes** gráficos, reportes por rango y exportación PDF/Excel |
| 8. Notificaciones en tiempo real | Implementado (salas por sede, pedido, mozo y usuario) |
| 9. Panel de Cocina (KDS) | Implementado |
| 10. Atención en Mesa | Implementado; **pendiente** el pedido por QR (2.ª etapa) |

Fases de endurecimiento de calidad ya cerradas:

1. Socket.IO y seguridad de red: autorización de salas, tokens de seguimiento de invitado, Redis como *message queue* opcional, IP real de proxy confiable y resincronización.
2. Caché, reservas, pagos y Redis caído: carta por sede, reservas serializadas, conciliación idempotente y modo degradado.
3. Frontend usable: soporte móvil 360 px, accesibilidad, mensajes en español, flujo de invitado de cinco pantallas e historial en `/mi-cuenta`.
4. Modificabilidad: bus síncrono de eventos post-commit y pasarela intercambiable mediante `PasarelaPago`.
5. **Migración a Clean Architecture** (commits Clean 6.1 a 6.69): módulos con capas, `UnitOfWork`, reloj único America/Lima y prueba automática de dependencias sin excepciones heredadas.

Pendientes mayores de producto y operación: los listados en la tabla anterior, más Sentry, OpenAPI, CD a Azure/Vercel, pruebas de carga y la validación de ESC-14 y ESC-15 con concurrencia real en una base aislada.

## Fuera de alcance

- Aplicación móvil nativa (el sistema es una web responsiva).
- Automatización de compras a proveedores.
- Soporte a otros rubros de negocio.

## Documento de la propuesta

El documento formal de la propuesta (Word, formato APA, 7 páginas) ya está generado y entregado, con: requerimientos, alcance, actores, módulos, solución conceptual, arquitectura por capas, arquitectura de alta concurrencia, infraestructura, MVP, pruebas y conclusión.

> **Nota sobre pagos:** el documento formal entregado nombra Culqi como pasarela. El cambio a Mercado Pago se decidió después de la entrega (Culqi exige RUC de persona natural con negocio o de empresa, requisito que el proyecto académico no cumplía). El código aún no dependía de Culqi de forma real (todo mockeado en tests), así que el cambio no afecta trabajo ya construido.

## Trabajo en fases / chats separados

Este documento es la fuente de verdad para retomar el proyecto en cualquier chat nuevo dentro de este mismo Project de claude.ai. Al abrir un chat nuevo, basta con decir en qué fase se está trabajando (por ejemplo "Fase 2: Reservas y Fidelización") y pedir que se lea este documento del proyecto antes de continuar.
