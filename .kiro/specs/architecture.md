# architecture.md — Raíz Andina

**Sistema Integral de Pedidos y Gestión — Cadena Raíz Andina (3 sedes, Ayacucho)**
Curso: Arquitectura de Software (IS488, G2) · Autor: Jhonatan Conde Taquiri (27221201) · Metodología: Scrum + SDD

> Este documento define **cómo** se organiza el sistema para cumplir `requirements.md`. El modelo de datos está en `database.md`; los atributos de calidad medibles, en `quality-scenarios.md`; los [diagramas C4 de la entrega](../../docs/arquitectura/c4-despliegue.md), en la sección 14.

> **Actualización de la Fase 01 (corte 07/11/2026).** Este documento se contrastó con el código (Clean 6.1 a 6.69). Donde la spec y el código divergen, la spec adopta lo implementado y lo indica con **Real:**; lo que sigue sin construirse se conserva como requisito y se marca **Pendiente**. Las divergencias detalladas están en `docs/notas-divergencias-specs.md`.

---

## 1. Analogía rápida

Raíz Andina funciona como un **mercado de Ayacucho con un solo local grande pero bien dividido en puestos**: cada puesto (módulo) tiene su propio mostrador, su almacén y su vendedor, pero todos están bajo el mismo techo, con la misma puerta y la misma administración. Si un puesto necesita algo de otro, lo pide por el mostrador, no se mete a su almacén. Eso es un **monolito modular**: una sola aplicación, pero con divisiones internas claras.

---

## 2. Drivers arquitectónicos

Lo que más pesa al decidir la arquitectura:

| Driver | Origen | Implicancia |
|--------|--------|-------------|
| 500–1 000 usuarios simultáneos, picos en horas punta | RNF-01, RNF-02 | Caché de la carta, cola de pedidos, backend sin estado y autoescalable |
| Estado del pedido en tiempo real (≤ 2 s) | RNF-03, RF-NOT | WebSockets (Socket.IO) con salas por sede |
| Pagos reales con confirmación asíncrona | RF-PAG, RNF-09, RNF-10 | Webhook verificado e idempotente + conciliación en segundo plano |
| Aislamiento de datos por sede | RF-AUT-05, RN-01 | RBAC con `rol` + `sede_id` aplicado en el backend |
| Proyecto individual, 4 meses | RES-08 | Un solo despliegue, una sola base de código; nada de microservicios |
| Crecer del MVP a 10 módulos sin reescribir | Sección 9 de requirements | Módulos con fronteras y dependencias explícitas |
| Atención en salón: cobro al final y varios mozos sobre las mismas mesas | RF-MES, RN-03 (excepción), RN-17, RN-21 | Cuenta por mesa, pago diferido solo para `EN_MESA`, bloqueo de fila al abrir cuenta (ADR-13) |

---

## 3. Estilo arquitectónico

**Monolito modular en capas, cliente-servidor** (RES-06).

- **Cliente-servidor:** el navegador (React) consume una API REST y un canal Socket.IO expuestos por el servidor Flask.
- **En capas:** Presentación → Lógica de Negocio → Datos, más una capa transversal de Caché y Mensajería.
- **Modular:** el backend se divide en módulos de negocio independientes que se despliegan juntos como una sola unidad.

### ¿Por qué no microservicios?

| Criterio | Monolito modular | Microservicios |
|----------|------------------|----------------|
| Esfuerzo para 1 persona en 4 meses | Bajo | Alto (N servicios, N despliegues, red entre ellos) |
| Transacciones (pedido + pago + stock) | Una transacción de BD | Sagas / consistencia eventual |
| Escalar ante picos | Réplicas del monolito completo (suficiente para 1 000 usuarios) | Escalado fino por servicio (no necesario a esta escala) |
| Migrar a futuro | Posible: cada módulo ya tiene frontera clara | — |

Decisión: monolito modular. Si algún día un módulo necesita escalar por separado, su frontera ya está definida para extraerlo.

---

## 4. Vista lógica — capas

```mermaid
flowchart TB
    subgraph P["Capa de Presentación — React + Vite + Tailwind"]
        UIc[Web Cliente]
        UIa[Panel Administrador / Súper Admin]
        UIk[Panel de Cocina KDS]
        UIm[Panel del Mozo]
    end
    subgraph N["Capa de Lógica de Negocio — Flask API REST + Socket.IO"]
        API[Rutas / Controladores]
        SRV[Servicios de dominio por módulo]
        RT[Gateway de tiempo real]
    end
    subgraph D["Capa de Datos"]
        ORM[SQLAlchemy - Repositorios]
        DB[(RDS MySQL 8.4 LTS)]
    end
    subgraph T["Capa transversal — Caché y Mensajería"]
        R[(ElastiCache Valkey 9.0)]
    end
    P -- HTTPS / JSON --> API
    P <-- WebSocket --> RT
    API --> SRV --> ORM --> DB
    SRV <--> R
    RT <--> R
```

| Capa | Responsabilidad | No debe |
|------|-----------------|---------|
| Presentación | Mostrar datos, capturar acciones, validar formato básico | Contener reglas de negocio ni decidir permisos |
| Rutas / Controladores | Recibir la petición, validar entrada (esquemas), verificar rol, llamar al servicio, responder JSON | Acceder a la BD directamente |
| Servicios | Aplicar reglas de negocio (RN-xx), coordinar transacciones, emitir eventos | Conocer detalles HTTP |
| Repositorios / Modelos | Leer y escribir en MySQL | Aplicar reglas de negocio |
| Caché y Mensajería | Caché de lectura, bus de eventos Socket.IO, límites de peticiones, revocación de tokens (y, según el diseño, la cola de pedidos: ver §8.3) | Ser fuente de verdad (la verdad está en MySQL) |

### 4.1 Capas internas de cada módulo (Clean Architecture)

**Real.** Dentro de cada módulo, las capas anteriores se concretan en cuatro carpetas con una regla de dependencia que apunta hacia adentro (ADR-14):

| Capa | Contiene | Puede importar | No puede importar |
|------|----------|----------------|-------------------|
| `domain` | Reglas puras, estados, validaciones | Solo la librería estándar y `app.core.domain` | Flask, SQLAlchemy, marshmallow, Redis, RQ, Socket.IO, Cloudinary, `requests`, ni `app.models`, `app.routes`, `app.services`, `app.integrations`, `app.extensions` |
| `application` | Casos de uso (`service.py`), puertos como `Protocol` (`ports.py`), `UnitOfWork`, reloj (`Clock`) | `domain` y `app.core.application` | Los mismos frameworks y capas externas de arriba |
| `infrastructure` | Repositorios SQLAlchemy, adaptadores de Redis, Mercado Pago, Cloudinary, Socket.IO; implementan los puertos | `domain`, `application`, `app.models` | `presentation` |
| `presentation` | Blueprints, esquemas de entrada, tareas RQ, suscriptores de eventos; adaptan HTTP/RQ a los casos de uso | `application` y `bootstrap` | Modelos y adaptadores directamente |

Cada módulo tiene un `bootstrap.py` (composition root) que arma el caso de uso con sus adaptadores. Evidencia: `backend/app/modules/*/`, `backend/tests/architecture/test_clean_dependencies.py`.

---

## 5. Módulos del backend

### 5.1 Estructura de carpetas

**Real** (comprobado en `backend/app/`). El árbol de la versión inicial (`routes.py`/`services.py`/`models.py` por módulo, `core/security.py`, `jobs/` única) se reemplazó por la organización en capas:

```
backend/
├── app/
│   ├── __init__.py            # create_app(): registra blueprints, extensiones y Socket.IO
│   ├── bootstrap.py           # composition root del núcleo (reloj, publicador de eventos, UnitOfWork)
│   ├── extensions.py          # db, jwt, limiter, socketio, redis (con modo degradado)
│   ├── core/                  # transversal con las mismas capas
│   │   ├── domain/            # tiempo.py (reloj America/Lima), errores, auditoría, eventos
│   │   ├── application/       # Clock, UnitOfWork, eventos, auditoría (puertos)
│   │   ├── infrastructure/    # SystemClock, UnitOfWork SQLAlchemy, bus de eventos
│   │   ├── events.py          # bus síncrono en proceso (subscribe / publish)
│   │   └── auditoria.py
│   ├── modules/
│   │   ├── autenticacion/     # Autenticación y seguridad (antes "auth")
│   │   ├── sedes/             # Sedes y parámetros
│   │   ├── menu/              # Menú Digital (carta, categorías, caché, Cloudinary)
│   │   ├── pedidos/           # Pedidos, alerta de demora, historial
│   │   ├── pagos/             # Pagos (Mercado Pago, conciliación, webhook)
│   │   ├── cocina/            # KDS
│   │   ├── reservas/          # Reservas y mesas (modelo `mesa`)
│   │   ├── atencion_mesa/     # Cuentas, pedidos en mesa, cobro presencial (rol MOZO)
│   │   ├── fidelizacion/      # Puntos, niveles, cupones
│   │   ├── inventario/        # Insumos, recetas, movimientos, incidentes
│   │   ├── reportes/          # Dashboard y consultas administrativas de lectura
│   │   └── notificaciones/    # Socket.IO (salas y emisión)
│   ├── models/                # Capa ORM compartida (solo la usa `infrastructure`, `seed.py` y las pruebas)
│   ├── routes/ services/ integrations/ compat/   # Fachadas de compatibilidad (ver §5.4)
│   ├── jobs/                  # Entradas heredadas de tareas RQ (pagos y pedidos)
│   └── utils/ schemas/ sockets.py
├── scheduler.py               # registra y transfiere las tareas periódicas a RQ
├── worker.py                  # proceso worker (mismo código)
├── seed.py                    # datos de demostración
├── run.py / Procfile          # entrada del proceso web
├── scripts/                   # verificaciones de concurrencia manuales (ESC-05, 13, 14, 15, 22)
├── migrations/                # Alembic (12 revisiones, head d8c3f5a1b7e9)
└── tests/ (unit, integration, architecture)
```

