# requirements.md — Raíz Andina

**Sistema Integral de Pedidos y Gestión — Cadena Raíz Andina (3 sedes, Ayacucho)**
Curso: Arquitectura de Software (IS488, G2) · Docente: Ing. Richard Zapata Casaverde
Autor: Jhonatan Conde Taquiri (27221201) · UNSCH · Metodología: Scrum + Spec-Driven Development (SDD)

> Este documento define **qué** debe hacer el sistema. El **cómo** está en `architecture.md` y `database.md`. Toda modificación funcional se registra primero aquí y luego se implementa.

---

## 1. Propósito y visión

Que Raíz Andina pueda vender, cobrar y atender a sus clientes en sus tres sedes con un sistema real, sin que las horas de mayor demanda lo desborden.

## 2. Alcance

**Incluye:** carta digital, pedidos (delivery, recojo y en mesa), pagos en línea con Mercado Pago, atención en mesa con rol mozo (cobro presencial), panel de cocina (KDS), reservas de mesa, fidelización, inventario, administración multisede, notificaciones en tiempo real, autenticación y seguridad.

**Fuera de alcance:**
- Aplicación móvil nativa (el sistema es web responsiva).
- Automatización de compras a proveedores.
- Soporte a otros rubros de negocio.
- Integración de inteligencia artificial (OpenRouter). El docente la mencionó como opcional ("si aplica"); se prioriza el núcleo escalable y confiable del sistema dentro del plazo de 4 meses. Ver ADR-10 en `architecture.md`.

## 3. Actores

| ID | Actor | Descripción | Alcance de datos |
|----|-------|-------------|------------------|
| A1 | Cliente | Consulta la carta, pide, paga, reserva y acumula puntos. Puede comprar como **invitado**; con cuenta accede a historial, favoritos y fidelización. | Solo sus propios datos |
| A2 | Personal de Cocina | Opera el KDS. **Una cuenta compartida por sede.** | Pedidos de su sede |
| A3 | Administrador de Sede | Gestiona menú, pedidos, pagos, inventario y reservas de su sede. Puede haber varios por sede. | Solo su sede |
| A4 | Súper Administrador | Supervisa y gestiona las 3 sedes de forma consolidada. | Todas las sedes |
| A5 | Mozo | Atiende las mesas de su sede: ve su estado, abre cuentas, toma pedidos en mesa con la carta de la sede, recibe el aviso cuando cocina marca *Listo*, lleva el pedido y lo marca *Entregado*, y cierra la cuenta registrando el pago presencial (efectivo o tarjeta). **Una cuenta por mozo, asignada a una sede** (la crea el Súper Administrador, como las de Cocina y Administrador de Sede). | Mesas, cuentas y pedidos en mesa de su sede |

> El Mozo (A5) atiende solo la operación de salón (mesas, cuentas y pedidos en mesa). No accede a reportes, inventario, gestión de cuentas de usuario ni a otras sedes. La entrega de delivery y recojo sigue a cargo del Administrador de Sede.

## 4. Convenciones

- **RF-XX-NN**: requisito funcional (XX = módulo). **RNF-NN**: requisito no funcional. **RN-NN**: regla de negocio.
- **Prioridad:** `MVP` = entra en el Producto Mínimo Viable · `INC` = incremento posterior.
- Los valores marcados como *(configurable)* se guardan como parámetros del sistema, no fijos en el código.

---

## 5. Requisitos funcionales

### 5.0 Autenticación y Seguridad (AUT) — transversal

| ID | Requisito | Actor | Prioridad |
|----|-----------|-------|-----------|
| RF-AUT-01 | El cliente puede registrarse con nombre, correo, teléfono y contraseña. | A1 | MVP |
| RF-AUT-02 | Los actores con cuenta inician sesión con correo y contraseña; el sistema emite un JWT de acceso con `rol` y `sede_id`. | Todos | MVP |
| RF-AUT-03 | El JWT de acceso expira y se renueva mediante un token de refresco sin volver a pedir contraseña. | Todos | MVP |
| RF-AUT-04 | El usuario puede cerrar sesión; el token queda revocado. | Todos | MVP |
| RF-AUT-05 | El backend filtra automáticamente los datos según rol y `sede_id` (RBAC). Un Administrador de Sede nunca ve datos de otra sede. | Sistema | MVP |
| RF-AUT-06 | El cliente puede comprar como invitado indicando nombre, teléfono y correo, sin crear cuenta. | A1 | MVP |
| RF-AUT-07 | Recuperación de contraseña mediante enlace de un solo uso enviado por correo. | Todos | INC |
| RF-AUT-08 | El Súper Administrador crea, desactiva y asigna sede a las cuentas de Administrador de Sede, de Cocina y de Mozo. | A4 | MVP |

### 5.1 Menú Digital (MEN)

| ID | Requisito | Actor | Prioridad |
|----|-----------|-------|-----------|
| RF-MEN-00 | El cliente selecciona una sede antes de ver la carta o iniciar un pedido; el carrito, la carta, el inventario y los tiempos de entrega dependen de esa sede seleccionada. | A1 | MVP |
| RF-MEN-01 | Mostrar la carta de una sede organizada por categorías. Las 7 iniciales (Platos Criollos, Chifas, Alitas, Tallarines, Caldos, Bebidas, Postres) son configurables por sede: el Administrador de Sede crea, renombra, ordena, oculta y elimina las suyas (ampliado; ver `docs/notas-divergencias-specs.md` §31). | A1 | MVP |
| RF-MEN-02 | Cada producto muestra nombre, descripción, precio, foto y disponibilidad. | A1 | MVP |
| RF-MEN-03 | El administrador crea, edita, activa/desactiva productos de su sede (incluye productos nuevos o de temporada). | A3 | MVP |
| RF-MEN-04 | El administrador sube la foto del producto; se almacena en Cloudinary. | A3 | MVP |
| RF-MEN-05 | El administrador marca un producto como agotado manualmente. | A3 | MVP |
| RF-MEN-06 | Buscador por nombre y filtros por categoría, precio y etiqueta. | A1 | INC |
| RF-MEN-07 | Etiquetas por producto: *más vendido*, *nuevo*, *picante*. | A3 | INC |
| RF-MEN-08 | Plato recomendado del día, elegido por el administrador de sede. | A3 | INC |
| RF-MEN-09 | El cliente registrado marca productos como favoritos. | A1 | INC |
| RF-MEN-10 | El cliente registrado califica con 1–5 estrellas un producto que haya comprado; se muestra el promedio. | A1 | INC |
| RF-MEN-11 | Efecto parallax en la presentación de la carta. | A1 | INC |

### 5.2 Pedidos (PED)