Forma interna de cada módulo (**Real**):

```
modules/pedidos/
├── domain/            # reglas puras
├── application/       # casos de uso + ports.py (Protocol)
├── infrastructure/    # repositorios / adaptadores
├── presentation/      # rutas, esquemas, jobs, suscriptores
└── bootstrap.py       # composition root
```

> **Pendiente:** `app/integrations/` conserva `mercadopago.py`, `pasarela_pago.py` y `mailer.py` como fachada de compatibilidad; el adaptador real de pagos vive en `modules/pagos/infrastructure/`. Cloudinary vive en `modules/menu/infrastructure/`. No hay adaptador SMTP: `autenticacion/infrastructure/mailer.py` deposita el correo en una lista de Redis (bandeja de desarrollo, `GET /api/auth/correos/ultimo`); el proveedor SMTP sigue pendiente (§15).

### 5.2 Reglas de dependencia entre módulos

1. Un módulo **solo** usa otro a través de su `services.py` (su "mostrador"). Nunca importa `models.py` ajenos para escribir.
2. Dependencias **síncronas** solo cuando la operación necesita la respuesta en el momento (ej. Pedidos pregunta a Menú el precio actual).
3. Reacciones **secundarias** se hacen por **eventos de dominio** (ej. al confirmarse un pago, Inventario descuenta stock sin que Pagos sepa que Inventario existe).
4. No se permiten ciclos de dependencia síncrona.
5. `core/` e `integrations/` pueden ser usados por todos; ellos no dependen de ningún módulo.
7. **Regla de dependencia por capas (Real).** `domain` ← `application` ← `infrastructure`/`presentation`; las capas internas no importan frameworks ni las capas externas. Un módulo usa a otro solo por un **puerto** definido en su `application` (por ejemplo, Pedidos accede a Fidelización mediante `PuertoCupones`, con adaptador en `pedidos/infrastructure/cupones.py`; para repetir un pedido (HU-23), Pedidos define `ConsultaProductosMenu` en `pedidos/application/ports.py`, con adaptador en `pedidos/infrastructure/repetir.py` que delega en la consulta de solo lectura de Menú, `menu/bootstrap.py::crear_consulta_productos`, una sola consulta `WHERE id IN (...)` sin N+1, que ya trae nombre, precio, banderas e `imagen_url`).
8. **Prueba automática (Real).** `backend/tests/architecture/test_clean_dependencies.py` analiza los `import` con el AST y falla ante una violación; no arranca Flask, base de datos ni Redis. La lista de excepciones heredadas `legacy_exceptions.py` está **vacía** (máximo permitido: 0). La prueba corre como paso propio de CI ("Check Clean Architecture dependencies" en `.github/workflows/ci.yml`) antes de la suite completa.
9. **UnitOfWork y eventos (Real).** Los casos de uso que escriben usan un `UnitOfWork` (`SqlAlchemyUnitOfWork`); los eventos se acumulan en `AfterCommitEvents` y se publican **solo después del commit**.
6. **Propiedad de las mesas:** el modelo `mesas` (y su `estado`) es de `reservas`. `atencion_mesa` nunca lo escribe: cambia el estado llamando a `reservas.services` (ocupar / liberar). Reservas decide la disponibilidad con su propia columna `estado`, por lo que **no depende** de `atencion_mesa` y no hay ciclo.

### 5.3 Mapa de dependencias

| Módulo | Llama (síncrono) a | Publica eventos | Escucha eventos |
|--------|--------------------|-----------------|-----------------|
| auth | — | `usuario.registrado` | — |
| sedes | — | `parametro.actualizado` | — |
| menu | sedes | `producto.actualizado` | `insumo.agotado`, `insumo.repuesto` |
| pedidos | menu, sedes, fidelizacion (validar cupón) | `pedido.creado`, `pedido.estado_cambiado`, `pedido.cancelado`, `pedido.enviado_cocina` | `pago.confirmado`, `pago.reembolsado` |
| pagos | pedidos (monto), integrations.mercadopago | `pago.confirmado`, `pago.fallido`, `pago.reembolsado` (el cobro presencial **no** publica `pago.confirmado`: el stock ya se descontó al enviar a cocina) | `pedido.cancelado` |
| cocina | pedidos | — | `pedido.estado_cambiado`, `pedido.enviado_cocina` |
| reservas | sedes | `reserva.creada`, `reserva.cancelada`, `mesa.liberada`, `mesa.estado_cambiado` | — |
| atencion_mesa | pedidos (crear/enviar pedido en mesa), pagos (cobro presencial), reservas (estado de mesa), menu (carta), sedes | `cuenta.abierta`, `cuenta.cerrada` | `pedido.cancelado` (recalcula el total de la cuenta) |
| fidelizacion | — | `nivel.cambiado` | `pedido.estado_cambiado` (Entregado), `cuenta.cerrada` (puntos de pedidos en mesa con cliente identificado), `pago.reembolsado` |
| inventario | menu (recetas) | `insumo.bajo_minimo`, `insumo.agotado`, `insumo.repuesto` | `pago.confirmado` (delivery/recojo), `pedido.enviado_cocina` (en mesa), `pedido.cancelado` (pedido en mesa ya enviado: revierte el stock) |
| reportes | lectura de pedidos, pagos, sedes | — | — |
| notificaciones | — | — | todos los eventos visibles al usuario (incluye `mesa.estado_cambiado` y el aviso de *Listo* al Mozo) |

> **Nombres reales de eventos (Real).** La tabla anterior usa nombres con punto (`pedido.creado`). El código usa **snake_case**: `pedido_creado`, `pedido_estado_cambiado`, `pago_confirmado`, `pedido_enviado_cocina`, `pedido_demorado`, `pedido_vencido_cancelado`, `cuenta_abierta`, `cuenta_actualizada`, `cuenta_cerrada`, `mesa_estado_cambiado`, `puntos_acreditados`, `nivel_cambiado`, `inventario_stock_bajo`, `inventario_incidente_stock` (suscriptores en `notificaciones/bootstrap.py` y `fidelizacion/presentation/eventos.py`). `pago_reembolsado` tiene consumidor (Fidelización) pero **ningún módulo lo publica todavía** (RF-PAG-06 pendiente). Los eventos `producto.actualizado`, `usuario.registrado`, `parametro.actualizado`, `reserva.creada`, `reserva.cancelada` y `mesa.liberada` **no se verificaron** como eventos de dominio y se conservan como diseño.

**Bus de eventos:** el sistema implementa un bus **síncrono en proceso** en `app/core/events.py`. Los servicios publican `pedido_creado`, `pedido_estado_cambiado` y `pago_confirmado` únicamente **después del commit** de la transacción. Los suscriptores se ejecutan en la misma petición; si alguno falla, el error se registra y no revierte ni rompe la operación ya confirmada. La emisión Socket.IO de los cambios de estado es un suscriptor de `pedido_estado_cambiado`, por lo que Pedidos y Pagos no conocen a sus consumidores.

**Publicación (Real).** `publish` (`app/core/events.py`) entrega una copia del payload a cada suscriptor y registra la excepción de uno que falle sin interrumpir a los demás. Los casos de uso registran `DomainEvent` en el `UnitOfWork` y `AfterCommitEvents` los despacha tras el commit (`core/application/uow.py`, `core/infrastructure/sqlalchemy/uow.py`).

**Pasarelas de pago:** Pagos depende del protocolo `PasarelaPago`, no del SDK ni de los tipos de Mercado Pago. La implementación se resuelve desde `integrations/` mediante `PAGO_GATEWAY_CLASS` (por defecto, `MercadoPagoPasarela`); una nueva pasarela implementa crear pago, consultar estado y verificar webhook sin modificar el servicio de pagos.

### 5.4 Fachadas de compatibilidad (Real)

Se conservaron, sin reglas nuevas, `app.services.*`, `app.integrations.*`, `app.routes.*` (fachadas de una línea hacia `modules/*/presentation`, salvo `dev_routes.py`) y `app.compat`. Solo `auditoria_service` y `takeaway_service` tienen consumo de producción; el resto lo usan pruebas. `app.models` no es una fachada: es la capa ORM compartida. Detalle en `docs/notas-divergencias-specs.md` §12.3.

---

## 6. Procesos en ejecución

Un solo código, dos tipos de proceso:

| Proceso | Qué hace | Escala |
|---------|----------|--------|
| **web** | API REST + Socket.IO | Horizontal (N réplicas, sin estado) |
| **worker** | Tareas en segundo plano y programadas (ver tabla) | 1 réplica (suficiente para la carga objetivo) |

Tareas del worker en la cola `default` de **RQ**. El proceso independiente `backend/scheduler.py` registra siete tareas con intervalos y un cron diario. Cada transferencia de una ocurrencia periódica guarda el siguiente vencimiento en la misma transacción Redis. Las exportaciones se encolan bajo demanda y los reintentos diferidos de RQ los gestiona el worker.

| Tarea | Frecuencia | Requisito |
|-------|------------|-----------|
| Cancelar pedidos sin pago confirmado (**excluye** `EN_MESA`) | cada 1 min | RN-03 |
| Conciliar pagos pendientes con Mercado Pago (solo `canal = ONLINE`) | cada 2 min | RF-PAG-04 |
| Alertar pedidos demorados (en mesa: desde que se envían a cocina); idempotente por `pedido_alertas_demora` | cada 1 min | RF-PED-11 |
| Cancelar reservas no presentadas (No-show = reserva `cancelada`) | cada 1 min | RF-RES-04 |
| Lista de espera: expirar avisos vencidos y entradas sin margen, y avisar donde haya mesa libre (red de seguridad de los eventos) | cada 1 min | RF-RES-05 |
| Liberar mesas ocupadas por una reserva *Asistió* sin cuenta abierta (vive en `atencion_mesa`, que conoce las cuentas) | cada 1 min | RN-20 |
| Recalcular niveles de fidelización y vencer cupones | diario 03:00 Lima = cron `0 8 * * *` en UTC (`rq-scheduler` interpreta el cron en UTC; Lima no tiene horario de verano) | RN-09 |
| Enviar correos (recuperación, comprobante) | bajo demanda. **Pendiente:** hoy el correo de recuperación se deposita en una bandeja de Redis de desarrollo; el comprobante no existe | RF-AUT-07, RF-PAG-05 |
| Generar exportaciones PDF/Excel pesadas | bajo demanda | RF-ADM-04 |