| ID | Requisito | Actor | Prioridad |
|----|-----------|-------|-----------|
| RF-PED-01 | El cliente agrega, quita y modifica cantidades en un carrito asociado a una sede. | A1 | MVP |
| RF-PED-02 | El cliente elige modalidad **delivery** (con dirección de entrega) o **recojo en sede**. | A1 | MVP |
| RF-PED-03 | Al confirmar, el pedido se registra con estado **Recibido** y entra a la cola de pedidos. | Sistema | MVP |
| RF-PED-04 | El pedido recorre los estados: Recibido → En preparación → Listo → Entregado (o Cancelado). | Sistema | MVP |
| RF-PED-05 | El cliente ve el estado de su pedido en tiempo real. | A1 | MVP |
| RF-PED-06 | El sistema muestra un tiempo estimado de entrega según pedidos en cola y modalidad. | A1 | MVP |
| RF-PED-07 | El administrador ve y gestiona los pedidos de su sede (filtros por estado y fecha). | A3 | MVP |
| RF-PED-08 | El CLIENTE autenticado consulta su historial paginado de pedidos; el invitado solo sigue su pedido individual con código y token de seguimiento. | A1 | INC |
| RF-PED-09 | El cliente registrado repite un pedido anterior con un clic (se valida disponibilidad y precios actuales). | A1 | INC |
| RF-PED-10 | El cliente cancela su pedido solo mientras está en estado **Recibido**. | A1 | INC |
| RF-PED-11 | Alerta al administrador si un pedido lleva más de N minutos sin cambiar de estado *(configurable, por defecto 15 min)*. | Sistema | INC |

**Contrato implementado de historial:** `GET /api/pedidos/mis-pedidos` requiere JWT con rol CLIENTE, ordena los pedidos del más reciente al más antiguo y pagina mediante `pagina` y `por_pagina`. Solo devuelve pedidos del usuario autenticado; nunca incluye `seguimiento_token_hash` ni `token_seguimiento`. La pantalla `/mi-cuenta` consume este endpoint junto con `GET /api/auth/perfil` y enlaza cada pedido a su seguimiento.

**Flujo de primer pedido como invitado:** consta de cinco pantallas: sede → carta → carrito con datos de checkout → confirmación → pago. La ruta heredada `/checkout` redirige a `/carrito`.

> **Real (formato de API):** los endpoints cuelgan de `/api/...` (sin `/v1`) y los errores se devuelven como `{"error": "mensaje"}`; el formato `{error:{code,message,details}}` de `architecture.md` §7.1 sigue como requisito de homogeneización **pendiente**.

> **Nota sobre la modalidad *en mesa*:** además de delivery y recojo, existe la modalidad **en mesa** para la atención de salón. No la elige el cliente en el checkout público: la crea el Mozo desde una mesa. Su especificación completa está en el módulo 5.10 (MES).

### 5.3 Pagos (PAG)

| ID | Requisito | Actor | Prioridad |
|----|-----------|-------|-----------|
| RF-PAG-01 | El cliente inicia pagos en línea con Mercado Pago mediante tarjeta de crédito/débito o Yape. | A1 | MVP |
| RF-PAG-02 | El sistema confirma el pago mediante la notificación (webhook) de Mercado Pago y actualiza el estado del pago. | Sistema | MVP |
| RF-PAG-03 | Un pedido solo pasa a la cocina cuando su pago está **Confirmado** (excepto los pedidos en mesa, ver RF-MES-04 y RN-03). | Sistema | MVP |
| RF-PAG-04 | Si la notificación no llega en N minutos *(configurable)*, el sistema consulta el estado del pago en Mercado Pago y reintenta. | Sistema | INC |
| RF-PAG-05 | El cliente recibe un comprobante digital del pago (visible y descargable). | A1 | INC |
| RF-PAG-06 | El administrador emite reembolsos totales desde su panel, vía Mercado Pago. | A3 | INC |
| RF-PAG-07 | El cobro de un pedido en mesa se registra como pago **presencial** (efectivo o tarjeta) al cerrar la cuenta; es manual, sin webhook de Mercado Pago. | A5 | INC |

### 5.4 Reservas de Mesas (RES)

| ID | Requisito | Actor | Prioridad |
|----|-----------|-------|-----------|
| RF-RES-01 | El cliente —registrado o invitado— consulta un calendario de disponibilidad por sede, fecha, hora y número de personas, actualizado en tiempo real. | A1 | INC |
| RF-RES-02 | El sistema asigna automáticamente la mesa más pequeña que cubra el número de personas. | Sistema | INC |
| RF-RES-03 | La reserva se confirma automáticamente y se notifica al cliente (registrado o invitado). El invitado recibe además un código y un token de seguimiento para consultarla y cancelarla. | Sistema | INC |
| RF-RES-04 | La reserva se cancela sola si el cliente no llega dentro de la tolerancia *(configurable, por defecto 15 min)*. | Sistema | INC |
| RF-RES-05 | Si no hay mesa disponible, el cliente —registrado o invitado— se inscribe en lista de espera; se le notifica si se libera una. | A1 | INC |
| RF-RES-06 | El cliente cancela su reserva antes de la hora reservada: el registrado con su sesión; el invitado con su código y su token de seguimiento. | A1 | INC |
| RF-RES-07 | El administrador ve las reservas del día de su sede y marca llegada / no-show. | A3 | INC |
| RF-RES-08 | El administrador gestiona las mesas de su sede (número, capacidad, activa/inactiva). | A3 | INC |

### 5.5 Fidelización (FID)

| ID | Requisito | Actor | Prioridad |
|----|-----------|-------|-----------|
| RF-FID-01 | El cliente registrado acumula puntos por cada pedido pagado y entregado. | Sistema | INC |
| RF-FID-02 | El cliente consulta su saldo de puntos, nivel e historial de movimientos. | A1 | INC |
| RF-FID-03 | El cliente canjea puntos por cupones de descuento aplicables a un pedido. | A1 | INC |
| RF-FID-04 | Niveles Bronce / Plata / Oro según puntos acumulados, con beneficios crecientes. | Sistema | INC |
| RF-FID-05 | El Súper Administrador configura el catálogo de cupones y los umbrales de nivel. | A4 | INC |

### 5.6 Inventario (INV)

| ID | Requisito | Actor | Prioridad |
|----|-----------|-------|-----------|
| RF-INV-01 | El administrador registra insumos de su sede (nombre, unidad, stock actual, stock mínimo). | A3 | INC |
| RF-INV-02 | El administrador define la receta de cada producto (insumos y cantidades). | A3 | INC |
| RF-INV-03 | Al confirmarse el pago de un pedido en línea (delivery/recojo), se descuentan automáticamente los insumos. En los pedidos en mesa el descuento se hace al enviar el pedido a cocina (ver RN-19). | Sistema | INC |
| RF-INV-04 | Alerta cuando un insumo baja de su stock mínimo. | Sistema | INC |
| RF-INV-05 | Un producto se marca agotado automáticamente si algún insumo de su receta no alcanza para una unidad. | Sistema | INC |
| RF-INV-06 | El administrador registra reposiciones manuales de stock. | A3 | INC |
| RF-INV-07 | Historial de movimientos (entrada, salida por venta, ajuste) con usuario y fecha. | A3 | INC |