---

## 7. Comunicación

### 7.1 API REST

- Prefijo: **Real: `/api/…` (sin `/v1`)**. Decisión de diseño: una sola versión de la API, servida por blueprints con `url_prefix="/api/…"`. Las operaciones habituales responden JSON. Las descargas de comprobantes y reportes sirven PDF o XLSX, según la ruta y el formato solicitado. HTTPS es obligatorio en producción.
- Recursos en plural y en español, por ejemplo `/sedes`, `/platillos`, `/pedidos`, `/reservas`, `/inventario/insumos`, `/mesas`, `/cuentas`.
- Recursos por sede como filtro, por ejemplo `GET /api/platillos?sede_id=2`. En las operaciones restringidas a una sede, el alcance de ADMIN_SEDE y COCINA se determina con la sede del token.
- Paginación: `?page=1&per_page=20` (**Real:** la auditoría usa `page`/`per_page` y el historial de pedidos `pagina`/`por_pagina`; no hay paginación uniforme, pendiente de homogeneizar). Formato de error único (**Pendiente de homogeneización:** hoy las rutas responden `{"error": "mensaje"}`, y algunas añaden `codigo` o `campo`; el requisito se mantiene):

```json
{ "error": { "code": "PEDIDO_NO_CANCELABLE", "message": "Solo se cancela en estado Recibido", "details": {} } }
```

- Códigos: 200/201 éxito · 400 validación · 401 sin token · 403 rol/sede no permitido · 404 · 409 conflicto de estado · 422 regla de negocio · 429 límite de peticiones.
- **Orden de validación de `POST /api/pedidos` (Real):** esquema (400) → sede desactivada (409, `codigo: "SEDE_INACTIVA"`, el mismo cuerpo que `GET /api/pedidos/{id}/repetir`) → productos (422) → cupón → creación. La regla vive una sola vez en `pedidos/domain/sede.py` y se lee por el puerto `ConsultaSedePedidos`. Se acepta la carrera de una sede desactivada entre la validación y el insert. Los errores de dominio de Pedidos llevan `codigo` solo cuando el cliente debe distinguirlos; el formato común `{error:{code,message,details}}` sigue pendiente.
- Documentación OpenAPI con Flasgger (RNF-13). Swagger UI en `/apidocs/` cuando se habilita, con [144 operaciones exportadas](../../docs/openapi/openapi.json) al 26/11/2026.

**Endpoints reales por módulo** (`url_prefix` de cada blueprint; no exhaustivo):

| Módulo | Endpoints |
|--------|-----------|
| Autenticación | `POST /api/auth/registro`, `/login`, `/logout`, `/refresh`, `/recuperar`, `/restablecer`; `GET /api/auth/perfil`; `PUT /api/auth/cambiar-password`; `GET /api/dev/correos/ultimo` (ruta de desarrollo); `/api/usuarios` |
| Sedes y parámetros | `GET/POST /api/sedes`, `PUT /api/sedes/{id}`, `PATCH /api/sedes/{id}/estado`, `GET /api/sedes/admin`; `GET/PUT /api/admin/parametros`, `/api/admin/configuracion` |
| Menú | `/api/platillos` (GET, POST, PUT, `/{id}/agotado`, `/{id}/estado`, `/{id}/imagen`), `/api/categorias`, `GET /api/carta/cache-metricas` |
| Pedidos | `POST /api/pedidos` (admite `cupon_codigo` opcional), `GET /api/pedidos/mis-pedidos`, `GET /api/pedidos/{id}/repetir` (solo lectura; CLIENTE; HU-23; devuelve `imagen_url` por línea), `GET /api/pedidos/estado/{codigo}` (cabecera `X-Seguimiento-Token`), `PATCH /api/pedidos/{id}/estado`, `POST /api/pedidos/{id}/cancelar`, `POST /api/pedidos/{id}/enviar-cocina`; `/api/takeaway` (equivalentes heredados) |
| Pagos | `POST /api/pedidos/{pedido_id}/pagos`, `POST /api/webhooks/mercadopago`, `GET /api/pedidos/{pedido_id}/comprobante`, `GET /api/pedidos/{pedido_id}/comprobante.pdf`, `POST /api/admin/pagos/{pago_id}/reembolso`, `POST /api/admin/pagos/{pago_id}/devolucion-manual`; ruta de desarrollo `POST /api/dev/pedidos/{pedido_id}/confirmar-pago` |
| Cocina | `GET /api/cocina/pedidos` |
| Reservas y mesas | `GET /api/reservas/disponibilidad`, `/api/reservas` (POST, GET), `GET /api/reservas/{id}`, `PATCH /api/reservas/{id}/estado`, `POST /api/reservas/{id}/asistio`, `POST /api/reservas/{id}/no-show`, `GET /api/reservas/mis-reservas` (CLIENTE), `GET /api/reservas/codigo/{codigo}` y `POST /api/reservas/codigo/{codigo}/cancelar` (dueño con JWT o invitado con `X-Reserva-Token`), `POST /api/reservas/cancelar`; `/api/mesas` (GET, POST, `PUT /{id}`, `PATCH /{id}/estado`) |
| Lista de espera | `POST /api/reservas/lista-espera`, `GET /api/reservas/lista-espera/mias`, `GET /api/reservas/lista-espera/{entrada_id}`, `POST /api/reservas/lista-espera/{entrada_id}/cancelar` |
| Atención en mesa | `GET /api/mesas/salon`, `POST /api/mesas/{id}/liberar`, `GET/POST /api/cuentas`, `GET /api/cuentas/{id}`, `POST /api/cuentas/{id}/pedidos`, `POST /api/cuentas/{id}/cierre` |
| Fidelización | `GET /api/fidelizacion/mi-cuenta`, `/movimientos`, `/catalogo`, `/cupones`; `POST /api/fidelizacion/canjes`, `/cupones/validar`; SUPER_ADMIN: `/api/admin/fidelizacion/catalogo` y `/niveles` |
| Inventario | `/api/inventario/insumos` (GET, POST, PUT, `/{id}/ajustes`, `/{id}/reposiciones`), `/api/inventario/movimientos`, `/api/inventario/productos/{id}/receta` |
| Administración / Reportes | `GET /api/admin/dashboard` (acepta `?sede_id=` solo para SUPER_ADMIN), `/auditoria`, `/reservas/historial`, `/takeaway/historial`, `/pedidos`, `/pedidos/{id}`, `/alertas-demora`; `GET /api/admin/reportes/ventas`, `GET /api/admin/reportes/ventas/exportar`, `POST /api/admin/reportes/ventas/exportar/solicitudes`, `GET /api/admin/reportes/ventas/exportar/solicitudes/{solicitud_id}`, `GET /api/admin/reportes/ventas/exportar/solicitudes/{solicitud_id}/descargar` |

Evidencia: `backend/app/modules/*/presentation/*.py`.

Endpoints de **Atención en mesa** (diseño original; los nombres reales están en la tabla anterior. **Real:** `GET /api/mesas/salon` en lugar de `GET /mesas`, y la entrega se hace con `PATCH /api/pedidos/{id}/estado`. La sede se toma siempre del token):

| Endpoint | Acción | Roles |
|----------|--------|-------|
| `GET /mesas` | Mesas de la sede con su estado | MOZO, ADMIN_SEDE |
| `POST /cuentas` | Abrir cuenta (`mesa_id`, `reserva_id` opcional, `confirmar_aviso_reserva`). 409 si ya hay cuenta abierta o reserva *Asistió* pendiente | MOZO |
| `POST /cuentas/{id}/pedidos` | Tomar un pedido en mesa (modalidad `EN_MESA`, sin pago previo) | MOZO |
| `POST /pedidos/{id}/enviar-cocina` | Enviar a cocina: fija `enviado_cocina_at`, descuenta inventario, avisa al KDS | MOZO |
| `PATCH /pedidos/{id}/estado` | Marcar *Entregado* un pedido en mesa | MOZO; ADMIN_SEDE como respaldo |
| `POST /pedidos/{id}/cancelar` | Cancelar un pedido en mesa: **solo en *Recibido***, antes o después de enviarlo a cocina. Si ya se había enviado, revierte el stock (`REVERSION`), lo retira del KDS y recalcula el total de la cuenta. En *En preparación* o posterior → 409. Es el mismo endpoint de RF-PED-10, con rama para `EN_MESA` | MOZO |
| `GET /cuentas` | Listar cuentas (`?estado=ABIERTA`): el Mozo ve **las suyas** (mesa, total, estado de sus pedidos); el Administrador de Sede ve todas las de su sede | MOZO, ADMIN_SEDE |
| `GET /cuentas/{id}` | Detalle de una cuenta con sus pedidos | MOZO (suya), ADMIN_SEDE |
| `POST /cuentas/{id}/cierre` | Cerrar la cuenta con pago presencial (`metodo`: EFECTIVO o TARJETA) | MOZO |
| `POST /mesas/{id}/liberar` | Liberar una mesa Ocupada sin cuenta abierta (409 si la tiene) | MOZO, ADMIN_SEDE |

### 7.2 Tiempo real (Socket.IO)

Socket.IO autentica en el *handshake*. Los usuarios autenticados presentan JWT; un invitado presenta el código del pedido y su token de seguimiento. El servidor autoriza cada unión a sala: un invitado solo puede seguir su pedido; un CLIENTE, solo pedidos propios; ADMIN_SEDE y COCINA, solo recursos de su sede; y SUPER_ADMIN puede acceder a todas las sedes. Una petición no autorizada se rechaza sin unir el socket a la sala.

> **Real.** Las salas se llaman `kds_sede_{id}`, `admin_sede_{id}`, `mozo_sede_{id}`, `pedido_{id}` (por id, no por código) `usuario_{id}` y `reserva_{id}` (invitado, Clean 6.76); los eventos de cliente están en snake_case (`nuevo_pedido`, `pedido_actualizado`, `pedido_demorado`, `alerta_inventario`, `mesa_estado`, `cuenta_actualizada`, `pedido_listo`, `pedido_mesa_actualizado`, `puntos_actualizados`, `nivel_cambiado`, `reserva_actualizada`). Las uniones son eventos Socket.IO (`unirse_salon`, `unirse_mi_cuenta`, `unirse_alertas_operativas`, `seguir_reserva`). `global:superadmin` **no se verificó** en el código y se conservan como diseño. Evidencia: `notificaciones/domain/salas.py`, `application/service.py`.

| Sala | Miembros | Eventos que recibe |
|------|----------|--------------------|
| `sede:{id}:cocina` | cuenta de Cocina de la sede | `pedido.nuevo`, `pedido.estado` |
| `sede:{id}:admin` | Administradores de la sede | `pedido.nuevo`, `pedido.estado`, `pedido.demorado`, `stock.alerta`, `reserva.evento`, `mesa.estado`, `pedido.listo` (respaldo de entrega en mesa) |
| `sede:{id}:mozo` | Mozos de la sede | `mesa.estado` (cambios de estado de mesa), `pedido.listo` (cocina marcó *Listo* un pedido en mesa: trae mesa y `mozo_id` para resaltarlo a su dueño) |
| `global:superadmin` | Súper Administradores | resumen de las 3 sedes |
| `pedido:{codigo}` | cliente dueño del pedido; invitado con código **y token de seguimiento** | `pedido.estado`, `pago.estado` |
| `usuario:{id}` | cliente registrado | `reserva_actualizada` (reserva creada, cancelada o con llegada registrada), `puntos_actualizados`, `nivel_cambiado` |
| `reserva:{id}` (real: `reserva_{id}`) | invitado con el **código y el token de su reserva** (handshake con `reserva_codigo` + `reserva_token`; no sirve para pedidos ni al revés) | `reserva_actualizada` |

El cliente nunca elige su sala: el servidor la asigna (RF-NOT-06). En los pedidos en mesa, `pedido.nuevo` se emite hacia `sede:{id}:cocina` **al enviar el pedido a cocina**, no al crearlo. Al reconectar, KDS y seguimiento vuelven a consultar la API para resincronizar su estado antes de continuar con los eventos.

Con varias réplicas web, Socket.IO usa Redis como `message_queue` cuando `SOCKETIO_MESSAGE_QUEUE` está configurada: un evento emitido en la réplica A llega a los sockets conectados a la réplica B. Sin esa variable se mantiene el modo local sin cola para pruebas y desarrollo. Cada proceso corre un único *worker* con varios hilos; el escalado es por réplicas y el proxy debe aplicar afinidad de sesión para la conexión Socket.IO.

---

## 8. Flujos clave

### 8.1 Pedido completo (flujo MVP)

```mermaid
sequenceDiagram
    actor C as Cliente
    participant FE as Frontend
    participant API as Backend (web)
    participant RD as Redis
    participant DB as MySQL
    participant MP as Mercado Pago
    actor K as Cocina (KDS)

    C->>FE: Elige sede (RF-MEN-00)
    FE->>API: GET /productos?sede_id
    API->>RD: ¿carta en caché?
    RD-->>API: sí → devuelve (si no, lee DB y guarda)
    C->>FE: Arma carrito y confirma
    FE->>API: POST /pedidos
    API->>DB: Pedido "Recibido", pago "Pendiente" (precios congelados, RN-04)
    FE->>MP: Checkout de Mercado Pago (Payment Brick / redirección)
    FE->>API: POST /pagos (datos del intento)
    API->>MP: Crear pago (POST /v1/payments)
    MP-->>API: Respuesta inicial
    MP->>API: Notificación (webhook) topic=payment
    API->>DB: Pago "Confirmado" (idempotente)
    API->>RD: Encola pedido en cola de la sede
    API-->>K: Socket: pedido.nuevo
    API-->>C: Socket: pago.estado / pedido.estado
    K->>API: PATCH estado → En preparación → Listo
    API-->>C: Socket: pedido.estado
```

### 8.2 Notificación (webhook) de Mercado Pago idempotente

1. Recibir la notificación en `POST /api/webhooks/mercadopago?data.id={id}&type=payment`. Verificar su autenticidad con la cabecera `x-signature` (HMAC con el *webhook secret*, formato `ts=...,v1=...`) y, además, siempre confirmar el pago consultando `GET /v1/payments/{data.id}` con el Access Token — nunca se confía solo en el cuerpo de la notificación. Si la firma no valida → 401 y se ignora, **sin persistir nada**. El manifiesto firma `data.id` (URL o, si falta, cuerpo; si difieren se rechaza) y omite `request-id` cuando no llega. Si el proveedor no responde o responde con error al consultar → 503, sin cambiar el pago (nunca se toma como rechazo). Un evento se descarta como duplicado solo si ya aplicó un estado final al mismo pago; en los demás casos admite el reintento. Detalle en [integraciones](../../docs/integraciones.md).
2. Buscar el pago por `mp_payment_id` (el `data.id` de la notificación). Si ya está `Confirmado` → responder 200 sin hacer nada (RNF-10).
3. En una transacción: pago → `Confirmado`; commit.
4. Publicar `pago.confirmado` → Pedidos lo encola para cocina, Inventario descuenta stock, Notificaciones avisa.
5. Si la notificación nunca llega, la tarea de conciliación del worker, cada 2 min, busca pagos `PENDIENTE` de más de 5 min y consulta su estado real en la pasarela. Reutiliza exactamente la misma lógica idempotente de confirmación del webhook; limita los reintentos con `PAGOS_CONCILIACION_MAX_INTENTOS` (5 por defecto) y no rompe el ciclo ante un pago rechazado o inexistente.

### 8.3 Cola de pedidos

> **Estado real.** El KDS no usa una cola en Redis. Al abrir el tablero consulta MySQL y recibe los pedidos activos de su sede (Recibido, En preparación, Listo) que estén pagados, o que sean en mesa y ya enviados a cocina, ordenados por hora de entrada a cocina (`COALESCE(pagado_at, enviado_cocina_at)` ascendente, RF-KDS-04; `pedidos/infrastructure/operaciones.py:413-423`). Después se mantiene al día por Socket.IO. MySQL es la única fuente de verdad, por lo que no hay cola que reconstruir.
>
> **Pendiente de medición.** El diseño original contemplaba una cola por sede en Redis para absorber los picos (RNF-01). Esa mejora no está implementada y su necesidad **no está demostrada**: se decidirá con la prueba de carga de la Fase 4 (ESC-02, ESC-03 y ESC-04), midiendo la latencia de esta consulta con el volumen objetivo. Si la medición lo justifica, se implementará la cola sin cambiar el modelo de datos.
- La cola además alimenta el **tiempo estimado** (RF-PED-06): pedidos por delante × tiempo medio de preparación de la sede + tiempo de delivery si aplica.

### 8.4 Atención en mesa (rol Mozo)

```mermaid
sequenceDiagram
    actor Z as Mozo
    participant FE as Frontend (/mozo)
    participant API as Backend (web)
    participant DB as MySQL
    participant RD as Redis / Socket.IO
    actor K as Cocina (KDS)

    Z->>FE: Toca una mesa libre
    FE->>API: POST /cuentas (mesa_id)
    API->>DB: Bloquea la mesa (FOR UPDATE); valida cuenta abierta / reserva Asistió
    API-->>FE: Aviso si hay reserva en 90 min → el Mozo confirma
    API->>DB: Cuenta ABIERTA, mesa OCUPADA
    API-->>Z: Socket mesa.estado (sala del Mozo y del Admin)
    Z->>FE: Arma el pedido con la carta de la sede
    FE->>API: POST /cuentas/{id}/pedidos
    API->>DB: Pedido EN_MESA (RECIBIDO, sin pago, precios congelados)
    Z->>FE: Envía a cocina
    FE->>API: POST /pedidos/{id}/enviar-cocina
    API->>DB: enviado_cocina_at + descuento de inventario (misma transacción)
    API->>RD: Encola en la cola de la sede
    API-->>K: Socket pedido.nuevo (tarjeta "Mesa N")
    K->>API: PATCH estado → En preparación → Listo
    API-->>Z: Socket pedido.listo (sala del Mozo)
    Z->>API: PATCH estado → Entregado
    Z->>API: POST /cuentas/{id}/cierre (EFECTIVO o TARJETA)
    API->>DB: Pagos PRESENCIAL, pedidos pagados, cuenta CERRADA, mesa LIBRE
    API-->>Z: Socket mesa.estado
```

Reglas del flujo: el pedido en mesa **no pasa por Mercado Pago** ni por el webhook; el cobro presencial es manual. Solo un mozo a la vez logra abrir una mesa: el segundo recibe 409 (bloqueo de fila más índice único de cuenta abierta, ver `database.md`). Cocina sigue siendo la única que mueve Recibido → En preparación → Listo.

---

## 9. Estrategia de alta concurrencia