### 5.7 Administración Multisede (ADM)

| ID | Requisito | Actor | Prioridad |
|----|-----------|-------|-----------|
| RF-ADM-01 | El Súper Administrador gestiona las sedes (nombre, dirección, horario, estado). | A4 | MVP |
| RF-ADM-02 | Dashboard de ventas con gráficos: por sede, por día, por producto, por método de pago. | A3 (su sede), A4 (todas) | INC |
| RF-ADM-03 | Reportes consolidados de las 3 sedes por rango de fechas. | A4 | INC |
| RF-ADM-04 | Exportar reportes a PDF y Excel. | A3, A4 | INC |
| RF-ADM-05 | Registro de auditoría: quién hizo qué cambio, sobre qué entidad y cuándo. | A4 | INC |
| RF-ADM-06 | Parámetros configurables del sistema (tiempos, tolerancias, puntos). | A4 | INC |

### 5.8 Notificaciones en tiempo real (NOT)

| ID | Requisito | Actor | Prioridad |
|----|-----------|-------|-----------|
| RF-NOT-01 | Nuevo pedido pagado → aviso inmediato al KDS y al administrador de la sede. | Sistema | MVP |
| RF-NOT-02 | Cambio de estado del pedido → aviso al cliente. | Sistema | MVP |
| RF-NOT-03 | Confirmación o fallo de pago → aviso al cliente. | Sistema | INC |
| RF-NOT-04 | Eventos de reserva (confirmada, cancelada, mesa liberada para lista de espera) → aviso al cliente y administrador. | Sistema | INC |
| RF-NOT-05 | Alertas operativas (stock mínimo, pedido demorado) → aviso al administrador. | Sistema | INC |
| RF-NOT-06 | Cada notificación llega solo a los usuarios de la sede correspondiente (salas por sede). | Sistema | MVP |
| RF-NOT-07 | Cuando cocina marca *Listo* un pedido en mesa, se avisa en tiempo real al Mozo de esa sede. | Sistema | INC |

### 5.9 Panel de Cocina — KDS (KDS)

| ID | Requisito | Actor | Prioridad |
|----|-----------|-------|-----------|
| RF-KDS-01 | Tablero con columnas por estado: Recibido, En preparación, Listo. | A2 | MVP |
| RF-KDS-02 | Cada tarjeta muestra número de pedido, productos, cantidades, notas, modalidad —o **número de mesa** si es pedido en mesa— y tiempo transcurrido. | A2 | MVP |
| RF-KDS-03 | La cocina avanza el pedido de estado con un toque. | A2 | MVP |
| RF-KDS-04 | Los pedidos se ordenan por hora de entrada a cocina (el más antiguo primero): hora de confirmación de pago para pedidos en línea, hora de envío a cocina para pedidos en mesa. | Sistema | MVP |
| RF-KDS-05 | El tablero se actualiza sin recargar la página. | Sistema | MVP |
| RF-KDS-06 | El paso a **Entregado** lo registra el administrador de sede en delivery y recojo (entrega en mostrador o salida de delivery); en los pedidos en mesa lo registra el Mozo (RF-MES-06) o, como respaldo cuando no hay mozo, el administrador de sede. | A3, A5 | MVP |

> **Nota sobre RF-KDS-06:** en delivery y recojo, el paso a *Entregado* lo hace el Administrador de Sede (entrega al cliente en mostrador o despacho al repartidor). En los pedidos **en mesa**, lo hace el Mozo cuando lleva el pedido a la mesa (RF-MES-06); el Administrador de Sede puede hacerlo como respaldo si no hay mozo. Cocina termina su trabajo al marcar *Listo* en los tres casos.

### 5.10 Atención en Mesa (MES)

Operación de salón con el rol **Mozo (A5)**. Todo el módulo es incremento (INC) y se construye en la Fase 3, **después** de Reservas completo (núcleo e incremento): reutiliza la tabla de mesas que nace con Reservas y depende de marcar *Asistió* (HU-39), que llega en el incremento.

| ID | Requisito | Actor | Prioridad |
|----|-----------|-------|-----------|
| RF-MES-01 | El Mozo ve las mesas de su sede con su estado (Libre, Reservada, Ocupada), actualizado en tiempo real. | A5 | INC |
| RF-MES-02 | El Mozo abre una cuenta en una mesa libre —o desde una reserva marcada *Asistió*—; la mesa pasa a **Ocupada**. Si la mesa tiene una reserva próxima, el sistema avisa y el Mozo confirma (RN-21). Una cuenta agrupa uno o varios pedidos de esa mesa. | A5 | INC |
| RF-MES-03 | El Mozo toma uno o varios pedidos de una mesa con la carta de la sede, en modalidad **en mesa**; los pedidos quedan ligados a la cuenta de esa mesa. | A5 | INC |
| RF-MES-04 | Un pedido en mesa entra a cocina **sin pago previo** (excepción a RN-03). | Sistema | INC |
| RF-MES-05 | El Mozo envía el pedido a cocina; en ese momento se descuenta el inventario (no al pagar, ver RN-19). | A5 | INC |
| RF-MES-06 | El Mozo recibe el aviso en tiempo real cuando cocina marca *Listo* un pedido de su mesa, lo lleva y lo marca **Entregado** (el Administrador de Sede puede marcarlo como respaldo). | A5, A3 | INC |
| RF-MES-07 | El Mozo cierra la cuenta registrando el pago presencial (efectivo o tarjeta); la cuenta pasa a **Cerrada** y la mesa a **Libre** (RF-PAG-07). | A5 | INC |
| RF-MES-08 | El pedido en mesa es **anónimo** y no acumula puntos ni fidelización, salvo que el cliente se identifique con su cuenta (RN-23). | Sistema | INC |
| RF-MES-09 | El cliente sentado en la mesa pide escaneando un **QR** de la mesa; el pedido por QR lo **confirma el Mozo** antes de pasar a cocina. | A1 | INC *(2.ª etapa)* |
| RF-MES-10 | El Mozo o el Administrador de Sede liberan manualmente una mesa Ocupada que no tiene cuenta abierta; el sistema también la libera sola al pasar la hora de fin de una reserva *Asistió* sin cuenta (RN-20). | A5, A3 | INC |
| RF-MES-11 | El Mozo cancela un pedido en mesa solo mientras está en *Recibido*, antes o después de enviarlo a cocina. Si ya se había enviado, se revierte el stock y el pedido sale del KDS; el total de la cuenta se recalcula. | A5 | INC |
| RF-MES-12 | El Mozo lista sus cuentas abiertas (mesa, total y estado de sus pedidos); el Administrador de Sede ve las de toda su sede. | A5, A3 | INC |

> **Dependencia:** las mesas y su estado nacen con el módulo de Reservas (RES). Este módulo las reutiliza y agrega el estado *Ocupada* y la operación de cuentas. Las reglas de convivencia entre reservas y atención en mesa están en RN-20 a RN-22.