| Táctica | Dónde | Cumple |
|---------|-------|--------|
| **Caché de la carta** por sede en Redis (TTL 5 min), con invalidación selectiva al crear, editar, eliminar o cambiar disponibilidad/visibilidad de un producto o categoría; expone contadores de aciertos y fallos | menu | RNF-02 |
| **Autenticación sin estado por HTTP** mediante JWT. Cada conexión Socket.IO conserva estado de transporte en su tarea | todo el backend | RNF-05 |
| **Cola de pedidos** en Redis por sede | pedidos / cocina | RNF-01 |
| **Trabajo pesado al worker** (correos, PDFs, conciliación) para no bloquear peticiones | jobs | RNF-02 |
| **Pool de conexiones** SQLAlchemy acotado por réplica | datos | RNF-01 |
| **Índices** en columnas de filtro frecuentes (`sede_id`, `estado`, `fecha`) | database.md | RNF-02 |
| **Imágenes fuera del servidor** (Cloudinary + CDN) | menu | RNF-02 |
| **Protección y CDN de borde (Cloudflare)**: sirve y cachea el contenido estático y filtra tráfico malicioso o DDoS antes de que llegue al ALB. Las respuestas de la API no se cachean en Cloudflare; la caché de la carta sigue en Redis | borde | RNF-01, RNF-02 |
| **Límite de peticiones** con contador compartido en Redis y respaldo local por proceso cuando Redis no está disponible | auth, pagos | RNF-07 |
| **Socket.IO con Redis message queue y afinidad ALB para polling** | notificaciones | RNF-03 |
| **Bloqueo de fila al abrir cuenta** (`SELECT … FOR UPDATE` sobre la mesa) + índice único de cuenta abierta por mesa | atencion_mesa | RNF-10 (ver `quality-scenarios.md`) |

> **Claves de Redis reales:** `carta:publica:sede:{id}` (caché de carta, TTL 5 min), `carta:publica:sedes`, `carta:cache:aciertos` y `carta:cache:fallos` (contadores), `jwt:revocado:{jti}` (revocación), prefijo `limite` (Flask-Limiter) y las colas de RQ. No existe `cola:sede:{id}` (ver §8.3). Evidencia: `menu/infrastructure/carta_cache.py`, `app/extensions.py`, `config.py`.

> **Modo degradado de Redis:** Redis no es fuente de verdad. Si deja de responder, la carta se consulta directamente de MySQL y pedidos y pagos siguen persistiendo en MySQL, sin responder 500 por una operación de caché. La comprobación de revocación de access tokens opera *fail-open* hasta su vencimiento (15 min). El refresh devuelve 503 cuando el estado no puede verificarse. Las escrituras de revocación fallidas durante la caída no se reintentan y pueden permitir el uso posterior de un refresh aún vigente. Se deja un aviso de la caída en el log, y el límite de login usa respaldo en memoria por proceso con el mismo umbral de 5 intentos por minuto. El evento también se registra sin llenar el log por cada petición. Al volver Redis, la cola se reconstruye desde MySQL.

> **Validación ampliada:** medir hasta 2000 usuarios concurrentes en AWS, junto con latencia, conexiones Socket.IO, cola RQ y memoria, conexiones, latencia y capacidad de ElastiCache Valkey por entorno. El KDS conserva MySQL como fuente de verdad. [Plan de capacidad](../../docs/despliegue.md#5-sondas-observabilidad-y-capacidad)

---

## 10. Seguridad

- **Autenticación:** JWT de acceso de vida corta (15 min) + refresco (7 días). Contenido: `sub`, `rol`, `sede_id`. Revocación al cerrar sesión con lista de bloqueo en Redis (RF-AUT-04).
  > **Nota:** los tiempos de vida del JWT (15 min acceso / 7 días refresco) son una meta técnica propia del proyecto, no un requisito impuesto por el docente. Son ajustables como parámetro de configuración.
- **Autorización (RBAC):** **Real:** decoradores `rol_requerido` y `alcance_sede_actual` en `app/utils/decorators.py` y `autenticacion/presentation/security.py` (la spec original los llamaba `@roles_required` / `@same_sede`, nombres que se conservan abajo como diseño):
  - `@roles_required("ADMIN_SEDE", "SUPER_ADMIN")`
  - `@roles_required("MOZO")` en las operaciones de salón
  - `@same_sede` → fuerza que toda consulta o escritura use el `sede_id` del token (A2, A3, A5). El Súper Administrador puede indicar cualquier sede.
- **RBAC del Mozo (A5):** `rol = MOZO` con `sede_id` obligatorio en el token (RN-24).

  | Puede | No puede |
  |-------|----------|
  | Ver las mesas de su sede y su estado · abrir cuenta · tomar y enviar pedidos en mesa · marcar *Entregado* **solo** pedidos `EN_MESA` · cancelar pedidos `EN_MESA` en *Recibido* · listar sus cuentas abiertas · cerrar cuenta con cobro presencial · liberar una mesa sin cuenta abierta · ver precios y total de sus cuentas | Ver reportes, inventario, productos, parámetros, auditoría o cuentas de usuario · tocar pedidos de delivery o recojo · emitir reembolsos o ver pagos en línea · acceder a otra sede |

  El paso a *Entregado* se valida por modalidad: `EN_MESA` → MOZO, y también ADMIN_SEDE como **respaldo** cuando no hay mozo; delivery y recojo → ADMIN_SEDE (RF-KDS-06). El sistema no comprueba si hay un mozo conectado: el respaldo del Administrador siempre está permitido. Cocina sigue sin poder entregar.
- **Seguimiento de invitado:** al crear un pedido de invitado se genera un token aleatorio de 32 bytes y se entrega una sola vez. En la base solo queda `seguimiento_token_hash` (SHA-256); se compara en tiempo constante. Sin JWT, `GET /api/pedidos/estado/{codigo}` y `GET /api/takeaway/estado/{codigo}` exigen la cabecera `X-Seguimiento-Token`; ante token ausente o inválido responden 404 sin revelar si el pedido existe. El mismo token se usa en el *handshake* de Socket.IO.
- **Reservas (Clean 6.73 a 6.76):** la reserva pertenece a un cliente registrado (`reserva.usuario_id`, tomado del JWT) o a un invitado, que recibe una sola vez un token de 32 bytes (solo se guarda su SHA-256, comparación en tiempo constante) y lo presenta en la cabecera `X-Reserva-Token`. Cualquier rechazo (código inexistente, token ausente o inválido, reserva ajena) responde el mismo 404, y `POST /api/reservas/cancelar`, `GET /api/reservas/codigo/{codigo}` y `POST /api/reservas/codigo/{codigo}/cancelar` tienen límite de peticiones (`RATELIMIT_RESERVA_ACCESO`). Las reservas anteriores (sin dueño ni token) se siguen cancelando con su código.
- **Contraseñas:** bcrypt (RNF-06). **Entradas:** validadas con esquemas en cada ruta (RNF-08).
- **Pagos:** el frontend tokeniza con Mercado Pago (Payment Brick); el backend nunca ve datos de tarjeta (RNF-09). Claves de Mercado Pago (Access Token, Public Key, webhook secret) solo en variables de entorno.
- **Subida de imágenes:** firma generada por el backend; solo A3/A4 pueden pedirla.
- **Auditoría:** `core/auditoria.py` registra acciones de A3/A4 (RN-16) y del Mozo. **Real:** `ROLES_AUDITABLES = {ADMIN_SEDE, SUPER_ADMIN, MOZO}`; no se agregaron acciones al ENUM de la base, así que el cierre de cuenta y la liberación de mesa se guardan como `EDITAR` sobre `cuentas`/`mesa` y la apertura como `CREAR`. Entidades auditadas además de las originales: `cuentas`, `mesa`, `catalogo_cupones`, `fidelizacion_niveles`. Registro *best effort* con sesión independiente (`backend/AUDITORIA.md`).
- **Reloj único (Real, decisión de diseño):** todo "ahora" usa America/Lima (`app/core/domain/tiempo.py`, puerto `Clock`); las columnas `DATETIME` guardan hora de pared de Lima sin zona (ver `database.md` §1).
- **CORS** restringido al dominio del frontend.
- **Capa de borde (Cloudflare):** todo el tráfico del frontend y de la API pasa primero por Cloudflare, que termina HTTPS con certificado gestionado y aplica protección DDoS y WAF con Pages para la SPA y proxy de API hacia ALB. El enlace Cloudflare–ALB usa verificación de certificado ACM en modo Full (strict).
- **IP real del cliente:** detrás de Cloudflare, el backend recibe la IP del proxy, no la del usuario. Flask-Limiter (RNF-07, límite de login por IP) y el registro de auditoría (RN-16) aceptan `CF-Connecting-IP` únicamente si `remote_addr` pertenece a `TRUSTED_PROXY_CIDRS`; en cualquier otro caso usan `remote_addr` y un cliente no puede falsificar la cabecera.
- **Webhook de Mercado Pago:** la ruta `/api/v1/webhooks/mercadopago` queda excluida del WAF (no se bloquea ni se desafía). Su autenticidad se sigue validando en el backend con `x-signature` y la consulta a `GET /v1/payments/{id}` (§8.2).

### 10.1 Variables de endurecimiento

| Variable | Uso |
|----------|-----|
| `TRUSTED_PROXY_CIDRS` | CIDR o IP de proxies autorizados a aportar `CF-Connecting-IP`. |
| `SOCKETIO_MESSAGE_QUEUE` | URL Redis para propagar eventos Socket.IO entre réplicas; opcional en desarrollo y pruebas. |
| `PAGOS_CONCILIACION_MAX_INTENTOS` | Máximo de reintentos de conciliación de un pago pendiente; por defecto, 5. |
| `PAGO_GATEWAY_CLASS` | Ruta Python de la implementación de `PasarelaPago`; por defecto Mercado Pago. |
| `USE_FAKE_REDIS` | Activa Redis simulado solo para E2E local; nunca debe activarse en producción. |

---

## 11. Frontend

**Real** (`frontend/src/`): `App.jsx` (rutas), `pages/` (cliente en la raíz y subcarpetas `admin/`, `cocina/`, `mozo/`), `components/` (incluye `fidelizacion/`), `services/`, `store/` (zustand), `schemas/`, `hooks/`, `lib/` y `utils/`. No existen las carpetas `app/` ni `features/` del diseño original; la separación por rol se hace con rutas.

- **Cuatro experiencias** en una sola SPA, separadas por rutas y protegidas por rol: `/` (cliente), `/admin` (A3/A4), `/cocina` (A2) y `/mozo` (A5, ADR-13).
- **Sede seleccionada** guardada en un contexto global; toda consulta de carta y carrito la usa (RF-MEN-00).
- El frontend oculta lo que el rol no puede hacer, pero **la seguridad real está en el backend**.

---

## 12. Integraciones externas

| Servicio | Uso | Adaptador |
|----------|-----|-----------|
| Mercado Pago | Cobros, notificaciones (webhook), reembolsos | `integrations/mercadopago.py` |
| Cloudinary | Fotos de productos (borrado remoto apagado por defecto, `CLOUDINARY_ELIMINACION_REMOTA`) | `integrations/cloudinary.py` |
| Servicio de correo (SMTP) | Recuperación de contraseña, comprobantes | `integrations/mailer.py` |
| Sentry | Registro de errores | configuración en `extensions.py` |
| Cloudflare | Dominio `.com` (Registrar), DNS, HTTPS, protección DDoS/WAF y CDN delante del frontend y de la API | Infraestructura, no código: se configura en el panel de Cloudflare, sin adaptador. Solo requiere que el backend lea la IP real del cliente (ver §10) |

Cada integración vive detrás de un **adaptador**: los servicios de negocio no llaman a la librería externa directamente. Así se puede simular en desarrollo y cambiar de proveedor tocando un solo archivo.

---

## 13. Decisiones de arquitectura (ADR resumidos)

| ID | Decisión | Motivo | Alternativa descartada |
|----|----------|--------|------------------------|
| ADR-01 | Monolito modular en capas | 1 desarrollador, 4 meses, transacciones simples | Microservicios |
| ADR-02 | MySQL 8.0 de desarrollo, RDS MySQL 8.4 LTS para el despliegue | Conserva MySQL como motor transaccional y separa el entorno local de la versión de producción. | PostgreSQL / Neon |
| ADR-03 | Redis para caché, cola, eventos Socket.IO, rate limit y revocación | Una sola pieza cubre todas las necesidades transversales | Broker dedicado (RabbitMQ/Kafka) |
| ADR-04 | Bus de eventos síncrono en proceso (`core/events.py`) + worker RQ para trabajo lento | Desacople entre módulos sin infraestructura extra; los eventos se publican después del commit y un suscriptor fallido no revierte la operación | Broker externo desde el MVP |
| ADR-05 | JWT con `rol` y `sede_id` | Backend sin estado, filtro por sede automático | Sesiones en servidor |
| ADR-06 | Webhook + conciliación periódica para pagos | Los webhooks pueden fallar o duplicarse | Confiar solo en el webhook |
| ADR-07 | Precios congelados en el detalle del pedido | Historial y reportes correctos ante cambios de precio | Leer precio vigente |
| ADR-08 | Adaptadores para servicios externos mediante interfaces de dominio (por ejemplo `PasarelaPago`) | Aislar dependencias de terceros y cambiar la pasarela por configuración | Llamadas directas desde servicios |
| ADR-09 | Una SPA con una experiencia por rol (tres en el MVP; cuatro con el Mozo, ver ADR-13) | Un solo proyecto frontend que mantener | Aplicaciones separadas |
| ADR-10 | Sin integración de IA (OpenRouter) | El docente la planteó como opcional ("si aplica"); se prioriza el núcleo escalable y confiable del sistema dentro del plazo de 4 meses | Sugerir el plato recomendado del día con IA vía OpenRouter |
| ADR-11 | Cloudflare Pages sirve la SPA. Cloudflare conserva DNS y HTTPS y actúa como proxy delante del ALB. | Mantiene la capa de borde del proyecto y permite controlar acceso al origen y conexiones WSS. | Origen público sin proxy |
| ADR-16 | Desde el 29/11/2026 la API entra por Amazon CloudFront con origen VPC hacia el ALB interno; Cloudflare gestiona el DNS (registro de la API sin proxy) y Pages. Sustituye de ADR-11 el proxy de Cloudflare delante del ALB. Una función de CloudFront sobrescribe `CF-Connecting-IP` con la IP del visitante. | Mantiene el ALB sin exposición pública. | ALB público nuevo; túnel de Cloudflare |
| ADR-12 | [GitHub Actions CI](../../.github/workflows/ci.yml) ejecuta las pruebas. El CD AWS usa OIDC, AWS CodeBuild, Amazon ECR y promoción manual del digest ARM64 tras la migración aislada. | Promoción repetible de un digest con evidencia de pruebas, despliegue y reversión. | Actualizaciones directas desde el panel |
| ADR-13 | **Atención en mesa con rol MOZO**: módulo `atencion_mesa`, **cuenta** que agrupa los pedidos de una mesa, modalidad `EN_MESA` con **pago diferido** (cobro presencial manual al cerrar la cuenta) e inventario descontado al enviar a cocina | El restaurante atiende también en salón; el cambio se hace **solo aditivo** sobre un MVP ya probado (473 tests): reutiliza mesas, KDS y pedidos, y no toca Mercado Pago | Crear un sistema de salón aparte; obligar a pagar por adelantado en mesa; que el Administrador de Sede absorba el salón |
| ADR-14 | **Capas con principios de Clean Architecture** dentro del monolito modular: cada módulo se organiza en `domain`, `application`, `infrastructure` y `presentation`; la dependencia apunta hacia adentro; los casos de uso dependen de **puertos** (`Protocol`) y de un `UnitOfWork`; los eventos se publican después del commit; la regla se verifica con una prueba automática en CI. La migración fue gradual (patrón *strangler*) mediante fachadas de compatibilidad | Reglas de negocio testeables sin Flask, base de datos ni Redis; adaptadores intercambiables (pasarela, caché, tiempo real); evita que los módulos se acoplen por modelos ORM. **Equivalencia con el laboratorio:** corresponde al **ADR-002 "Clean Architecture"** del repositorio `RaizAndina-arquitSoft-jhonatanconde` (`docs/01-analisis-de-sistema/07-decisiones-arquitectonicas.md`); la numeración ADR-14 es la de este documento | Mantener `routes.py`/`services.py`/`models.py` por módulo (acoplamiento a Flask y a los modelos) |
| ADR-15 | ECS Fargate ARM64, ALB y Application Auto Scaling de 2 a 10 tareas web en `us-east-2`. RDS MySQL 8.4 LTS y ElastiCache Valkey 9.0 `cache.t4g.small` en subredes privadas. Worker y scheduler separados. Migración puntual. | Reemplaza el diseño de infraestructura Azure preservando el monolito modular y los contratos de comunicación. | Azure Container Apps y Azure MySQL (diseño histórico) |

El workflow manual `cd.yml` implementa el [flujo AWS](../../docs/despliegue.md#6-cicd-migración-y-reversión). La ejecución contra AWS queda pendiente de configuración y validación.

**Relación de ADR-14 con los ADR existentes:** refina **ADR-01** (sigue siendo monolito modular; solo cambia la organización interna); concreta **ADR-04** (el bus síncrono recibe ahora los eventos desde `AfterCommitEvents`) y **ADR-08** (los adaptadores pasan a ser implementaciones de puertos de `application`); es compatible con **ADR-13**, cuyo módulo `atencion_mesa` nació ya con estas capas.

**Consecuencias de ADR-13:**
- La excepción a RN-03 (cocina sin pago previo) se limita a `modalidad = EN_MESA`; delivery y recojo conservan el pago previo.
- Tres tareas del worker se ajustan (autocancelación, conciliación, alerta de demora) y nace una nueva (liberar mesas); ver §6.
- `reservas` conserva el modelo `mesas`; `atencion_mesa` depende de `reservas`, `pedidos` y `pagos` y nadie depende de él (sin ciclos).
- Solo se agrega un rol, una tabla (`cuentas`), valores de ENUM y columnas nulas: ningún pedido, pago o reserva existente cambia.

---

## 14. Relación con el modelo C4

| Vista | Contenido | Evidencia |
| --- | --- | --- |
| Contexto | Cinco roles y las integraciones externas de negocio | [C4 de contexto](../../docs/arquitectura/c4-despliegue.md#c4-nivel-1--contexto) |
| Contenedores | SPA, API, worker RQ, scheduler, Alembic, MySQL y Redis | [C4 de contenedores](../../docs/arquitectura/c4-despliegue.md#c4-nivel-2--contenedores) |
| Componentes | Blueprint REST, servicio, puertos, dominio y adaptadores del módulo Pagos | [C4 de componentes](../../docs/arquitectura/c4-despliegue.md#c4-nivel-3--componentes-de-pagos) |
| Despliegue | Cloudflare Pages y DNS, CloudFront, ALB interno, ECS Fargate, RDS, ElastiCache y ECR | [C4 de despliegue](../../docs/arquitectura/c4-despliegue.md#c4--despliegue-en-aws) |

Las vistas del Sprint 3 se mantienen en este repositorio. Los diagramas del laboratorio conservan su carácter histórico. La sección 5 documenta el conjunto de módulos. La vista de componentes de la entrega detalla Pagos.

---

## 15. Puntos abiertos

- **Proveedor de correo** (SMTP): pendiente de elegir (ej. Gmail SMTP, Brevo, Resend). No afecta la arquitectura gracias al adaptador.
- **Cobro con tarjeta en mesa:** se registra a mano (sin POS ni webhook). Integrar un lector de tarjeta (p. ej. Mercado Pago Point) sería una evolución futura que no cambia el modelo de cuentas.
- **Relevo de turno:** hoy solo el Mozo dueño de una cuenta puede operarla (el Administrador de Sede solo puede verla, liberar mesas y entregar como respaldo). Si un mozo termina su turno con cuentas abiertas, queda por definir cómo se traspasan a otro.
- **Cola de pedidos en Redis (§8.3):** el KDS lee MySQL. Decidir tras la prueba de carga de la Fase 4 si hace falta una cola por sede en Redis; hasta entonces no se implementa.
- **Formato de error unificado y OpenAPI:** pendientes de homogeneización (§7.1).
- **Pedido por QR (2.ª etapa):** por definir cómo entra el pedido "pendiente de confirmación del Mozo" al flujo de §8.4.

### Lista de espera de reservas (HU-38) — diseño real

* **Módulo propio** `modules/lista_espera/` (domain, application, infrastructure, presentation, bootstrap), sin importar modelos ni adaptadores de otros módulos. Habla con Reservas por el puerto `ConsultaReservas` (cuenta mesas libres con la misma lógica de disponibilidad, `bloqueo_reserva_horas`, anticipación y horario). Reservas habla con la lista de espera por el puerto `MarcadorConversion` (marca `CONVERTIDA` dentro de la transacción de reservar); el adaptador se arma en `lista_espera/bootstrap.py` con importación perezosa para no crear un ciclo.
* **Eventos.** Reservas publica `disponibilidad_reservas_cambiada {sede_id, fecha}` tras el commit en cada camino que libera disponibilidad (cancelación del cliente, cancelación del personal, No-show manual y automático, y crear, activar o cambiar capacidad o tipo de una mesa; en los cambios de mesa la `fecha` es nula = todas). La lista de espera lo consume (`procesar_liberacion`); un fallo del consumidor se registra y **no se propaga**. Notificaciones publica `lista_espera_actualizada {id, estado, sede_id, fecha, hora}` a la sala `lista_espera_{id}`.
* **Salas.** Se une el dueño con su JWT (`seguir_lista_espera`) o el invitado cuyo *handshake* trae `lista_espera_id` + `lista_espera_token`; el servidor valida la pertenencia a ESA entrada. El contexto del invitado de una entrada no sirve para pedidos ni reservas.
* **Invariante.** Se avisa a una entrada solo si `mesas_adecuadas_libres_en_su_franja > entradas_NOTIFICADO_vigentes_solapadas`. La franja es `[hora, hora + bloqueo_reserva_horas)`; dos entradas compiten solo si sus franjas se solapan. El conteo de vigentes es una aproximación conservadora (cuenta todas las solapadas sin distinguir tamaños de mesa).
* **Orden de bloqueos (sin ciclos).** Inscribir, procesar liberación y el ciclo periódico toman la fila de la sede **primero** y luego las entradas (`FOR UPDATE`), y **nunca** bloquean mesas. Reservar bloquea mesa y, después, la entrada que marca `CONVERTIDA`. Salir de la lista bloquea solo su entrada. Al tomar la sede como primera instrucción, toda lectura posterior de la transacción ve lo que otra confirmó mientras esperaba (aislamiento REPEATABLE READ). Se comprueba con `scripts/verificar_lista_espera_concurrente.py` contra MySQL.
* **Orden de validación al inscribir:** sede (existe y activa) → horario → anticipación → disponibilidad (409 `HAY_DISPONIBILIDAD`) → mesa adecuada (422 `SIN_MESA_ADECUADA`) → duplicado → límite → crear. Límite de peticiones propio: `RATELIMIT_LISTA_ESPERA`.

### Comprobante digital de pago (HU-29) — diseño real

* **Dónde vive:** dentro del módulo `pagos/` (es el dueño de `pagos.comprobante_numero`). Dominio puro `domain/comprobante.py` (número, contenido, estados, mensaje del correo); casos de uso `application/comprobante.py` (`ServicioComprobantes`: `obtener`, `obtener_pdf`, `enviar_por_correo`); infraestructura `comprobante_repository.py`, `comprobante_pdf.py` (`fpdf2`, Python puro; se genera al pedirlo y no se guarda), `correo.py` y `cola.py`; presentación `comprobante_routes.py` y la tarea `enviar_comprobante_pago` en `jobs.py`; composition root `comprobante_bootstrap.py`.
* **Autorización:** reutiliza la de seguimiento de Pedidos (`_autorizar_seguimiento_pedido`) inyectada como `AutorizadorPedido` desde el composition root; el comprobante añade que COCINA y cualquier otro rol reciben el mismo 404 uniforme.
* **Puerto `EnviadorCorreo`** (application) con tres adaptadores elegidos por `MAIL_BACKEND`: `archivo` (desarrollo; un `.eml` por mensaje en `MAIL_ARCHIVO_DIR`, `backend/var/correos` ignorado por git, conservando solo los `MAIL_ARCHIVO_MAX` más recientes), `smtp` (`MAIL_SMTP_*`; Mailpit local en `localhost:1025` o el SMTP real de la Fase 4) y `memoria` (pytest, fijado en `TestingConfig`). No reemplaza al `CorreoDesarrolloRedis` de recuperación de contraseña.
* **Encolado:** el evento `pago_confirmado` (publicado tras el commit) lo recoge un suscriptor que encola `enviar_comprobante_pago(pago_id)` en la cola `default` de RQ con un cliente Redis propio de tiempo de espera ~1 s (`socket_connect_timeout` y `socket_timeout`), usado solo para esto. Si falla, registra el error y **no lo propaga**. Reintentos: 3, con esperas de 10 s, 60 s y 300 s. rq-scheduler y las tareas periódicas no cambian. **Sin Redis (desarrollo) el correo no sale, y el worker (`python worker.py`) debe estar corriendo para procesarlo**; con `USE_FAKE_REDIS=1` ni siquiera se intenta encolar.
* **Idempotencia y garantía «al menos una vez»:** la tarea bloquea la fila del pago, no envía si `comprobante_enviado_at` ya está lleno y envía y marca en la misma transacción. Si el envío tiene éxito y la marca falla, un reintento puede duplicar el correo.
* **Numeración:** `numero_comprobante(pago_id, confirmado_at)` es una función pura y determinista; la asignación perezosa usa `UPDATE ... WHERE comprobante_numero IS NULL`, así que dos peticiones simultáneas obtienen el mismo número sin chocar con la UNIQUE.

### Reembolso de pagos (HU-30) y cancelación con reembolso (HU-24) — diseño real

* **Dónde vive:** módulo `pagos/` — dominio puro `domain/reembolso.py` (elegibilidad, efecto según el estado del pedido, clave de idempotencia, errores con código estable, evento `pago_reembolsado`), caso de uso `application/reembolso.py` (`ServicioReembolsos`), infraestructura `reembolso_gateway.py` (Mercado Pago, simulado y selector) y `reembolso_repository.py`, ruta `presentation/reembolso_routes.py` y composition root `reembolso_bootstrap.py`. La cancelación del cliente vive en `pedidos/` (`application/cancelar_cliente.py`) y llama a Pagos por un puerto (`ReembolsoDePedido`); la **cancelación común** (`pedidos/infrastructure/cancelacion_comun.py`) la usan ambos y revierte el stock con `revertir_venta` (idempotente: no-op si no hubo venta).
* **Puerto `PasarelaReembolso`** con dos adaptadores. **Mercado Pago:** `POST /v1/payments/{id}/refunds` (total, cuerpo vacío) con `X-Idempotency-Key` = `uuid5` derivada del id del pago (la repetición con la misma clave devuelve el mismo reembolso); tiempo de espera configurable `MP_REEMBOLSO_TIMEOUT_S` («conexión,lectura», 3,10 por defecto; el cobro conserva el suyo de 10 s). Un 400 con código 2063 **no se interpreta solo por su código**: se consulta el pago y solo si está `refunded` se trata como «ya reembolsado» (convergencia); si no, es rechazo; si la consulta falla, ERROR_PASARELA. Antes de marcar REEMBOLSADO se verifica que el monto reembolsado coincida con el del pago. **Simulado:** devuelve `dev-refund-<hex>` y nunca llama a la red.
* **Selección:** el simulado se usa solo si `mp_payment_id` empieza con `dev-` **y** el entorno no es producción (`config.ENTORNO`); en producción un id `dev-` es un error explícito (`PAGO_DE_PRUEBA_EN_PRODUCCION`) y no se invoca ningún adaptador. Los ids reales van siempre a Mercado Pago.
* **ORDEN DE BLOQUEOS ÚNICO: PAGO primero, luego PEDIDO.** Flujo: transacción → `SELECT … FOR UPDATE` del pago → `FOR UPDATE` del pedido → revalidación (elegibilidad, estado del pedido) → llamada a la pasarela con ambos bloqueos tomados y el tiempo de espera corto → en la MISMA transacción: pago REEMBOLSADO (`mp_refund_id`, `reembolsado_at`, `reembolsado_por`), `pedidos.estado_pago` REEMBOLSADO y, según el estado del pedido, cancelación común → commit → eventos y auditoría. Si la pasarela falla no cambia nada y no se publica nada. `cambiar_estado_pedido` (PATCH) toma ahora `FOR UPDATE` solo del pedido (nunca del pago), por lo que no crea un orden cruzado.
* **Idempotencia y eventos:** una segunda petición espera el bloqueo, ve el pago REEMBOLSADO y responde 409 `YA_REEMBOLSADO` sin segundo evento ni segunda llamada a la pasarela. `pago_reembolsado` sale una sola vez tras el commit (con `origen`); `pedido_estado_cambiado`=CANCELADO sale cuando el pedido se cancela (de ahí la devolución del cupón). El aviso de Mercado Pago posterior al reembolso no puede devolver el pago a CONFIRMADO (guarda en `ConfirmarPagoVerificado`).
* **Auditoría:** la acción `REEMBOLSAR` se registra después del commit con la sesión propia del servicio de auditoría (mejor esfuerzo, igual que el resto de RN-16): no comparte la transacción del negocio.

### Pago tardío y cancelación de un pedido pagado (V18) — diseño real

* **Confirmación (orden pago → pedido).** `ConfirmarPagoVerificado` bloquea el pago (como siempre) y luego el pedido (`bloquear_estado_pedido`, `FOR UPDATE`). Si el pedido está CANCELADO la aprobación es **tardía**: el pago queda CONFIRMADO, no se descuenta stock, no se publica `pago_confirmado` (por eso no llega a cocina ni al correo) y se publica `pago_tardio_detectado`. Para un pedido vivo el flujo no cambia. Webhook duplicado y conciliación no repiten el evento ni el reembolso.
* **Reembolso tras el commit, dentro del request del webhook.** `UnitOfWork.commit` despacha los eventos después del commit; el suscriptor de `pago_tardio_detectado` (`reembolso_bootstrap._al_detectar_pago_tardio`) llama a `ProcesarPagoTardio`, que reutiliza `ServicioReembolsos` sin cambiar su contrato (origen `pago_tardio`, sin usuario). **Costo aceptado:** el webhook puede tardar hasta ~13 s (tiempos de espera de 3 y 10 s de la pasarela); no se usan hilos. Un fallo no rompe el webhook: lo cubre el job.
* **Job de reintento** (`ejecutar_reintento_reembolsos_tardios`, `rq-scheduler` cada 120 s): toma pagos ONLINE CONFIRMADO de tarjeta o Yape sobre pedidos CANCELADO con `reembolso_intentos < REEMBOLSO_REINTENTOS_MAX` (5), sin alerta previa, confirmados hace más de `REEMBOLSO_JOB_HOLGURA_S` (60 s) y como máximo `REEMBOLSO_JOB_LIMITE` (20) por ciclo. Cada fallo técnico incrementa `reembolso_intentos` (en la base, no en Redis, para sobrevivir a reinicios); al llegar al tope —o de inmediato ante un rechazo, un método no reembolsable o un id de prueba en producción— el pago queda «por devolver» y se emite UNA sola alerta (`marcar_alerta_por_devolver`: `UPDATE … WHERE por_devolver_alertado_at IS NULL`). Nunca reintenta indefinidamente. Sin Redis (desarrollo) el job no corre; el intento en línea del webhook sí.
* **Expiración por pedido.** `cancelar_pedidos_pago_vencido` ubica los candidatos sin bloquear y, por CADA pedido y en su propia transacción, bloquea primero sus pagos PENDIENTE y luego el pedido, revalida `estado_pago = PENDIENTE` bajo el bloqueo y recién entonces cancela. Gana la aprobación (el pedido sigue vivo) o gana la expiración (la aprobación entra por la ruta tardía). Los 30 minutos no cambian.
* **Anulación en origen (best-effort).** Después del commit de la cancelación (expiración, cliente o `PATCH`) y sin bloqueos, `AnularPagosPendientes` pide a Mercado Pago `PUT /v1/payments/{id} {"status":"cancelled"}` con el tiempo de espera corto; un fallo se registra (sin tokens, ids enmascarados) y no impide cancelar; un 400 con código 2018 no es error. Pasarela simulada para ids `dev-` fuera de producción.
* **`PATCH /estado` a CANCELADO.** Antes de tomar su `FOR UPDATE` del pedido, `_cancelar_pedido_pagado` hace una lectura sin bloqueo para ubicar un pago ONLINE CONFIRMADO; si existe, delega en `ServicioReembolsos` (origen `admin`, `exigir_estado_cancelable`) y el orden sigue siendo pago → pedido; si no existe, sigue el camino de siempre con su bloqueo.
* **Devolución manual** (`RegistrarDevolucionManual`): pago y pedido bloqueados en ese orden; pago REEMBOLSADO con `mp_refund_id` nulo, sin llamar a la pasarela.
* **Devolución manual que cancela el pedido activo (V18c).** Mismo caso de uso y mismo orden de bloqueos (pago → pedido, con revalidación bajo bloqueo); el efecto depende del estado del pedido y del método del pago: **CANCELADO** (cualquier método online; no cancela ni publica `pago_reembolsado`); **RECIBIDO / EN_PREPARACION / LISTO** (solo método NO reembolsable; en la misma transacción reutiliza la cancelación común del Paso 21 —`CancelacionDePedido.cancelar`—, con stock revertido solo desde RECIBIDO; tras el commit publica `pedido_estado_cambiado` (CANCELADO), de donde salen la devolución del cupón, el aviso a cocina/KDS y el seguimiento en vivo; **no** publica `pago_reembolsado`, porque los puntos se acreditan al entregar); **ENTREGADO** (solo método NO reembolsable; el pedido no cambia, sin cupón ni stock; publica `pago_reembolsado` una vez con `origen = "devolucion_manual"` para que Fidelización revierta los puntos, de forma idempotente). Un método reembolsable (tarjeta, Yape) sobre un pedido activo o entregado se rechaza con 422 `REEMBOLSO_AUTOMATICO_DISPONIBLE` («usa Reembolsar»). La cancelación del cliente y el `PATCH /estado` con PagoEfectivo siguen dando 422 `METODO_NO_REEMBOLSABLE`: la salida es esta devolución del administrador. El detalle del administrador expone `pago.devolucion_manual_disponible` (la regla vive en el dominio: `devolucion_manual_disponible`), de modo que el frontend no conoce la lista de métodos.

### Menú incremento (Paso 26) — diseño real

* **Casos de uso nuevos del módulo `menu`** (dependen solo de puertos): `GestionDestacados` (`application/destacados.py`: etiquetas y recomendado del día) y `GestionOpiniones` (`application/opiniones.py`: favoritos y calificaciones), con reglas puras en `domain/destacados.py` y repositorios SQL en `infrastructure/` (`destacados_repository.py`, `opiniones_repository.py`, `upsert.py`); cableado en `menu/bootstrap.py`. La regla de RN-14 (compra entregada y pago no reembolsado) vive en el adaptador SQL del puerto `RepositorioOpiniones.puede_calificar`. El test de arquitectura sigue en verde con `legacy_exceptions.py` vacío.
* **La carta pública sigue siendo una lista de categorías** (contrato intacto); cada platillo gana claves nuevas y compatibles: `etiquetas` (una consulta por categoría), `calificacion_promedio` y `calificacion_total` (un `GROUP BY` por categoría, D6). La caché por sede (5 min) se **invalida** al cambiar las etiquetas y al calificar. Lo que depende del día o del usuario NO viaja en la caché: el recomendado del día (`GET /api/recomendado-del-dia`, consulta por fecha de Lima, sin caché, para que cambie de día sin tarea programada) y los favoritos (`GET /api/favoritos`, por usuario).
* **Carreras por clave única.** Favoritos, calificaciones, recomendado y etiquetas usan un upsert de UNA sola sentencia (`INSERT … ON DUPLICATE KEY UPDATE` en MySQL, `ON CONFLICT` en SQLite) más un reintento ante interbloqueo (códigos 1213 y 1205) en `infrastructure/upsert.py`. El primer diseño (UPDATE y luego INSERT) **interbloqueaba en MySQL** (dos transacciones toman el bloqueo de hueco y ambas insertan): lo detectó `verificar_menu_concurrente.py` (9/20, 10/20 y 14/20) y quedó en 20/20 por escenario.
* **Frontend.** El filtrado de la carta (HU-12) es una función pura (`utils/busqueda.js`) aplicada en el navegador sobre la carta ya cargada; favoritos y calificaciones se cargan aparte en `hooks/useOpinionesCarta.js` solo para el CLIENTE con sesión; el parallax (HU-17) vive únicamente en `CartaHero.jsx`.


## Bases de datos por entorno (higiene de datos de prueba, 09/11/2026)

**Real:** en local hay tres bases MySQL con el mismo esquema (la cadena de migraciones aplicada desde cero) y una sola cuenta de aplicación:

| Base | Uso | Quién la toca |
|---|---|---|
| `raiz_andina_dev` | desarrollo a mano y scripts de concurrencia | el desarrollador; se recrea a mano (`docs/recrear-base-desarrollo.md`) |
| `raiz_andina_e2e` | pruebas E2E de Playwright | se reinicia sola antes de cada corrida (`backend/scripts/reiniciar_base_e2e.py`) |
| `raiz_andina_verif` | verificación puntual de migraciones desde cero | temporal; se puede borrar al terminar |

El backend elige la alterna con `DB_NAME_OVERRIDE` (lista cerrada `raiz_andina_e2e` / `raiz_andina_verif`, solo con la configuración `development`; cualquier otro valor impide arrancar). Sin la variable nada cambia. Producción no usa este mecanismo.

**Nota para la CI futura:** validar la cadena de migraciones desde una base vacía hasta `head` debe ser su primer paso.

## Promoción coordinada en AWS y Cloudflare

El mismo run de CI autoriza el controlador de producción. ECR y la compilación de Pages consumen el SHA aprobado. Un grupo de concurrencia serializa producción sin cancelar promociones activas. La punta y las líneas base se vuelven a comprobar antes de los pasos irreversibles.

Una tarea Fargate reutiliza las subredes, los grupos de seguridad, los roles y el secreto de MySQL de la familia de migración. El `RunTask` de Alembic asigna IP pública para la salida requerida por la red vigente e incluye `RaizDiagnostico=alembic` al crear la tarea. Comprueba por TLS el estado de Alembic y admite únicamente la transición aditiva de checkout autenticada por su contenido. El backend conserva la protección de CloudFormation y las dos sondas RQ. La definición web puede agregar exclusivamente los ajustes del chatbot desactivado y la referencia SSM.

La reversión conserva el esquema aditivo. Con Pages modificado, se verifica su restauración canónica y pública antes de restaurar ECS. El controlador se detiene ante un resultado ambiguo y registra los estados confirmados.

### Ventana temporal de checkout

La incompatibilidad se limita al frontend histórico identificado. La ventana usa una regla temporal y etiquetada en el listener interno que sirve a todas las tareas web, de modo que el bloqueo cubra las revisiones anterior y nueva. El controlador valida la cobertura antes de promover y conserva la barrera hasta comprobar la pareja nueva o restaurar la anterior. El navegador conserva el token por origen y la recarga obtiene el código nuevo.