---

### 5.11 Estado de implementación (Fase 01, corte 07/11/2026)

Ningún requisito se elimina ni se rebaja: esta tabla agrega el estado y la evidencia. **Implementado** = existe código y pruebas en el repositorio; **Pendiente** = no se encontró implementación; **Parcial** = implementado en parte; **No verificado** = no se pudo confirmar contra el código.

| Requisitos | Estado | Evidencia / nota |
|------------|--------|------------------|
| RF-AUT-01 a 06, 08 | Implementado | `autenticacion/presentation/routes.py`, `usuarios_routes.py`; pruebas `test_auth_routes.py`, `test_rbac_sede.py` |
| RF-AUT-07 | Parcial | Enlace de un solo uso (`tokens_recuperacion`); el correo se deposita en una bandeja de Redis de desarrollo (`autenticacion/infrastructure/mailer.py`); el envío SMTP real está pendiente |
| RF-MEN-00 a 05 | Implementado | `menu/presentation/routes.py` (`/api/platillos`, `/api/categorias`, imagen, agotado), `sedes`; E2E `paso09-menu-cliente` |
| RF-MEN-06 | Implementado (Paso 26c) | Filtrado en el cliente: `frontend/src/utils/busqueda.js`, `components/carta/BarraFiltrosCarta.jsx`, `pages/CartaDigitalPage.jsx`; pruebas `unit-busqueda-carta.spec.js` (19) y E2E `fase3-menu-buscador` |
| RF-MEN-07 | Implementado (Paso 26a + mini paso posterior al Paso 27) | `NUEVO` y `PICANTE` siguen manuales; `MAS_VENDIDO` es virtual y automático desde D1: top 1 activo por sede, últimos 30 días inclusivos de Lima, por unidades y desempate por `producto_id`. `PUT /api/platillos/{id}/etiquetas` rechaza el valor calculado con 422 `ETIQUETA_CALCULADA`; las filas manuales históricas se ignoran. Caché Redis por sede/fecha: 5 min, fail-open. |
| RF-MEN-08 | Implementado (Paso 26a) | `GET /api/recomendado-del-dia`, `PUT/DELETE /api/admin/recomendado-del-dia`, tabla `recomendaciones_dia`; mismas pruebas |
| RF-MEN-09 | Implementado (Paso 26b) | `menu/application/opiniones.py`, `/api/favoritos`, tabla `favoritos`; pruebas `test_favoritos_calificaciones.py`, E2E `fase3-menu-favoritos-calificaciones`, script `verificar_menu_concurrente.py` |
| RF-MEN-10 | Implementado (Paso 26b) | `PUT /api/platillos/{id}/calificacion`, `GET /api/calificaciones/mias`, tabla `calificaciones`; el promedio se calcula con GROUP BY (las columnas `productos.calificacion_promedio` y `calificacion_total` quedan sin uso) |
| RF-MEN-11 | Implementado en el encabezado (Paso 26c) | `components/carta/CartaHero.jsx` (GSAP + ScrollTrigger, desactivado con `prefers-reduced-motion`); E2E `paso09-menu-cliente`, `fase3-menu-buscador` (360 px y «reducir movimiento»). Las categorías no tienen imagen, así que no hay «imágenes de sección». **Pendiente (Fase 4, pulido visual):** efecto adicional sobre imágenes de producto o de categoría |
| RF-PED-01 a 07 | Implementado | `POST /api/pedidos` valida en este orden: esquema (400) → sede desactivada (409 `SEDE_INACTIVA`) → productos (422); una sede inexistente cae en el 422 de productos; `pedidos/application/service.py`, `pedidos/domain/sede.py`. `pedidos/presentation/routes.py`; tiempo estimado en `pedidos/infrastructure/operaciones.py` (`calcular_tiempo_estimado_min`) |
| RF-PED-08 | Implementado | `GET /api/pedidos/mis-pedidos` |
| RF-PED-09 | Implementado | `GET /api/pedidos/{id}/repetir` (`pedidos/presentation/routes.py`), caso de uso `pedidos/application/repetir.py`, reglas `pedidos/domain/repetir.py`, puerto a Menú (`menu/application/consulta.py`); botón en `frontend/src/components/pedidos/RepetirPedido.jsx`. Solo lectura, solo CLIENTE, 404 uniforme, 409 `SEDE_INACTIVA`; cada línea agregable trae `producto_id`, `nombre`, `cantidad`, `nota`, `precio_original`, `precio_actual` e `imagen_url` (nula si el producto no tiene). Pruebas: `tests/unit/test_repetir_pedido_application.py`, `tests/integration/test_repetir_pedido.py`, E2E `fase3-paso18-repetir-pedido.spec.js` |
| RF-PED-10 | Implementado (Paso 21) | `POST /api/pedidos/{id}/cancelar-cliente` (`pedidos/application/cancelar_cliente.py`); pruebas `test_cancelacion_cliente.py`. **Corrección:** esta fila decía «Implementado» con `POST /api/pedidos/{id}/cancelar`, pero esa ruta es solo del Mozo (EN_MESA) y no existía endpoint de cliente; se creó en el Paso 21. El cliente sigue limitado a RECIBIDO; el administrador puede cancelar por reclamo desde EN_PREPARACION o LISTO al reembolsar (excepción documentada en RN-05) |
| RF-PED-11 | Implementado | `pedidos/application/alerta_demora.py`, `GET /api/admin/alertas-demora`; E2E `paso19-alertas-demora` |
| RF-PAG-01 a 04 | Implementado | `pagos/`; pruebas `test_pago_service.py`, `test_pago_jobs.py`. Los E2E con el sandbox real (`@mp`) son opcionales y no entran en el CI obligatorio |
| RF-PAG-05 | Implementado | Constancia interna de pago (no comprobante SUNAT) para pagos en línea: número `RA-AAAA-NNNNNNNN` asignado al confirmar (`pagos/application/confirmation.py`) o al pedirlo (`pagos/application/comprobante.py`), JSON y PDF (`pagos/presentation/comprobante_routes.py`, `fpdf2`). Pruebas `test_comprobante_dominio.py`, `test_comprobante.py`, E2E `fase3-comprobante`. Desde el sub-bloque B2 también cubre pagos presenciales (en mesa; Mozo, Administrador y Super Admin de la sede, sin correo). |
| RF-PAG-06 | Implementado (Paso 21) | `pagos/domain/reembolso.py`, `pagos/application/reembolso.py` (`ServicioReembolsos`), adaptadores `pagos/infrastructure/reembolso_gateway.py` y `reembolso_repository.py`, `pagos/presentation/reembolso_routes.py`; publica `pago_reembolsado` tras el commit. Pruebas `test_reembolso*.py`; sandbox de Mercado Pago verificado con tarjeta y Yape. Correo de reembolso implementado en B2 (`enviar_correo_reembolso`); reembolso parcial descartado (la spec dice totales). **Pendiente:** reembolso de pagos presenciales, reconciliación de reembolsos externos. Desde el Paso 27, los reportes excluyen los pagos reembolsados de las ventas netas, según [la regla D1](../../docs/reportes-ventas.md#regla-de-negocio) |
| RF-PAG-06 (V18) | Implementado | Pago tardío (`pagos/application/pago_tardio.py`, guarda en `confirmation.py`), job de reintento (`presentation/jobs.py`, `scheduler.py`), devolución manual (`application/devolucion_manual.py`, `POST /api/admin/pagos/{id}/devolucion-manual`), anulación en origen (`application/anulacion.py`) y cancelación del personal con reembolso (`PATCH /api/pedidos/{id}/estado`). Pruebas `test_pago_tardio.py` (unitaria e integración), `test_cancelar_pedido_pagado_patch.py`, E2E `fase3-pago-tardio`, script `verificar_pago_tardio_concurrente.py`. **Pendiente:** correo, reembolso parcial y `date_of_expiration` de PagoEfectivo (necesita una cuenta de Mercado Pago con PagoEfectivo funcional para conocer sus límites; Fase 4) |
| RF-PAG-06 (V18c) | Implementado | La devolución manual (`application/devolucion_manual.py`) cancela el pedido activo (RECIBIDO, EN_PREPARACION, LISTO) con la cancelación común cuando el método no admite reembolso automático, cubre ENTREGADO (solo el pago; `pago_reembolsado` con `origen = devolucion_manual` para revertir puntos) y sigue aceptando cualquier método online sobre un pedido CANCELADO. Pruebas `test_devolucion_manual_activa.py`, `tests/unit/test_devolucion_manual_v18c.py`, escenario 5 de `verificar_pago_tardio_concurrente.py`. Sin E2E: la ruta de desarrollo solo crea pagos de tarjeta y PagoEfectivo no se puede crear en el sandbox |
| RF-PAG-07 | Implementado | `POST /api/cuentas/{id}/cierre` |
| RF-RES-01, 02, 03, 04, 06, 07, 08 | Implementado | `reservas/presentation/routes.py`; E2E `paso18-reservas-sede` y `paso22-reservas-invitado-registrado`; reserva de registrado e invitado con token (Clean 6.73 a 6.77) |
| RF-RES-05 | Implementado | Módulo `lista_espera/` (`domain/reglas.py`, `application/service.py`, `infrastructure/`, `presentation/routes.py`), tabla `lista_espera` (migración `a7d3e9b1c846`), tarea periódica de 60 s. Inscribe registrado e invitado, avisa en FIFO con el invariante por franja y marca `CONVERTIDA`. Pruebas: `tests/unit/modules/lista_espera/`, `tests/integration/test_lista_espera.py`, `tests/integration/test_lista_espera_socketio.py`, `scripts/verificar_lista_espera_concurrente.py` (MySQL, 6 escenarios × 20), E2E `fase3-lista-espera` |
| RF-FID-01 a 05 | Implementado | `fidelizacion/`; E2E `paso21-fidelizacion`; `scripts/verificar_puntos_concurrentes.py` |
| RF-INV-01 a 07 | Implementado | `inventario/`; E2E `paso17-inventario`; `test_inventario_pagos.py` |
| RF-ADM-01, 05, 06 | Implementado | La sede desactivada rechaza pedidos nuevos (409 `SEDE_INACTIVA`, `pedidos/domain/sede.py`; pruebas `test_pedido_sede_inactiva.py`) y reservas (404) — HU-48 CA2. `sedes/`, `GET /api/admin/auditoria`, `GET/PUT /api/admin/parametros`; E2E `paso14`, `paso15`, `paso16` |
| RF-ADM-02 | Parcial | `GET /api/admin/dashboard` mantiene las métricas operativas del día. La pantalla del Paso 27 usa `GET /api/admin/reportes/ventas` para mostrar gráficos y desgloses por día, producto y método. El Súper Admin puede elegir una sede o consultar el consolidado ([evidencia](../../docs/reportes-ventas.md)) |
| RF-ADM-03, 04 | Implementado (Paso 27) | `reportes/application/service.py` usa D1 para rango consolidado y `reportes/infrastructure/exportadores.py` genera Excel/PDF desde ese mismo resumen. Hasta 31 días descarga con `GET /api/admin/reportes/ventas/exportar`; de 32 a 366 se encola en RQ con `POST /api/admin/reportes/ventas/exportar/solicitudes`, resultado Redis TTL 1 h, aviso Socket.IO privado y descarga restringida al solicitante. Ambos conservan roles y registran `EXPORTAR/reportes` sin datos de ventas. |
| RF-NOT-01, 02, 06, 07 | Implementado | `notificaciones/`; pruebas de Socket.IO |
| RF-NOT-03 | Parcial | Se notifica la confirmación del pago; el aviso de fallo no se verificó. **Implementado (Paso 19):** el comprobante llega por correo (PDF adjunto) al cliente registrado con correo y al invitado con el correo que dio al comprar, por una tarea RQ posterior al commit; en desarrollo se guarda como `.eml` (`MAIL_BACKEND=archivo`) y con Redis caído o sin worker el correo no sale (la confirmación del pago no se ve afectada). SMTP real: Fase 4 |
| RF-NOT-04 | Implementado (sin correo) | Implementado (Clean 6.76) el aviso en vivo de reserva creada, cancelada y con llegada registrada al dueño (`usuario_{id}` o `reserva_{id}`) y al administrador de la sede (`tests/integration/test_reservas_socketio.py`). **Implementado también (HU-38)** el aviso de mesa liberada: el evento `lista_espera_actualizada` (`{id, estado, sede_id, fecha, hora}`) llega a la sala `lista_espera_{id}`, a la que solo se une el dueño (JWT) o el invitado con el token de esa entrada, verificado en el servidor (`tests/integration/test_lista_espera_socketio.py`, Socket.IO real). Estado: **Implementado** salvo el correo/SMS, que sigue pendiente |
| RF-NOT-05 | Implementado | Alertas de demora (`pedido_demorado`) y de inventario (`alerta_inventario`) |
| RF-KDS-01 a 06 | Implementado | `cocina/`; E2E `paso12-kds-cocina` |
| RF-MES-01 a 08, 10, 11, 12 | Implementado | `atencion_mesa/`; E2E `paso20-atencion-mesa`; `scripts/verificar_cuentas_concurrentes.py` |
| RF-MES-09 | Pendiente | Pedido por QR (HU-58, 2.ª etapa) fuera de alcance de la implementación actual |

### 5.12 Correcciones respaldadas por código (Fase 01)

La spec adopta lo implementado en estos puntos (detalle y evidencia en `docs/notas-divergencias-specs.md`):

1. **RF-RES-04, RF-RES-07 y HU-39.** Se marca *Asistió* con `POST /api/reservas/{id}/asistio` (o `PATCH /api/reservas/{id}/estado`); solo el día de la reserva y desde `confirmada`; con la mesa ocupada responde 409 (RN-22). El No-show manual es `POST /api/reservas/{id}/no-show` y el automático corre cada 60 s tras `reserva_tolerancia_min` (15); **no existe el estado `no_show`**: la reserva pasa a `cancelada`. No hay columna `hora_fin`: se calcula como `hora + reserva_duracion_min` (90). Los estados se guardan en minúscula (`pendiente`, `confirmada`, `asistio`, `completada`, `cancelada`).
2. **RF-MES-01 y RF-MES-06.** El tablero del Mozo se consulta con `GET /api/mesas/salon`; la entrega se registra con `PATCH /api/pedidos/{id}/estado` (`ENTREGADO`), transición que el Mozo solo puede hacer en pedidos `EN_MESA`. Al abrir una cuenta, el 409 incluye un `codigo`: `mesa_con_cuenta_abierta`, `reserva_asistio_pendiente` o `aviso_reserva_proxima` (este último con la hora y `requiere_confirmacion`). Cancelar un pedido en mesa que no está en `RECIBIDO` responde 422.
3. **RN-16.** La auditoría incluye al rol MOZO y, sin agregar acciones al ENUM, registra el cierre de cuenta y la liberación de mesa como `EDITAR` sobre `cuentas`/`mesa` y la apertura de cuenta como `CREAR` (con `aviso_reserva_confirmado` si aplica). También audita `catalogo_cupones` y `fidelizacion_niveles`.
4. **RN-08, RN-09, RN-10 y RF-FID.** Los puntos se calculan sobre `pedidos.total` (incluye delivery y ya descuenta el cupón), redondeado hacia abajo, con el multiplicador del nivel vigente al acreditar. Los niveles suben al instante y solo bajan en la tarea diaria (03:00 Lima). El cupón se marca `USADO` al crear el pedido y vuelve a `DISPONIBLE` (o queda `VENCIDO`) si el pedido se cancela antes de entregarse; en ese caso `pedidos.cupon_id` se anula. `POST /api/pedidos` acepta `cupon_codigo` **opcional**, solo para clientes con sesión (invitado: 403; cupón ajeno: 404). Un reembolso (cuando exista) no deja el saldo bajo 0, pero registra el movimiento `REVERTIDO` completo.
5. **RN-23 y HU-58.** La identificación del cliente en mesa **sigue fuera de alcance**: `cuenta_cerrada` se publica con `usuario_id` nulo y el consumidor de Fidelización acreditaría en cuanto el evento (o el pedido) traiga el usuario; hoy solo está probado con eventos sintéticos.
6. **RF-ADM-02.** `GET /api/admin/dashboard`: `reservas_hoy` se filtra por sede (ADMIN_SEDE: la de su token; SUPER_ADMIN: global, o la de `?sede_id=N`), y `ingresos_estimados` suma solo pedidos con `estado_pago = CONFIRMADO` y no cancelados (commit Clean 6.69).
7. **RN-12.** La **anticipación mínima** de 60 min (parámetro `reserva_anticipacion_min`, sembrado) se exige al reservar a invitados y registrados: 400 con campo `hora`; `GET /api/reservas/disponibilidad` deja de sugerir horarios dentro del margen (Clean 6.70). El **horario de atención** sale de `sedes.hora_apertura` y `hora_cierre` (admite cruce de medianoche, incluye apertura y cierre): fuera de él, 400 con campo `hora` (Clean 6.71). Los parámetros `horario_apertura` y `horario_cierre` solo quedan como respaldo.
8. **RF-ADM-06 / RN-11.** Además de `reserva_duracion_min`, el cruce de horarios usa el parámetro `bloqueo_reserva_horas` (2 h por defecto, no sembrado); son conceptos distintos.
9. **Reservas de invitado y registrado (decisión de producto de la Fase 01; Clean 6.73 a 6.77).** Antes se consideró un defecto que `reserva` no tuviera `usuario_id`; la decisión es que **la reserva puede hacerla un invitado o un cliente registrado**. Registrado: `usuario_id` del JWT, nombre y contacto opcionales (de su perfil), `GET /api/reservas/mis-reservas`. Invitado: nombre y contacto obligatorios y `token_seguimiento` en el 201 (una sola vez). Consulta y cancelación por `GET /api/reservas/codigo/{codigo}` y `POST /api/reservas/codigo/{codigo}/cancelar` con `X-Reserva-Token` o el JWT del dueño; `POST /api/reservas/cancelar` conserva su contrato para reservas anteriores (solo el código) y exige token o JWT para las nuevas; todo rechazo es un 404 idéntico y estos endpoints tienen límite de peticiones. Frontend: `/reservas/codigo/:codigo` y "Mis reservas" en Mi cuenta.
10. **KDS e índices.** El KDS no tiene índice propio: ordena por `COALESCE(pagado_at, enviado_cocina_at)` y se mide en la prueba de carga de la Fase 4. Los cuatro índices de rendimiento agregados están en `database.md` §4.
10. **RF-PED-11 / RN-03.** La alerta de demora en un pedido en mesa se mide desde `enviado_cocina_at`; la autocancelación y la conciliación excluyen `EN_MESA` y `canal = PRESENCIAL`.
11. **RNF-16.** La zona America/Lima se resuelve con un reloj único (`app/core/domain/tiempo.py`); las columnas guardan hora local de Lima sin zona.

---

## 6. Reglas de negocio

| ID | Regla |
|----|-------|
| RN-01 | Todo pedido, reserva, producto, insumo y mesa pertenece a **una sola sede**. La sede seleccionada por el cliente (RF-MEN-00) es el punto de partida del flujo: determina qué carta, inventario, mesas y tiempos de entrega se usan. |
| RN-02 | Un carrito solo puede contener productos de la sede seleccionada. Si el cliente cambia de sede, el carrito se vacía (previa confirmación). |
| RN-03 | Un pedido no entra a cocina sin pago confirmado. Un pedido sin pago confirmado en 30 min *(configurable)* se cancela automáticamente. **Excepción (pedidos en mesa):** los pedidos de modalidad *en mesa* entran a cocina sin pago previo y se pagan al cerrar la cuenta; por lo mismo quedan **excluidos** de la cancelación automática por falta de pago. |
| RN-03 (V18) | Un pago aprobado **después** de cancelarse el pedido (p. ej. por la expiración de 30 min, que no cambia) no revive el pedido ni descuenta stock: el dinero se devuelve automáticamente (tarjeta y Yape) o queda «por devolver» con alerta y devolución manual (PagoEfectivo u otro método sin reembolso automático). La expiración procesa un pedido por transacción (pago → pedido) para no cruzarse con la aprobación. |
| RN-04 | El precio del producto se guarda en el detalle del pedido al momento de la compra; cambios posteriores de precio no afectan pedidos existentes. |
| RN-05 | Solo se cancela un pedido en estado **Recibido**. Si ya estaba pagado, se genera reembolso. **Excepción por reclamo (Paso 21):** al reembolsar un pago, el Administrador de Sede o el Super Admin pueden cancelar también un pedido En preparación o Listo (el cliente sigue limitado a Recibido); un pedido Entregado reembolsado no cambia de estado. En un pedido en mesa lo cancela el Mozo (RF-MES-11); no hay reembolso porque aún no se cobró, y si ya se había enviado a cocina se revierte el stock. |
| RN-05 (V18) | Cancelar por el personal un pedido con pago en línea confirmado exige reembolso (atómico) y solo lo hacen ADMIN_SEDE y SUPER_ADMIN; COCINA conserva su permiso solo para pedidos sin pago confirmado. |
| RN-05 (V18c) | La excepción a RN-05 incluye la devolución manual del administrador sobre un pedido pagado con un método no reembolsable: cancela el pedido activo (RN-06: CANCELADO es una transición válida desde RECIBIDO, EN_PREPARACION y LISTO) o, si ya fue entregado, solo cambia el pago. El cliente no puede cancelar un pedido pagado con un método no reembolsable. |
| RN-06 | Los estados de un pedido solo avanzan en orden; no se retrocede. |
| RN-07 | Un producto agotado (manual o automático) no se puede agregar al carrito. |
| RN-08 | Puntos: 1 punto por cada S/ 1.00 pagado *(configurable)*; se acreditan cuando el pedido pasa a **Entregado**. En los pedidos **en mesa** (solo si el cliente se identificó, RN-23) se acreditan al **cerrar la cuenta**, cuando el pedido ya está pagado. Un pedido reembolsado revierte sus puntos *(Implementado en el Paso 21: el evento `pago_reembolsado` los revierte una sola vez; el nivel se recalcula en la tarea diaria de las 03:00)*. |
| RN-09 | Niveles por puntos acumulados en los últimos 12 meses: Bronce 0–499, Plata 500–1 499, Oro ≥ 1 500 *(configurable)*. Plata y Oro multiplican los puntos ganados (×1.25 y ×1.5). |
| RN-10 | Un cupón es de un solo uso, pertenece a un cliente y tiene fecha de vencimiento. Solo se aplica un cupón por pedido. |
| RN-11 | Una mesa no puede tener dos reservas que se crucen en horario. Duración estándar de una reserva: 90 min *(configurable)*. |
| RN-12 | Las reservas solo se aceptan dentro del horario de atención de la sede (`sedes.hora_apertura` y `hora_cierre`) y con al menos 1 h de anticipación (parámetro `reserva_anticipacion_min`, 60 por defecto). |
| RN-13 | El invitado no acumula puntos ni guarda favoritos ni calificaciones. **Sí puede reservar una mesa** (y, cuando exista, anotarse en la lista de espera). |
| RN-14 | Solo califica un producto quien lo compró en un pedido entregado; una calificación por producto por cliente (editable). **Verificado (Paso 26):** pedido ENTREGADO del propio usuario que contenga el producto y con el pago NO reembolsado (precisión del estudiante); un pedido EN_MESA no se crea con `usuario_id` (`atencion_mesa/infrastructure/repositories.py`, `cuenta_cerrada` publica `usuario_id: None`, HU-58 fuera de alcance), así que no puede ligarse a un cliente registrado y queda excluido de forma natural; los invitados no califican. Si el pedido se reembolsa después de calificar, la calificación se conserva. |
| RN-15 | La cuenta de Cocina solo puede ver y mover pedidos de su sede; no accede a precios, pagos ni reportes. |
| RN-16 | Toda acción de creación, edición, eliminación o reembolso hecha por A3 o A4 queda en el registro de auditoría. También el cierre de cuenta, la liberación manual de mesas y la confirmación del aviso de reserva hechos por el Mozo (A5). |
| RN-17 | Una **cuenta** agrupa uno o varios pedidos de una misma mesa. Está **Abierta** mientras se atiende y pasa a **Cerrada** al registrar el pago. Una mesa no puede tener más de una cuenta abierta a la vez. |
| RN-18 | Los pedidos en mesa se pagan al cerrar la cuenta, en efectivo o tarjeta, como **cobro presencial** (manual, sin webhook). El total de la cuenta es la suma de sus pedidos. |
| RN-19 | El inventario de un pedido en mesa se descuenta al **enviarlo a cocina** (momento en que aparece en el KDS en *Recibido*), no al pagar. Solo Cocina mueve el pedido a *En preparación* y *Listo*. En delivery y recojo sigue descontándose al confirmarse el pago (RF-INV-03). |
| RN-20 | Estados de una mesa: **Libre, Reservada, Ocupada**. Al confirmar la llegada de una reserva (*Asistió*) la mesa pasa a **Ocupada**; al **cerrar la cuenta** pasa a **Libre**. Si una reserva *Asistió* no llega a abrir cuenta, al pasar su hora de fin la mesa vuelve a **Libre** (tarea automática, o antes por liberación manual del Mozo o del Administrador de Sede). Una mesa con cuenta abierta nunca se libera por este medio. |
| RN-21 | Si el Mozo va a abrir una cuenta para un cliente sin reserva en una mesa que tiene una reserva confirmada dentro de los próximos 90 min *(configurable, duración estándar)*, el sistema **avisa** al Mozo (con la hora de la reserva) y **no bloquea**: puede abrir la cuenta si confirma que el cliente terminará a tiempo. Solo se **bloquea** si la mesa ya tiene una cuenta **abierta** o una reserva en estado *Asistió* pendiente de abrir cuenta (en ese caso la cuenta se abre desde esa reserva). Una mesa **Ocupada** (cuenta abierta) no se ofrece a reservas en ese horario. |
| RN-22 | Si un cliente con reserva llega y su mesa está **Ocupada**, el Mozo o el Administrador de Sede le asignan otra mesa libre de capacidad similar. |
| RN-23 | El pedido en mesa es **anónimo** y no acumula puntos ni fidelización, salvo que el cliente se identifique con su cuenta. |
| RN-24 | El Mozo (A5) solo ve y opera las mesas, cuentas y pedidos en mesa de su sede; no accede a reportes, inventario, gestión de cuentas de usuario ni a otras sedes. |

---

## 7. Requisitos no funcionales

| ID | Atributo | Requisito |
|----|----------|-----------|
| RNF-01 | Escalabilidad | Soportar 500–1 000 usuarios conectados a la vez entre las 3 sedes. El objetivo ampliado del Sprint 3 es validar hasta 2000 en AWS conforme al [plan de capacidad](../../docs/despliegue.md#5-sondas-observabilidad-y-capacidad). |
| RNF-02 | Rendimiento | Consulta de la carta: p95 ≤ 500 ms (servida desde caché). Operaciones de escritura (crear pedido): p95 ≤ 1.5 s bajo carga objetivo. |
| RNF-03 | Tiempo real | Un cambio de estado llega al cliente y al KDS en ≤ 2 s. |
| RNF-04 | Disponibilidad | Objetivo 99 % mensual en horario de atención. |
| RNF-05 | Elasticidad | Backend sin estado (stateless) para permitir autoescalado horizontal. |
| RNF-06 | Seguridad | Contraseñas con hash (bcrypt); HTTPS obligatorio; JWT firmado con expiración; RBAC por rol y sede. |
| RNF-07 | Seguridad | Límite de peticiones en login, registro y pagos (Flask-Limiter). |
| RNF-08 | Seguridad | Validación estricta de toda entrada en el backend; nunca se confía en el frontend. |
| RNF-09 | Seguridad | No se almacenan datos de tarjeta; el pago se tokeniza en Mercado Pago. La notificación (webhook) se verifica antes de aceptarse. |
| RNF-10 | Integridad | Un mismo webhook o reintento no puede duplicar un pago ni un descuento de stock (idempotencia). |
| RNF-11 | Usabilidad | Web responsiva usable desde 360 px de ancho; KDS legible en tablet. |
| RNF-12 | Mantenibilidad | Monolito modular: cada módulo con sus capas (rutas, servicios, modelos) y dependencias explícitas entre módulos. **Real:** capas `domain`/`application`/`infrastructure`/`presentation` por módulo, verificadas por `tests/architecture/test_clean_dependencies.py` en CI (ADR-14). |
| RNF-13 | Mantenibilidad | API documentada con OpenAPI mediante Flasgger. **Estado: Implementado.** 144 operaciones registradas al 26/11/2026, Swagger UI en `/apidocs/` al habilitarlo y [especificación exportada](../../docs/openapi/openapi.json). |
| RNF-14 | Observabilidad | Errores del backend y frontend registrados en Sentry. **Estado: Pendiente** (sin integración de Sentry). |
| RNF-15 | Portabilidad | Todo el sistema se levanta con Docker Compose. **Estado: Parcial** (existen `docker-compose.yml`, `Dockerfile` y `docs/ci-docker.md`; el tiempo de arranque no se midió). |
| RNF-16 | Idioma y moneda | Interfaz en español; moneda soles (S/); zona horaria America/Lima. **Real:** reloj único America/Lima; las columnas guardan hora local sin zona (`database.md` §1). |

> **Nota sobre RNF-02:** los valores de p95 (500 ms para la carta y 1.5 s para escrituras) son metas técnicas propias definidas para este proyecto, no un requisito impuesto por el docente. Se fijaron como referencia razonable para una web de pedidos con caché, y sirven para medir el sistema en las pruebas de carga.

> El detalle medible de cada atributo (estímulo, respuesta, medida) se desarrolla en `quality-scenarios.md`.

> **Límite conocido del seguimiento de invitado:** el token se conserva en el almacenamiento local del navegador por código de pedido y se borra al llegar a Entregado o Cancelado. Si el invitado cambia de dispositivo o borra los datos del navegador, pierde el acceso de seguimiento de ese pedido.

---

## 8. Restricciones

| ID | Restricción |
|----|-------------|
| RES-01 | Backend: Python + Flask + SQLAlchemy + Flask-JWT-Extended. |
| RES-02 | Frontend: React + Vite + Tailwind + GSAP/ScrollTrigger. |
| RES-03 | Base de datos: MySQL 8.0. |
| RES-04 | Caché y colas: Amazon ElastiCache Valkey con protocolo Redis. Tiempo real: Socket.IO. |
| RES-05 | Pagos: Mercado Pago. Imágenes: Cloudinary. |
| RES-06 | Estilo arquitectónico: monolito modular en capas, cliente-servidor. |
| RES-07 | Se parte del repositorio `polleria-lena-carbon`, renombrado y ampliado. |
| RES-08 | Proyecto individual, plazo de 4 meses, metodología Scrum + SDD. |

---

## 9. Resumen del MVP

| Módulo | Requisitos MVP |
|--------|----------------|
| Autenticación | RF-AUT-01 a 06, 08 |
| Menú Digital | RF-MEN-00 a 05 |
| Pedidos | RF-PED-01 a 07 |
| Pagos | RF-PAG-01 a 03 |
| KDS | RF-KDS-01 a 06 |
| Notificaciones (mínimas del flujo) | RF-NOT-01, 02, 06 |
| Administración (sedes) | RF-ADM-01 |

Todo lo demás es incremento. El módulo de **Atención en Mesa (MES)** es íntegramente incremento (INC): se construye en la Fase 3, después de Reservas completo (núcleo e incremento), y no altera ningún requisito del MVP ya entregado.

---

## 10. Puntos abiertos

- **Plantilla del informe del docente**: se adaptará este contenido cuando la entregue.
- **Cobro presencial con tarjeta (RF-PAG-07):** definir si el pago con tarjeta en mesa se registra solo como dato (manual) o se integra con un POS/Point de Mercado Pago. Por ahora se especifica como registro manual, sin webhook.


### Continuación segura de checkout y pago

- El cliente conserva el pedido existente al reintentar el checkout con la misma clave y los mismos datos.
- La pasarela recibe una clave estable por intento. El cobro requiere JWT del propietario o el token del invitado, un pedido vigente a distancia y ningún otro intento activo.
- En Takeaway, la titularidad del pedido y el contacto del destinatario se conservan por separado. La acreditación por entrega corresponde al titular con rol Cliente. Los comprobantes y avisos de reembolso usan el correo del destinatario cuando está registrado o el de la cuenta de un cliente.
- Seguimiento permite iniciar, consultar o reintentar pagos según el estado. Los tickets vigentes de PagoEfectivo ya emitidos conservan la consulta de instrucciones. Los pagos presenciales conservan el cierre de cuenta del mozo.
- La constancia PDF mantiene su autorización original. El navegador del invitado conserva la credencial para descargarla después de la entrega.

### Promoción coordinada del Sprint 3

Un push en `sprint3/despliegue` solo promueve el SHA exacto que aprueba el CI requerido y sigue en la punta protegida. La ruta automática es `ci.yml → cd.yml`. El modo excepcional exige el SHA explícito y conserva los mismos controles.

El backend se publica por digest ARM64 con escaneo aprobado. Solo se admite el cambio de esquema versionado y compatible, con verificación de RDS, respaldo identificable y una tarea ECS acotada. La versión anterior debe seguir funcionando sobre el esquema resultante. Pages se publica después de comprobar el backend y su compatibilidad con el frontend instalado. Ante un fallo, deben confirmarse el despliegue anterior de Pages y sus orígenes antes de revertir ECS.

### Primera transición del contrato de checkout

El cambio del contrato de pagos de invitados debe cerrar temporalmente solo los POST que crean un pedido web, un Takeaway o un intento de pago. Los webhooks, el seguimiento y las operaciones existentes fuera de esas rutas deben conservar su flujo. Mantener la autorización, los métodos admitidos y la idempotencia de pedidos y pagos.
