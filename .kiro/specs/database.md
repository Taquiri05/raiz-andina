# database.md — Raíz Andina

**Sistema Integral de Pedidos y Gestión — Cadena Raíz Andina (3 sedes, Ayacucho)**
Curso: Arquitectura de Software (IS488, G2) · Autor: Jhonatan Conde Taquiri (27221201) · Metodología: Scrum + SDD

> Modelo de datos del sistema. Motor: **MySQL 8.0** (ADR-02). Los requisitos y reglas citados (RF-xx, RN-xx) están en `requirements.md`; la organización por módulos, en `architecture.md`.

> **Cambio de alcance (02/11/2026) — Atención en mesa (rol MOZO).** Es 100 % aditivo: valores nuevos en ENUM, columnas **nulas** y una tabla nueva (`cuentas`). Ningún pedido, pago ni reserva existente cambia. Lo agregado va marcado como *(Atención en mesa)*.

> **Actualización de la Fase 01 (corte 07/11/2026).** El esquema se contrastó con los modelos (`backend/app/models`), las 12 migraciones de Alembic (head `d8c3f5a1b7e9`) y `seed.py`. Los bloques **Real** indican lo implementado y prevalecen sobre el texto de diseño que los precede. Las tablas que no existen en el código se conservan como requisito y se marcan **Pendiente**. Los nombres reales de las tablas de reservas son **`mesa`** y **`reserva`** (singular, heredados del MVP); el diagrama de §2 y el resto del documento usan los nombres de diseño `mesas` y `reservas`.

---

## 1. Convenciones

| Tema | Convención |
|------|------------|
| Motor / charset | InnoDB · `utf8mb4` · `utf8mb4_0900_ai_ci` |
| Nombres | Tablas y columnas en español, `snake_case`, tablas en plural |
| Llave primaria | `id INT UNSIGNED AUTO_INCREMENT`. **Real:** `INT` con signo (todas las PK y FK del proyecto; `auditoria.id` es `BIGINT`) |
| Llaves foráneas | `<entidad>_id`, con `ON DELETE RESTRICT` salvo que se indique |
| Dinero | `DECIMAL(10,2)` en soles (S/) |
| Cantidades de insumo | `DECIMAL(10,3)` |
| Fechas | **Real (decisión de diseño):** reloj único **America/Lima** (sin horario de verano); las columnas `DATETIME` guardan la **hora local de Lima sin zona**. Todo "ahora" sale de `app/core/domain/tiempo.py` (puerto `Clock`), independiente de la zona del servidor; no hay conversión al mostrar. `scheduler.py` expresa el cron en UTC porque `rq-scheduler` lo exige. Evidencia: Clean 6.50, `docs/notas-divergencias-specs.md` §8 |
| Auditoría básica | Toda tabla principal tiene `created_at` y `updated_at` |
| Borrado | **Lógico** (`activo = 0`) en entidades referenciadas por historial (usuarios, productos, mesas, insumos, sedes). Nunca se borra un pedido ni un pago |
| Estados | `ENUM` con valores en MAYÚSCULAS. **Real:** excepto `reserva.estado` (`pendiente`, `confirmada`, `asistio`, `completada`, `cancelada`) y los ENUM de `mesa.tipo_ocasion` / `reserva.tipo_ocasion` (`familiar`, `romantica`, `reunion`), que están en minúscula |
| Pertenencia a sede | Toda tabla operativa tiene `sede_id` directo o heredado de su padre (RN-01) |

---

## 2. Diagrama entidad-relación

```mermaid
erDiagram
    SEDES ||--o{ USUARIOS : "emplea (A2, A3, A5)"
    SEDES ||--o{ PRODUCTOS : ofrece
    SEDES ||--o{ PEDIDOS : recibe
    SEDES ||--o{ MESAS : tiene
    SEDES ||--o{ RESERVAS : recibe
    SEDES ||--o{ INSUMOS : almacena
    SEDES ||--o{ PARAMETROS : configura
    SEDES ||--o{ RECOMENDACIONES_DIA : publica

    CATEGORIAS ||--o{ PRODUCTOS : agrupa
    PRODUCTOS ||--o{ PRODUCTO_ETIQUETAS : lleva
    PRODUCTOS ||--o{ RECETAS : "se prepara con"
    INSUMOS ||--o{ RECETAS : "forma parte de"
    INSUMOS ||--o{ MOVIMIENTOS_INVENTARIO : registra

    USUARIOS ||--o{ PEDIDOS : realiza
    USUARIOS ||--o{ FAVORITOS : marca
    USUARIOS ||--o{ CALIFICACIONES : califica
    PRODUCTOS ||--o{ FAVORITOS : ""
    PRODUCTOS ||--o{ CALIFICACIONES : ""

    PEDIDOS ||--|{ PEDIDO_DETALLES : contiene
    PRODUCTOS ||--o{ PEDIDO_DETALLES : ""
    PEDIDOS ||--o{ PEDIDO_HISTORIAL_ESTADOS : "cambia de estado"
    PEDIDOS ||--o{ PAGOS : "se paga con"

    MESAS ||--o{ RESERVAS : asignada
    SEDES ||--o{ CUENTAS : registra
    MESAS ||--o{ CUENTAS : "se atiende en"
    USUARIOS ||--o{ CUENTAS : "abre (mozo)"
    CUENTAS ||--o{ PEDIDOS : agrupa
    CUENTAS ||--o{ PAGOS : "se cobra con"
    MESAS ||--o{ PEDIDOS : "ligado a"
    USUARIOS ||--o{ PEDIDOS : "toma (mozo)"
    USUARIOS |o--o{ RESERVAS : "hace (opcional: puede ser un invitado)"
    USUARIOS ||--o{ LISTA_ESPERA : espera

    USUARIOS ||--o| CUENTAS_FIDELIZACION : posee
    USUARIOS ||--o{ MOVIMIENTOS_PUNTOS : acumula
    CATALOGO_CUPONES ||--o{ CUPONES : genera
    USUARIOS ||--o{ CUPONES : canjea
    CUPONES |o--o| PEDIDOS : "se aplica a"

    USUARIOS ||--o{ AUDITORIA : ejecuta
    USUARIOS ||--o{ TOKENS_RECUPERACION : solicita
```

> **Real:** `MESAS` es la tabla `mesa` y `RESERVAS` es la tabla `reserva`. `LISTA_ESPERA` **existe desde la Fase 3** (tabla `lista_espera`); `FAVORITOS`, `CALIFICACIONES`, `PRODUCTO_ETIQUETAS` y `RECOMENDACIONES_DIA` **existen desde el Paso 26** (tablas `favoritos`, `calificaciones`, `producto_etiquetas`, `recomendaciones_dia`). En el diagrama `LISTA_ESPERA` la relación con `USUARIOS` es **opcional** (`usuario_id` nulo = invitado). Tablas reales que el diagrama no muestra: `PEDIDO_ALERTAS_DEMORA`, `INCIDENTES_INVENTARIO`, `WEBHOOK_EVENTOS`. La relación `USUARIOS` – `RESERVAS` es **opcional** (`reserva.usuario_id` nulo = invitado), por decisión de producto de la Fase 01 (ver §3.6).

---

## 3. Tablas por módulo

Leyenda de columnas: **PK** llave primaria · **FK** llave foránea · **UQ** única · **NN** no nulo.

### 3.1 Sedes y parámetros (Administración Multisede)

#### `sedes`
| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT UNSIGNED | PK | |
| nombre | VARCHAR(80) | NN, UQ | |
| direccion | VARCHAR(200) | NN | |
| telefono | VARCHAR(20) | | |
| hora_apertura | TIME | NN | Horario de atención (RN-12) |
| hora_cierre | TIME | NN | |
| activa | BOOLEAN | NN, default 1 | |
| created_at / updated_at | DATETIME | NN | |

#### `parametros`
Valores *configurables* del sistema (RF-ADM-06).

| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT UNSIGNED | PK | |
| sede_id | INT UNSIGNED | FK → sedes, nulo | `NULL` = valor global |
| clave | VARCHAR(60) | NN | Ej. `pedido_alerta_min` |
| valor | VARCHAR(100) | NN | |
| descripcion | VARCHAR(200) | | |
| updated_at | DATETIME | NN | |

UQ(`sede_id`, `clave`). Si una sede no tiene valor propio, se usa el global.

Parámetros iniciales:

| Clave | Valor | Regla |
|-------|-------|-------|
| `pedido_alerta_min` | 15 | RF-PED-11 |
| `pedido_pago_expira_min` | 30 | RN-03 |
| `pago_conciliacion_min` | 5 | RF-PAG-04 |
| `reserva_tolerancia_min` | 15 | RF-RES-04 |
| `reserva_duracion_min` | 90 | RN-11; también la ventana de RN-21 (mesa `RESERVADA` y aviso al Mozo) |
| `reserva_anticipacion_min` | 60 | RN-12 |
| `puntos_por_sol` | 1 | RN-08 |
| `nivel_plata_min` / `nivel_oro_min` | 500 / 1500 | RN-09 |
| `multiplicador_plata` / `multiplicador_oro` | 1.25 / 1.5 | RN-09 |
| `tiempo_prep_promedio_min` | 15 | RF-PED-06 |
| `tiempo_delivery_min` | 20 | RF-PED-06 |
| `costo_delivery_fijo` | 5.00 | RF-PED-02 |

> **Real (`backend/seed.py`, `PARAMETROS_GLOBALES`).** Se siembran como parámetros globales: `pedido_alerta_min` (15), `pedido_pago_expira_min` (30), `pago_conciliacion_min` (5), `tiempo_prep_promedio_min` (15), `tiempo_delivery_min` (20), `costo_delivery_fijo` (5.00), `pedido_incremento_min_por_cola` (3; **no estaba en la spec**, lo usa el tiempo estimado), `reserva_duracion_min` (90), `reserva_tolerancia_min` (15), `puntos_por_sol` (1), `nivel_plata_min` (500), `nivel_oro_min` (1500), `multiplicador_plata` (1.25) y `multiplicador_oro` (1.5). `UQ(sede_id, clave)` se llama `uq_parametro_sede_clave`.
>
> **No sembrados (con valor por defecto en el código):** `bloqueo_reserva_horas` (2; fija el bloqueo de cruce de horarios de la reserva, distinto de `reserva_duracion_min`) y `horario_apertura` / `horario_cierre` (12:00 y 22:00), que **solo son respaldo**: el horario de atención de la sede sale de `sedes.hora_apertura` y `sedes.hora_cierre` (Clean 6.71). `reserva_anticipacion_min` (60, RN-12) **sí está sembrado** y se aplica desde Clean 6.70. Con la lista de espera se siembran además `lista_espera_ventana_min` (15) y `lista_espera_max_activas` (3).

### 3.2 Autenticación y Seguridad

#### `usuarios`
Un solo registro para los actores con cuenta (cliente, cocina, administrador de sede, súper administrador y mozo); el invitado **no** tiene fila (ver `pedidos`).

| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT UNSIGNED | PK | |
| nombre | VARCHAR(100) | NN | |
| email | VARCHAR(120) | NN, UQ | Login. **Real:** `VARCHAR(150)` |
| telefono | VARCHAR(20) | | |
| password_hash | VARCHAR(255) | NN | bcrypt (RNF-06) |
| rol | ENUM('CLIENTE','COCINA','ADMIN_SEDE','SUPER_ADMIN','MOZO') | NN | `MOZO` *(Atención en mesa)* |
| sede_id | INT UNSIGNED | FK → sedes, nulo | Obligatorio para COCINA, ADMIN_SEDE y MOZO; `NULL` para CLIENTE y SUPER_ADMIN |
| activo | BOOLEAN | NN, default 1 | RF-AUT-08 |
| ultimo_login_at | DATETIME | | |
| created_at / updated_at | DATETIME | NN | |

**Real:** el `CHECK` se llama `ck_usuario_sede_por_rol` (migración `b5e8d2a7c4f1`) y el índice funcional `uq_cocina_activa_por_sede` existe desde la migración inicial.

Regla verificada en el servicio (y con `CHECK`): `rol IN ('COCINA','ADMIN_SEDE','MOZO') ⇔ sede_id IS NOT NULL`. Puede haber **varios** MOZO activos por sede (el índice único de arriba solo limita a COCINA).

> **Regla adicional:** solo puede existir una cuenta con rol COCINA activa (`activo = 1`) por sede. Se garantiza con un índice único funcional (MySQL ≥ 8.0.13):
>
> ```sql
> CREATE UNIQUE INDEX uq_cocina_activa_por_sede ON usuarios (
>   (CASE WHEN rol = 'COCINA' AND activo = 1 THEN sede_id END)
> );
> ```
>
> Las filas que no cumplen la condición devuelven NULL, y MySQL no aplica la restricción de unicidad entre valores NULL, por lo que el índice solo actúa sobre las cuentas de cocina activas.

#### `tokens_recuperacion`
| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT UNSIGNED | PK | |
| usuario_id | INT UNSIGNED | FK → usuarios, NN | |
| token_hash | CHAR(64) | NN, UQ | SHA-256 del token enviado por correo |
| expira_at | DATETIME | NN | 30 min |
| usado_at | DATETIME | | Un solo uso (RF-AUT-07) |
| created_at | DATETIME | NN | |

> La revocación de JWT no usa tabla: vive en Redis (ver sección 5).

### 3.3 Menú Digital

#### `categorias`
Globales para las 3 sedes.

| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT UNSIGNED | PK | |
| nombre | VARCHAR(50) | NN, UQ | |
| orden | TINYINT UNSIGNED | NN | Orden en la carta |
| activa | BOOLEAN | NN, default 1 | |

Datos iniciales: Platos Criollos, Chifas, Alitas, Tallarines, Caldos, Bebidas, Postres.

> **Real:** columnas `nombre VARCHAR(100)`, `descripcion TEXT`, `orden SMALLINT` y **`activo`** (no `activa`).

#### `productos`
Cada sede tiene su propio catálogo (RN-01).

| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT UNSIGNED | PK | |
| sede_id | INT UNSIGNED | FK → sedes, NN | |
| categoria_id | INT UNSIGNED | FK → categorias, NN | |
| nombre | VARCHAR(100) | NN | |
| descripcion | VARCHAR(300) | | |
| precio | DECIMAL(10,2) | NN, CHECK > 0 | |
| imagen_url | VARCHAR(300) | | URL de Cloudinary |
| imagen_public_id | VARCHAR(150) | | Para reemplazar/borrar en Cloudinary |
| activo | BOOLEAN | NN, default 1 | Visible en la carta (RF-MEN-03) |
| agotado_manual | BOOLEAN | NN, default 0 | RF-MEN-05 |
| agotado_auto | BOOLEAN | NN, default 0 | Lo marca Inventario (RF-INV-05) |
| calificacion_promedio | DECIMAL(2,1) | NN, default 0 | **Obsoleta, sin uso** (el promedio sale de `calificaciones`) |
| calificacion_total | INT UNSIGNED | NN, default 0 | |
| created_at / updated_at | DATETIME | NN | |

> **Real:** `descripcion TEXT`, `imagen_url VARCHAR(500)`, `nombre VARCHAR(150)`; **no hay `CHECK precio > 0` en la base**; el único índice declarado es `uq_producto_sede_nombre`. No existe el índice (`sede_id`, `activo`, `categoria_id`) de §4.

UQ(`sede_id`, `nombre`). Un producto se puede pedir si `activo = 1 AND agotado_manual = 0 AND agotado_auto = 0` (RN-07).

#### `producto_etiquetas`
> **Implementada (Paso 26a, migración `e1a7c4d9b362`).**

| Campo | Tipo | Restricciones |
|-------|------|---------------|
| producto_id | INT | PK, FK `fk_producto_etiqueta_producto` → productos (ON DELETE CASCADE) |
| etiqueta | ENUM('MAS_VENDIDO','NUEVO','PICANTE') | PK |

Índice `ix_producto_etiquetas_etiqueta` (para filtrar la carta). «Más vendido» se asigna solo a mano; el automático queda para después del Paso 27.

#### `recomendaciones_dia`
> **Implementada (Paso 26a, migración `e1a7c4d9b362`).**

| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT | PK | |
| sede_id | INT | FK `fk_recomendacion_sede` → sedes (RESTRICT), NN | |
| producto_id | INT | FK `fk_recomendacion_producto` → productos (RESTRICT), NN | Que sea de la misma sede lo valida el servicio |
| fecha | DATE | NN | Fecha de Lima del reloj único |

UQ `uq_recomendacion_sede_fecha` (`sede_id`, `fecha`): un recomendado por sede y día; el reemplazo es un upsert (`INSERT … ON DUPLICATE KEY UPDATE`). Índice `ix_recomendaciones_dia_producto`. Diferencia con el diseño original: sin `created_at`/`updated_at` (no estaban definidos).

#### `favoritos`
> **Implementada (Paso 26b, migración `f3b8d1e5a470`).**

| Campo | Tipo | Restricciones |
|-------|------|---------------|
| usuario_id | INT | PK, FK `fk_favorito_usuario` → usuarios (ON DELETE CASCADE) |
| producto_id | INT | PK, FK `fk_favorito_producto` → productos (ON DELETE CASCADE) |
| created_at | DATETIME | NN (hora de Lima) |

Índice `ix_favoritos_producto`. Marcar es un upsert sin efecto si ya existe (idempotente).

#### `calificaciones`
> **Implementada (Paso 26b, migración `f3b8d1e5a470`).**

| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT | PK | |
| usuario_id | INT | FK `fk_calificacion_usuario` → usuarios (RESTRICT), NN | |
| producto_id | INT | FK `fk_calificacion_producto` → productos (RESTRICT), NN | |
| estrellas | SMALLINT | NN, CHECK `ck_calificacion_estrellas` (1 a 5) | El diseño decía TINYINT UNSIGNED; SMALLINT es portable a SQLite (pruebas) y el CHECK acota el rango |
| created_at / updated_at | DATETIME | NN | Hora de Lima; editable (RN-14) |

UQ `uq_calificacion_usuario_producto` (`usuario_id`, `producto_id`); índice `ix_calificaciones_producto` (para el GROUP BY del promedio). El upsert es atómico (una sola sentencia). La regla «solo si tiene un pedido ENTREGADO con ese producto y el pago no reembolsado» se valida en el servicio. **Los usuarios nunca se borran físicamente en la aplicación** (se desactivan); por eso la FK a `usuarios` es RESTRICT.

> **`productos.calificacion_promedio` y `productos.calificacion_total` están OBSOLETAS y SIN USO** (Paso 26, decisión del estudiante): el promedio y el total se calculan con un `GROUP BY` sobre `calificaciones`, que es la fuente de verdad. No se modifican ni se eliminan (quitarlas no sería un cambio aditivo).

### 3.4 Pedidos

#### `pedidos`
| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT UNSIGNED | PK | |
| codigo | CHAR(10) | NN, UQ | Código público (ej. `RA-7K2M9Q`); sirve al invitado para seguimiento |
| seguimiento_token_hash | VARCHAR(64) | nulo | SHA-256 del token de seguimiento de 32 bytes; se llena solo en pedidos de invitado y nunca se expone en respuestas |
| sede_id | INT UNSIGNED | FK → sedes, NN | Sede seleccionada (RF-MEN-00) |
| usuario_id | INT UNSIGNED | FK → usuarios, nulo | `NULL` = invitado |
| invitado_nombre | VARCHAR(100) | | Obligatorio si es invitado (RF-AUT-06) |
| invitado_telefono | VARCHAR(20) | | |
| invitado_email | VARCHAR(120) | | |
| modalidad | ENUM('DELIVERY','RECOJO','EN_MESA') | NN | `EN_MESA` *(Atención en mesa)*: lo crea el Mozo, ligado a una mesa y una cuenta |
| direccion_entrega | VARCHAR(250) | | Obligatoria si DELIVERY; solo aplica a DELIVERY |
| referencia | VARCHAR(200) | | |
| notas | VARCHAR(300) | | Indicaciones para cocina |
| estado | ENUM('RECIBIDO','EN_PREPARACION','LISTO','ENTREGADO','CANCELADO') | NN, default 'RECIBIDO' | RF-PED-04 |
| estado_pago | ENUM('PENDIENTE','CONFIRMADO','FALLIDO','REEMBOLSADO') | NN, default 'PENDIENTE' | Copia del último pago, para filtrar rápido |
| subtotal | DECIMAL(10,2) | NN | Suma de detalles |
| descuento | DECIMAL(10,2) | NN, default 0 | Por cupón |
| costo_delivery | DECIMAL(10,2) | NN, default 0 | |
| total | DECIMAL(10,2) | NN | subtotal − descuento + costo_delivery |
| cupon_id | INT UNSIGNED | FK → cupones, nulo, UQ | Un cupón por pedido (RN-10) |
| tiempo_estimado_min | SMALLINT UNSIGNED | | RF-PED-06 |
| pagado_at | DATETIME | | Hora de pago confirmado (pedidos en línea). Orden de la cola del KDS (RF-KDS-04) |
| mesa_id | INT UNSIGNED | FK → mesas, nulo | *(Atención en mesa)* Obligatorio si `EN_MESA`; `NULL` en las demás modalidades |
| mozo_id | INT UNSIGNED | FK → usuarios, nulo | *(Atención en mesa)* Mozo que tomó el pedido |
| cuenta_id | INT UNSIGNED | FK → cuentas, nulo | *(Atención en mesa)* Cuenta que agrupa el pedido |
| enviado_cocina_at | DATETIME | | *(Atención en mesa)* Hora en que el Mozo envió el pedido a cocina; reemplaza a `pagado_at` en el orden del KDS |
| estado_cambiado_at | DATETIME | NN | Para alerta de demora (RF-PED-11) |
| entregado_at | DATETIME | | |
| cancelado_motivo | VARCHAR(200) | | |
| created_at / updated_at | DATETIME | NN | |

> **Real (modelo `Pedido`, migraciones `e19a4f7c2d08`, `b5e8d2a7c4f1`, `d8c3f5a1b7e9`):** están `seguimiento_token_hash`, `mesa_id`, `mozo_id`, `cuenta_id`, `enviado_cocina_at`; `cupon_id` es `UNIQUE` con la FK `fk_pedido_cupon`; CHECK `ck_pedido_mesa_segun_modalidad` y `ck_pedido_mesa_sin_delivery`; índices `ix_pedidos_sede_modalidad_enviado` y `ix_pedidos_cuenta`. **No existe** el CHECK de invitado (`usuario_id`/`invitado_nombre`) ni `EN_MESA ⇒ cuenta_id y mozo_id` en la base: se validan en el servicio. El campo `cupon_id` se anula al devolver el cupón (la columna es única).

Reglas:
- `usuario_id IS NOT NULL OR invitado_nombre IS NOT NULL`, **salvo** `modalidad = 'EN_MESA'` (el pedido en mesa es anónimo, RN-23). La migración reemplaza el `CHECK` por la versión con esa excepción; ninguna fila existente cambia.
- `modalidad = 'DELIVERY' ⇒ direccion_entrega IS NOT NULL` (la dirección solo aplica a DELIVERY).
- `seguimiento_token_hash` guarda únicamente el hash del token de seguimiento; el valor crudo se devuelve una sola vez al crear el pedido de invitado y se valida con comparación en tiempo constante.
- **`modalidad = 'EN_MESA' ⇔ mesa_id IS NOT NULL`** (`CHECK`). Además, `EN_MESA ⇒ cuenta_id y mozo_id NOT NULL` (servicio); en DELIVERY y RECOJO los tres son `NULL`.
- `EN_MESA ⇒ costo_delivery = 0`.
- Un pedido `EN_MESA` nace en `RECIBIDO` con `estado_pago = 'PENDIENTE'` y `enviado_cocina_at = NULL` (aún no visible en cocina). Su `estado_pago` pasa a `CONFIRMADO` al cerrar la cuenta.
- **Entrada a cocina (KDS):** un pedido es visible en el KDS si `estado_pago = 'CONFIRMADO'` **o** (`modalidad = 'EN_MESA'` y `enviado_cocina_at IS NOT NULL`). El orden de la cola es `COALESCE(pagado_at, enviado_cocina_at)` ascendente (RF-KDS-04).

#### `pedido_detalles`
Precio congelado al momento de la compra (RN-04, ADR-07). **Real:** la tabla no tiene columna `subtotal` por línea (se calcula como `precio_unitario × cantidad`) ni `CHECK cantidad > 0` en la base.

| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT UNSIGNED | PK | |
| pedido_id | INT UNSIGNED | FK → pedidos, NN | |
| producto_id | INT UNSIGNED | FK → productos, NN | |
| nombre_producto | VARCHAR(100) | NN | Copia del nombre |
| precio_unitario | DECIMAL(10,2) | NN | Copia del precio |
| cantidad | SMALLINT UNSIGNED | NN, CHECK > 0 | |
| subtotal | DECIMAL(10,2) | NN | precio_unitario × cantidad |
| nota | VARCHAR(150) | | Ej. "sin ají" |

#### `pedido_historial_estados`
| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT UNSIGNED | PK | |
| pedido_id | INT UNSIGNED | FK → pedidos, NN | |
| estado_anterior | ENUM(… mismos de pedidos …) | nulo | `NULL` en la creación |
| estado_nuevo | ENUM(… mismos de pedidos …) | NN | |
| usuario_id | INT UNSIGNED | FK → usuarios, nulo | `NULL` = cambio automático del sistema |
| created_at | DATETIME | NN | |

Permite medir tiempos de preparación reales y alimentar reportes.

### 3.5 Pagos

#### `pagos`
Un pedido puede tener varios intentos; solo uno puede quedar `CONFIRMADO`.

| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT UNSIGNED | PK | |
| pedido_id | INT UNSIGNED | FK → pedidos, NN | |
| metodo | ENUM('TARJETA','YAPE','PAGOEFECTIVO','EFECTIVO') | NN | RF-PAG-01. `EFECTIVO` *(Atención en mesa)*: solo canal `PRESENCIAL` |
| canal | ENUM('ONLINE','PRESENCIAL') | NN, default 'ONLINE' | *(Atención en mesa)* `ONLINE` = Mercado Pago (con webhook); `PRESENCIAL` = cobro manual en mesa, sin webhook |
| cuenta_id | INT UNSIGNED | FK → cuentas, nulo | *(Atención en mesa)* Cuenta cobrada (solo `PRESENCIAL`) |
| monto | DECIMAL(10,2) | NN | Debe igualar `pedidos.total` |
| estado | ENUM('PENDIENTE','CONFIRMADO','FALLIDO','REEMBOLSADO') | NN, default 'PENDIENTE' | |
| mp_payment_id | VARCHAR(60) | UQ, nulo | ID de pago de Mercado Pago (`data.id` de la notificación) — único para tarjeta, Yape y PagoEfectivo |
| mp_refund_id | VARCHAR(60) | UQ, nulo | RF-PAG-06 |
| codigo_error | VARCHAR(60) | | Motivo de fallo |
| intentos_conciliacion | TINYINT UNSIGNED | NN, default 0 | RF-PAG-04 |
| comprobante_numero | VARCHAR(20) | UQ, nulo | Comprobante digital (RF-PAG-05). Formato `RA-AAAA-NNNNNNNN` (16 caracteres): año de `confirmado_at` en hora de Lima e id del pago con ceros a 8 dígitos; determinista. Se asigna al confirmar el pago; los confirmados antes del Paso 19 lo reciben al pedir el comprobante (sin relleno masivo) |
| comprobante_enviado_at | DATETIME | nulo | Paso 19: instante del envío del comprobante por correo (NULL = no enviado). La tarea de envío bloquea la fila (`FOR UPDATE`) y no reenvía si ya está marcada. Migración `b8e2f4a6c013` |
| reembolso_intentos | SMALLINT | NN, default 0 | V18: intentos del job de reintento de reembolso de un pago tardío; se detiene en `REEMBOLSO_REINTENTOS_MAX`. Migración `c9d4a6e1f258` |
| por_devolver_alertado_at | DATETIME | nulo | V18: instante de la ÚNICA alerta «pago por devolver» al administrador (UPDATE condicional); también saca al pago del job. Migración `c9d4a6e1f258` |
| confirmado_at | DATETIME | | |
| reembolsado_at | DATETIME | | |
| reembolsado_por | INT UNSIGNED | FK → usuarios, nulo | |
| created_at / updated_at | DATETIME | NN | |

> **Cambio de diseño (no es solo un renombre):** Culqi separaba `culqi_charge_id` (tarjeta/Yape) de `culqi_order_id` (PagoEfectivo/billeteras) porque usaba dos recursos de API distintos. Mercado Pago no tiene esa distinción: tarjeta, Yape y PagoEfectivo pasan todos por el mismo recurso `/v1/payments` y devuelven un único `id`. Por eso ambas columnas se consolidan en una sola, `mp_payment_id`. `culqi_refund_id` sí es un renombre directo a `mp_refund_id`.

> **Real (modelo `Pago`, migración `b5e8d2a7c4f1`):** `canal`, `cuenta_id`, `metodo` con `EFECTIVO`, CHECK `ck_pago_presencial_con_cuenta`, índices `ix_pagos_cuenta` e `ix_pagos_estado_created_at`; `intentos_conciliacion` es `SMALLINT`. Los pagos presenciales se guardan con `metodo` `EFECTIVO` o `TARJETA`. **Implementado en el Paso 19:** `comprobante_numero` (RF-PAG-05) y `comprobante_enviado_at`. **Implementado en el Paso 21 (sin migración):** `mp_refund_id` (id del reembolso de Mercado Pago, o `dev-refund-<hex>` en el adaptador simulado), `reembolsado_at` (reloj único de Lima) y `reembolsado_por` (usuario administrador; nulo en la cancelación del cliente) se llenan al reembolsar (RF-PAG-06); además `pedidos.estado_pago` pasa a `REEMBOLSADO` en la misma transacción. El motivo del reembolso no tiene columna: va solo al detalle de la auditoría (entidad `pagos`, acción `REEMBOLSAR`; campos permitidos `id`, `estado`, `monto`, `pedido_id`, `motivo`, `estado_pedido_previo`, `reembolso_id`). **Evento `pago_reembolsado`** (publicado una sola vez tras el commit): `{pago_id, pedido_id, codigo, sede_id, monto, origen}` con `origen` = `admin` o `cancelacion_cliente`; lo consume Fidelización (`pedido_id`). **V18:** un pago con `estado = REEMBOLSADO` y `mp_refund_id` NULO es una **devolución manual** (con `reembolsado_por` y la auditoría `REEMBOLSAR` con `manual: true`); la UQ de `mp_refund_id` admite varios NULL y no hay CHECK que lo impida. «Por devolver» no tiene columna de estado: es la condición derivada pago `CONFIRMADO` ONLINE sobre un pedido `CANCELADO`. Eventos nuevos (tras el commit): `pago_tardio_detectado` `{pago_id, pedido_id, codigo, sede_id, monto, metodo}` y `pago_por_devolver` `{pago_id, pedido_id, codigo, sede_id, monto, metodo, motivo}` (sala del administrador de la sede).
>
> **V18c (sin migración):** una devolución manual se distingue de un reembolso real por `mp_refund_id` NULO junto con `reembolsado_por` informado. Sobre un pedido activo cancela el pedido (historial con el usuario, `cancelado_motivo` = «Devolución manual: …»); sobre un ENTREGADO no cambia el pedido. `pago_reembolsado` se publica solo cuando el pedido está ENTREGADO, con `origen = "devolucion_manual"`. La auditoría (`REEMBOLSAR`, entidad `pagos`) guarda además `estado_pedido_previo` y `pedido_cancelado`.

La UQ sobre `mp_payment_id` es la base de la **idempotencia** (RNF-10).

> **Cobro presencial *(Atención en mesa)*.** Al cerrar una cuenta se inserta **un pago por cada pedido de la cuenta** (`monto = pedidos.total`, `canal = 'PRESENCIAL'`, `metodo` = `EFECTIVO` o `TARJETA`, `estado = 'CONFIRMADO'`, `cuenta_id` = la cuenta; `mp_payment_id`, `mp_refund_id` y `codigo_error` quedan `NULL`). Así se conserva la regla "un pago por pedido" y los reportes por método de pago (RF-ADM-02) siguen funcionando. Un mismo cierre usa un solo método para toda la cuenta. Los reembolsos vía Mercado Pago (RF-PAG-06) aplican solo a `canal = 'ONLINE'`.

#### `webhook_eventos`
Registro de cada notificación recibida de Mercado Pago.

| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT UNSIGNED | PK | |
| evento_id | VARCHAR(80) | NN, UQ | Clave de idempotencia — ver nota abajo |
| tipo | VARCHAR(60) | NN | Valor de `type`/`topic`, ej. `payment` |
| payload | JSON | NN | Cuerpo recibido |
| procesado | BOOLEAN | NN, default 0 | |
| error | VARCHAR(300) | | |
| created_at | DATETIME | NN | |

> **Clave de idempotencia (`evento_id`):** el body de la notificación de Mercado Pago trae un campo `id` a nivel raíz (numérico, distinto de `data.id`, que es el ID del pago) que la documentación oficial describe como *"Identificador único de la notificación. Utilízalo para el control de idempotencia."* `webhook_eventos.evento_id` guarda ese `id` de notificación — no el `data.id` (que ya vive en `pagos.mp_payment_id`). Esta es la clave que Mercado Pago indica usar para este fin.

### 3.6 Reservas de Mesas

#### `mesas`
| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT UNSIGNED | PK | |
| sede_id | INT UNSIGNED | FK → sedes, NN | |
| numero | SMALLINT UNSIGNED | NN | |
| capacidad | TINYINT UNSIGNED | NN, CHECK > 0 | |
| activa | BOOLEAN | NN, default 1 | RF-RES-08 |
| estado | ENUM('LIBRE','RESERVADA','OCUPADA') | NN, default 'LIBRE' | *(Atención en mesa)* Estado que ve el Mozo (RN-20) |

UQ(`sede_id`, `numero`).

> **Real (tabla `mesa`, migraciones `c9d4e1f7a6b2` y `b5e8d2a7c4f1`):** columnas `id`, `sede_id` NN, `numero` (INT), `capacidad` (SMALLINT), `tipo_ocasion` (ENUM `familiar`/`romantica`/`reunion`), `activo` (no `activa`) y `estado`. `UQ(sede_id, numero)` = `uq_mesa_sede_numero`; índice `ix_mesa_sede_activo_tipo_capacidad` sobre (`sede_id`, `activo`, `tipo_ocasion`, `capacidad`). No hay `CHECK capacidad > 0` en la base.

**Transiciones de `estado` (RN-20, RN-21):**

| De → A | Disparador |
|--------|------------|
| LIBRE → RESERVADA | Hay una reserva `CONFIRMADA` que empieza dentro de los próximos `reserva_duracion_min` (90 min) |
| RESERVADA → LIBRE | La reserva se cancela o pasa a `NO_SHOW` |
| LIBRE / RESERVADA → OCUPADA | El Mozo abre una cuenta, o se marca la reserva como `ASISTIO` (HU-39) |
| OCUPADA → LIBRE | Se **cierra la cuenta** |
| OCUPADA → LIBRE *(reserva `ASISTIO` sin cuenta)* | Pasó la `hora_fin` de la reserva `ASISTIO` y **no hay cuenta `ABIERTA`** en la mesa: la libera la tarea programada o, antes, el Mozo o el Administrador de Sede manualmente (solo si no hay cuenta abierta). Al liberarse, la mesa pasa a `RESERVADA` en vez de `LIBRE` si ya tiene otra reserva `CONFIRMADA` dentro de la ventana de 90 min |

> `mesas.estado` es el estado *mostrado*. La verdad para decidir conflictos sigue en `reservas` (cruce de horarios, RN-11) y en `cuentas` (una cuenta `ABIERTA` por mesa), consultadas con bloqueo de fila; así un estado desfasado nunca permite asignar una mesa en conflicto.

#### `reservas`
La reserva puede hacerla un **cliente registrado** o un **invitado** (decisión de producto de la Fase 01). El registrado es el dueño (`usuario_id`), se le avisa por `usuario_{id}` y la ve en "Mis reservas". El invitado queda con `usuario_id` nulo y accede con un **token de seguimiento** que se le entrega una sola vez (solo se guarda su hash SHA-256).

| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT UNSIGNED | PK | |
| codigo | CHAR(10) | NN, UQ | |
| sede_id | INT UNSIGNED | FK → sedes, NN | |
| usuario_id | INT UNSIGNED | FK → usuarios, nulo | Dueño registrado; `NULL` = invitado o reserva anterior a Clean 6.73 |
| seguimiento_token_hash | VARCHAR(64) | nulo | SHA-256 del token del invitado (no se expone) |
| mesa_id | INT UNSIGNED | FK → mesas, NN | Asignación automática (RF-RES-02) |
| fecha | DATE | NN | |
| hora_inicio | TIME | NN | |
| hora_fin | TIME | NN | hora_inicio + `reserva_duracion_min` |
| personas | TINYINT UNSIGNED | NN, CHECK > 0 | ≤ capacidad de la mesa |
| estado | ENUM('CONFIRMADA','ASISTIO','NO_SHOW','CANCELADA') | NN, default 'CONFIRMADA' | Confirmación automática (RF-RES-03) |
| notas | VARCHAR(200) | | |
| cancelada_at | DATETIME | | |
| created_at / updated_at | DATETIME | NN | |

> **Real (tabla `reserva`):** `id`, `cliente_nombre`, `cliente_contacto`, `fecha`, `hora`, `num_personas`, `tipo_ocasion`, `estado`, `codigo_confirmacion` (UQ; no `codigo CHAR(10)`), `mesa_id` NN, `sede_id` NN, **`usuario_id` (nulo, FK `fk_reserva_usuario`, RESTRICT)**, **`seguimiento_token_hash` (nulo)**, `created_at`. Estados: `pendiente`, `confirmada`, `asistio`, `completada`, `cancelada`; **no existe el estado `no_show`** (un No-show pasa a `cancelada`, manual con `POST /api/reservas/{id}/asistio|no-show` o automático cada 60 s). No hay columnas `hora_fin` (se calcula como `hora + reserva_duracion_min`), `notas`, `cancelada_at` ni `updated_at`. Índices `ix_reserva_usuario_fecha` (`usuario_id`, `fecha`; migración `f2a8d6c4b917`), `ix_reserva_sede_fecha_estado` e `ix_reserva_mesa_fecha_estado_hora`.
>
> **Acceso (Clean 6.73 a 6.75).** Registrado: dueño por `usuario_id` (se toma siempre del JWT, nunca del cuerpo); nombre y contacto opcionales (se toman de su perfil). Invitado: nombre y contacto obligatorios, token de 32 bytes con comparación en tiempo constante. Las reservas **anteriores** a la migración quedan con ambas columnas nulas y se siguen cancelando solo con su código; las nuevas exigen el token (cabecera `X-Reserva-Token`) o el JWT del dueño, y todo rechazo es un 404 idéntico. **Límite conocido:** el token solo se muestra al crear la reserva y el navegador lo guarda localmente; si el invitado borra los datos del navegador o cambia de dispositivo **pierde el acceso a esa reserva** aunque conserve el código (no hay recuperación: la base solo tiene el hash). Evidencia: `reservas/domain/acceso.py`, `tests/integration/test_reservas_invitado_registrado.py`.

**Cruce de horarios (RN-11):** MySQL no tiene restricciones de exclusión por rango, así que el servicio, dentro de una transacción, bloquea las reservas de la mesa (`SELECT … FOR UPDATE` por `mesa_id` y `fecha`) y verifica que no exista otra `CONFIRMADA` con `hora_inicio < nueva_fin AND hora_fin > nueva_inicio` antes de insertar.

#### `lista_espera`
> **Implementada (Fase 3, migración `a7d3e9b1c846`).** Una fila por persona que espera una mesa. Registrado o invitado, como en `reserva`.

| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT | PK | |
| sede_id | INT | FK → sedes (RESTRICT), NN | |
| usuario_id | INT | FK → usuarios (RESTRICT), **nulo** | Dueño registrado; NULL = invitado |
| cliente_nombre | VARCHAR(100) | nulo | Invitado (obligatorio); el registrado lo toma de su perfil |
| cliente_contacto | VARCHAR(20) | nulo | Invitado: teléfono normalizado (sin espacios, guiones ni paréntesis); identidad para duplicado y límite |
| token_hash | VARCHAR(64) | nulo | SHA-256 del token del invitado (se entrega una sola vez) |
| fecha | DATE | NN | |
| hora | TIME | NN | |
| num_personas | SMALLINT | NN, CHECK > 0 | |
| tipo_ocasion | ENUM('familiar','romantica','reunion') | NN | Igual que `reserva` y `mesa` |
| estado | ENUM('ESPERANDO','NOTIFICADO','CONVERTIDA','EXPIRADA','CANCELADA') | NN, default 'ESPERANDO' | **`CANCELADA` se agregó** (salir de la lista) |
| notificado_at | DATETIME | nulo | Inicio de la ventana de aviso |
| created_at | DATETIME | NN | Orden FIFO; desempata el `id` |

> `CHECK ck_lista_espera_identidad`: `usuario_id` presente, o nombre, contacto y `token_hash` presentes. Índice `ix_lista_espera_sede_fecha_estado` (`sede_id`, `fecha`, `estado`). Sin eliminación lógica. **Parámetros nuevos** (globales, editables por SUPER_ADMIN, leídos de la base en cada uso y sembrados por `seed.py`): `lista_espera_ventana_min` (15) y `lista_espera_max_activas` (3). **Franja:** una entrada ocupa `[hora, hora + bloqueo_reserva_horas)`, el mismo intervalo que una reserva bloquea en su mesa.

### 3.7 Fidelización

#### `cuentas_fidelizacion`
Una por cliente registrado (RN-13: el invitado no tiene).

| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| usuario_id | INT UNSIGNED | PK, FK → usuarios | |
| saldo_puntos | INT UNSIGNED | NN, default 0 | Puntos disponibles para canje |
| puntos_12_meses | INT UNSIGNED | NN, default 0 | Base para el nivel (RN-09) |
| nivel | ENUM('BRONCE','PLATA','ORO') | NN, default 'BRONCE' | |
| nivel_actualizado_at | DATETIME | | |
| updated_at | DATETIME | NN | |

> **Real (migración `d8c3f5a1b7e9`):** los enteros son `INT` con signo, con CHECK `ck_fid_saldo_no_negativo` y `ck_fid_puntos_12m_no_negativo`. La fila se crea al **primer movimiento** del cliente (`INSERT … ON DUPLICATE KEY`), no al registrarse; `puntos_12_meses` se deriva del libro de movimientos (suma de `GANADO` y `REVERTIDO` de los últimos 365 días).

#### `movimientos_puntos`
| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT UNSIGNED | PK | |
| usuario_id | INT UNSIGNED | FK → usuarios, NN | |
| tipo | ENUM('GANADO','CANJEADO','REVERTIDO','AJUSTE') | NN | |
| puntos | INT | NN | Positivo o negativo |
| pedido_id | INT UNSIGNED | FK → pedidos, nulo | Origen (GANADO / REVERTIDO) |
| cupon_id | INT UNSIGNED | FK → cupones, nulo | Origen (CANJEADO) |
| descripcion | VARCHAR(150) | | |
| created_at | DATETIME | NN | |

UQ(`pedido_id`, `tipo`) — un pedido no genera ni revierte puntos dos veces (RN-08, RNF-10).

> **Real:** `UQ(pedido_id, tipo)` = `uq_movimiento_puntos_pedido_tipo`; índice `ix_movimientos_puntos_usuario_creado` sobre (`usuario_id`, `created_at`). El saldo no baja de 0: un `REVERTIDO` con saldo insuficiente registra el monto completo.

#### `catalogo_cupones`
Configurado por el Súper Administrador (RF-FID-05).

| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT UNSIGNED | PK | |
| nombre | VARCHAR(80) | NN | Ej. "S/ 10 de descuento" |
| puntos_requeridos | INT UNSIGNED | NN | |
| tipo_descuento | ENUM('MONTO','PORCENTAJE') | NN | |
| valor | DECIMAL(10,2) | NN | |
| monto_minimo_pedido | DECIMAL(10,2) | NN, default 0 | |
| vigencia_dias | SMALLINT UNSIGNED | NN | Días desde el canje |
| nivel_minimo | ENUM('BRONCE','PLATA','ORO') | NN, default 'BRONCE' | Beneficio por nivel (RF-FID-04) |
| activo | BOOLEAN | NN, default 1 | |

> **Real:** CHECK `ck_catalogo_puntos_positivos`, `ck_catalogo_valor_positivo`, `ck_catalogo_porcentaje_maximo` (≤ 100) y `ck_catalogo_vigencia_positiva`.

#### `cupones`
> **Real:** la tabla **no tiene `usado_at`**; índice `ix_cupones_usuario_estado`.

| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT UNSIGNED | PK | |
| codigo | CHAR(10) | NN, UQ | |
| catalogo_id | INT UNSIGNED | FK → catalogo_cupones, NN | |
| usuario_id | INT UNSIGNED | FK → usuarios, NN | Dueño (RN-10) |
| estado | ENUM('DISPONIBLE','USADO','VENCIDO') | NN, default 'DISPONIBLE' | |
| vence_at | DATETIME | NN | |
| usado_at | DATETIME | | |
| created_at | DATETIME | NN | |

### 3.8 Inventario

#### `insumos`
| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT UNSIGNED | PK | |
| sede_id | INT UNSIGNED | FK → sedes, NN | |
| nombre | VARCHAR(80) | NN | |
| unidad | ENUM('KG','G','L','ML','UNIDAD') | NN | |
| stock_actual | DECIMAL(10,3) | NN, default 0 | |
| stock_minimo | DECIMAL(10,3) | NN, default 0 | RF-INV-04 |
| activo | BOOLEAN | NN, default 1 | |
| created_at / updated_at | DATETIME | NN | |

UQ(`sede_id`, `nombre`).

#### `recetas`
| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| producto_id | INT UNSIGNED | PK, FK → productos | |
| insumo_id | INT UNSIGNED | PK, FK → insumos | Debe ser de la misma sede que el producto |
| cantidad | DECIMAL(10,3) | NN, CHECK > 0 | Por unidad de producto (RF-INV-02) |

#### `movimientos_inventario`
| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT UNSIGNED | PK | |
| insumo_id | INT UNSIGNED | FK → insumos, NN | |
| tipo | ENUM('ENTRADA','SALIDA_VENTA','AJUSTE','REVERSION') | NN | RF-INV-07 |
| cantidad | DECIMAL(10,3) | NN | Positiva o negativa |
| stock_resultante | DECIMAL(10,3) | NN | |
| pedido_id | INT UNSIGNED | FK → pedidos, nulo | Para SALIDA_VENTA / REVERSION |
| usuario_id | INT UNSIGNED | FK → usuarios, nulo | `NULL` = automático |
| motivo | VARCHAR(200) | | |
| created_at | DATETIME | NN | |

UQ(`insumo_id`, `pedido_id`, `tipo`) — un pedido descuenta cada insumo una sola vez (RNF-10). El descuento se hace con `UPDATE insumos SET stock_actual = stock_actual - ? WHERE id = ?` dentro de la misma transacción, para evitar carreras entre pedidos simultáneos.

> **Real (migración `f6c8d2e4a901`):** índice `ix_insumos_sede_activo` y `uq_insumo_sede_nombre`; `UQ` de `movimientos_inventario` = `uq_movimiento_inventario_pedido`; índice `ix_movimiento_inventario_insumo_created`. **Tabla adicional no prevista:** `incidentes_inventario` (`sede_id`, `pedido_id`, `pago_id` con `UQ uq_incidente_inventario_pago`, `estado` `PENDIENTE`/`RESUELTO`, `motivo`, `detalles` JSON, `resuelto_at`, `resuelto_por`; índice `ix_incidente_inventario_sede_estado`), que registra una incidencia de stock asociada a un pago (`inventario_incidente_stock`).

### 3.9 Auditoría (Administración Multisede)

#### `auditoria`
| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | BIGINT UNSIGNED | PK | Tabla de alto volumen |
| usuario_id | INT UNSIGNED | FK → usuarios, NN | Quién |
| sede_id | INT UNSIGNED | FK → sedes, nulo | Dónde |
| accion | ENUM('CREAR','EDITAR','ELIMINAR','REEMBOLSAR','CAMBIAR_ESTADO','LOGIN','EXPORTAR') | NN | Qué |
| entidad | VARCHAR(50) | NN | Ej. `productos` |
| entidad_id | INT UNSIGNED | | |
| datos_antes | JSON | | |
| datos_despues | JSON | | |
| ip | VARCHAR(45) | | |
| created_at | DATETIME | NN | Cuándo |

Solo inserción; nunca se edita ni borra (RN-16, RF-ADM-05).

> **Real:** `id BIGINT`; `usuario_id` NN. El ENUM de `accion` incluye `EXPORTAR` desde la migración `a6d9e4b7c215` (Paso 27), para auditar exportaciones de `reportes`; la entidad es `VARCHAR(50)`. Sus únicos datos permitidos son sede, rango, formato y modo, sin cifras ni filas de ventas. El downgrade elimina esas auditorías antes de volver al ENUM previo. Entidades auditadas: `usuarios`, `productos`, `categorias`, `sedes`, `parametros`, `pedidos`, `pagos`, `insumos`, `recetas`, `cuentas`, `mesa`, `catalogo_cupones`, `fidelizacion_niveles`, `reportes` (`core/domain/auditoria.py`). Solo MOZO, ADMIN_SEDE y SUPER_ADMIN pueden figurar como autores.

### 3.10 Atención en Mesa *(nuevo)*

#### `cuentas`
Una cuenta agrupa los pedidos de una mesa mientras dura la atención (RN-17).

| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT UNSIGNED | PK | |
| sede_id | INT UNSIGNED | FK → sedes, NN | **Debe coincidir con la sede de la mesa** (RN-01). Se valida en el servicio, igual que las demás reglas de misma sede: la mesa, el Mozo y la reserva (si hay) deben ser de esa sede |
| mesa_id | INT UNSIGNED | FK → mesas, NN | |
| mozo_id | INT UNSIGNED | FK → usuarios, NN | Mozo que abrió la cuenta; debe ser de la misma sede |
| reserva_id | INT UNSIGNED | FK → reservas, nulo | Reserva `ASISTIO` desde la que se abrió la cuenta; `NULL` si es un cliente sin reserva |
| estado | ENUM('ABIERTA','CERRADA') | NN, default 'ABIERTA' | |
| total | DECIMAL(10,2) | NN, default 0 | Suma de los `total` de sus pedidos no cancelados; se recalcula en la misma transacción que cada cambio de pedidos |
| abierta_at | DATETIME | NN | |
| cerrada_at | DATETIME | | Se fija al cerrar |
| created_at / updated_at | DATETIME | NN | |

> **Una sola cuenta abierta por mesa.** Se garantiza con un índice único funcional (mismo patrón que `uq_cocina_activa_por_sede`):
>
> ```sql
> CREATE UNIQUE INDEX uq_cuenta_abierta_por_mesa ON cuentas (
>   (CASE WHEN estado = 'ABIERTA' THEN mesa_id END)
> );
> ```
>
> Además, al abrir una cuenta el servicio bloquea la fila de la mesa (`SELECT … FOR UPDATE` sobre `mesas`), de modo que dos mozos que abren la misma mesa a la vez no pueden duplicarla: el segundo recibe un conflicto (409). Ver el escenario de calidad correspondiente en `quality-scenarios.md`.

> **Real (migración `b5e8d2a7c4f1`):** el bloqueo `SELECT … FOR UPDATE` recae sobre la fila de la tabla `mesa`; CHECK `ck_cuenta_cerrada_con_fecha`; índices `ix_cuentas_sede_estado`, `ix_cuentas_mozo_estado` y el funcional `uq_cuenta_abierta_por_mesa` (también se crea en SQLite en las pruebas, pero SQLite ignora `FOR UPDATE`).

Reglas: `estado = 'CERRADA' ⇒ cerrada_at IS NOT NULL`; no se cierra una cuenta con pedidos que no estén `ENTREGADO` o `CANCELADO`; una cuenta cerrada no admite pedidos nuevos.

### 3.11 Tablas no previstas en la spec original

#### `pedido_alertas_demora`
Hace idempotente la alerta de pedido demorado (HU-25 CA2). Migración `a3f7c1d9e582`.

| Campo | Tipo | Restricciones | Descripción |
|-------|------|---------------|-------------|
| id | INT | PK | |
| pedido_id | INT | FK → pedidos, NN | |
| sede_id | INT | FK → sedes, NN | |
| estado | VARCHAR(20) | NN | Estado en el que se detectó la demora |
| umbral_min | SMALLINT | NN | Umbral vigente (`pedido_alerta_min`) |
| alertado_at | DATETIME | NN | |

`UQ(pedido_id, estado)` = `uq_alerta_demora_pedido_estado`; índice `ix_alerta_demora_sede_alertado` (`sede_id`, `alertado_at`).

#### `incidentes_inventario`
Descrita en §3.8.

### 3.12 Cadena de migraciones (Real)

Correccion de la cadena resumida: entre f2a8d6c4b917 y e1a7c4d9b362 tambien estan a7d3e9b1c846 (lista de espera), b8e2f4a6c013 (comprobante) y c9d4a6e1f258 (pago tardio). La cadena vigente completa es: bf0eeeb1fed1 -> 22875ac4ae73 -> c4a91d2e7b10 -> d7e2b5a1c903 -> e19a4f7c2d08 -> a42e9c7d1f35 -> b3c8a0f9d642 -> f6c8d2e4a901 -> c9d4e1f7a6b2 -> a3f7c1d9e582 -> b5e8d2a7c4f1 -> d8c3f5a1b7e9 -> e4b7c1a9d305 -> f2a8d6c4b917 -> a7d3e9b1c846 -> b8e2f4a6c013 -> c9d4a6e1f258 -> e1a7c4d9b362 -> f3b8d1e5a470 -> a6d9e4b7c215 (head).

`bf0eeeb1fed1` (MVP) → `22875ac4ae73` (Culqi → Mercado Pago) → `c4a91d2e7b10` (tokens de recuperación) → `d7e2b5a1c903` (auditoría) → `e19a4f7c2d08` (hash del token de seguimiento) → `a42e9c7d1f35` (índice de reservas) → `b3c8a0f9d642` (índice de pagos) → `f6c8d2e4a901` (inventario) → `c9d4e1f7a6b2` (mesas y reservas por sede) → `a3f7c1d9e582` (alertas de demora) → `b5e8d2a7c4f1` (atención en mesa) → `d8c3f5a1b7e9` (fidelización) → `e4b7c1a9d305` (índices de rendimiento) → `f2a8d6c4b917` (reservas para invitado y registrado) → `e1a7c4d9b362` / `f3b8d1e5a470` (Paso 26) → `a6d9e4b7c215` (auditoría de exportaciones, **head**).

---

## 4. Índices

> **Real:** en los modelos y las migraciones están declarados estos índices explícitos: `ix_pedidos_sede_modalidad_enviado`, `ix_pedidos_cuenta`, `ix_pedidos_sede_created`, `ix_pedidos_usuario_created`, `ix_pedidos_estado_pago_created`, `ix_productos_sede_activo_cat` (los cuatro últimos, de la migración `e4b7c1a9d305`, respaldados por `EXPLAIN` sobre 60.000 pedidos y 10.000 productos sintéticos), `ix_pagos_cuenta`, `ix_pagos_estado_created_at`, `ix_reserva_sede_fecha_estado`, `ix_reserva_mesa_fecha_estado_hora`, `ix_reserva_usuario_fecha`, `ix_mesa_sede_activo_tipo_capacidad`, `ix_cuentas_sede_estado`, `ix_cuentas_mozo_estado`, `ix_movimiento_inventario_insumo_created`, `ix_insumos_sede_activo`, `ix_incidente_inventario_sede_estado`, `ix_auditoria_sede_created`, `ix_cupones_usuario_estado`, `ix_movimientos_puntos_usuario_creado` e `ix_alerta_demora_sede_alertado`.
>
> **Sin índice a propósito:** `pedidos(sede_id, estado, pagado_at)` para el KDS. La consulta ordena por `COALESCE(pagado_at, enviado_cocina_at)`, una expresión que ese índice no puede usar: con `FORCE INDEX` el plan sigue haciendo `filesort` y estima 12.000 filas. Se revisará con datos reales en la prueba de carga de la Fase 4. `lista_espera` sigue sin existir.

Además de las PK, FK y UQ ya indicadas:

| Tabla | Índice | Uso |
|-------|--------|-----|
| productos | (`sede_id`, `activo`, `categoria_id`) | Cargar la carta de una sede (RF-MEN-01) |
| pedidos | (`sede_id`, `estado`, `pagado_at`) | Cola del KDS y panel del admin |
| pedidos | (`sede_id`, `created_at`) | Reportes por fecha |
| pedidos | (`usuario_id`, `created_at`) | Historial del cliente |
| pedidos | (`estado_pago`, `created_at`) | Tarea de expiración de pedidos sin pagar (filtra `modalidad <> 'EN_MESA'`) |
| pedidos | (`sede_id`, `modalidad`, `enviado_cocina_at`) | Cola del KDS para pedidos en mesa |
| pedidos | (`cuenta_id`) | Pedidos de una cuenta |
| pagos | `ix_pagos_estado_created_at` sobre (`estado`, `created_at`) | Conciliación con Mercado Pago (solo `canal = 'ONLINE'`). Migración `b3c8a0f9d642`. |
| pagos | (`cuenta_id`) | Pagos de una cuenta cerrada |
| reservas | `ix_reserva_mesa_fecha_estado_hora` sobre (`mesa_id`, `fecha`, `estado`, `hora`) | Verificar cruces de horario y bloquear la disponibilidad. Migración `a42e9c7d1f35`. |
| reservas | (`sede_id`, `fecha`, `estado`) | Reservas del día (RF-RES-07) |
| cuentas | (`sede_id`, `estado`) | Cuentas abiertas de la sede (panel del Mozo) |
| cuentas | (`mozo_id`, `estado`) | Cuentas abiertas de un Mozo |
| lista_espera | (`sede_id`, `fecha`, `estado`) | Aviso al liberarse mesa |
| movimientos_inventario | (`insumo_id`, `created_at`) | Historial de movimientos |
| auditoria | (`sede_id`, `created_at`) | Consulta de auditoría |
| cupones | (`usuario_id`, `estado`) | Cupones disponibles del cliente |

> **Migraciones de endurecimiento:** `e19a4f7c2d08` agrega `pedidos.seguimiento_token_hash VARCHAR(64) NULL`; `a42e9c7d1f35` crea el índice `ix_reserva_mesa_fecha_estado_hora`; y `b3c8a0f9d642` crea el índice `ix_pagos_estado_created_at`.

---

## 5. Datos en Redis (no relacionales)

Redis **no** es fuente de verdad: todo lo que contiene se puede reconstruir desde MySQL o expira solo.

| Clave | Tipo | Contenido | TTL |
|-------|------|-----------|-----|
| `carta:sede:{id}` | String (JSON) | Carta completa de la sede. **Real:** la clave es `carta:publica:sede:{id}` (más `carta:publica:sedes`, `carta:cache:aciertos` y `carta:cache:fallos`) | 5 min, invalidada al editar |
| `cola:sede:{id}` | Sorted Set | **Pendiente (no implementada):** el KDS lee MySQL ordenando por `COALESCE(pagado_at, enviado_cocina_at)` | — (se reconstruye) |
| `jwt:revocado:{jti}` | String | Token revocado al cerrar sesión | Vida restante del token |
| `limite:*` | String | Contadores de Flask-Limiter (prefijo `limite`; respaldo en memoria si Redis cae) | Según ventana |
| `rq:*` | varios | Colas y tareas de RQ | Gestionado por RQ |
| canal Socket.IO | Pub/Sub | Mensajes entre réplicas | — |

---

## 6. Transacciones críticas

| Operación | Qué ocurre en una sola transacción |
|-----------|-----------------------------------|
| Crear pedido | Insertar `pedidos` + `pedido_detalles` (precios congelados) + `pedido_historial_estados`; marcar cupón como USADO si aplica |
| Confirmar pago | `pagos.estado = CONFIRMADO` + `pedidos.estado_pago` + `pedidos.pagado_at`. Luego (después del commit) evento `pago.confirmado` |
| Descontar inventario | `UPDATE insumos` + `movimientos_inventario` por cada insumo de la receta; si alguno no alcanza para otra unidad, `productos.agotado_auto = 1`. **Disparador:** al confirmarse el pago (delivery/recojo) o, en `EN_MESA`, al enviar el pedido a cocina (RN-19) |
| Cambiar estado de pedido | `pedidos.estado` + `estado_cambiado_at` + `pedido_historial_estados` |
| Crear reserva | Bloqueo de reservas de la mesa + verificación de cruce + insertar |
| Canjear cupón | Restar `saldo_puntos` + insertar `movimientos_puntos` + insertar `cupones` |
| Reembolso | `pagos.estado = REEMBOLSADO` + `pedidos` + reversión de puntos + auditoría |
| Abrir cuenta *(mesa)* | Bloqueo de la fila de la mesa (`FOR UPDATE`) + **bloquear (409)** solo si ya hay una cuenta `ABIERTA` o una reserva `ASISTIO` de la mesa vigente (`hora_fin` no pasada) que aún no tiene cuenta, salvo que la cuenta se abra **desde esa reserva** (`reserva_id`). Si hay una reserva `CONFIRMADA` dentro de los próximos 90 min, **no bloquea: avisa** al Mozo con la hora de la reserva y exige que confirme que el cliente terminará a tiempo (`confirmar_aviso_reserva = true`; la confirmación se registra en la auditoría). Luego: insertar `cuentas` + `mesas.estado = OCUPADA` (RN-21) |
| Tomar pedido en mesa | Insertar `pedidos` (`EN_MESA`, `mesa_id`, `mozo_id`, `cuenta_id`) + `pedido_detalles` (precios congelados) + `pedido_historial_estados` + actualizar `cuentas.total` |
| Cancelar pedido en mesa | Verificar `estado = RECIBIDO` + `pedidos.estado = CANCELADO` + historial. Si `enviado_cocina_at` no es nulo: `movimientos_inventario` tipo `REVERSION` por cada insumo y retiro del KDS. Recalcular `cuentas.total`. No hay reembolso (aún no se había cobrado) |
| Enviar a cocina *(mesa)* | `pedidos.enviado_cocina_at` + descuento de inventario + `movimientos_inventario`. Después del commit: evento al KDS. Si se cancela el pedido estando en `RECIBIDO`, el stock se revierte (`REVERSION`) |
| Cerrar cuenta | Bloqueo de la cuenta + verificar pedidos `ENTREGADO`/`CANCELADO` + insertar un `pagos` presencial por pedido + `pedidos.estado_pago = CONFIRMADO` + `cuentas.estado = CERRADA`, `total`, `cerrada_at` + `mesas.estado = LIBRE` |

> **Real:** las tablas se llaman `mesa` y `reserva`, los eventos tienen nombres en snake_case (`pago_confirmado`, `pedido_enviado_cocina`, …) y los estados de reserva son `asistio`/`confirmada`. La fila **Reembolso** es **Pendiente** (RF-PAG-06 sin implementar). Evidencia: `docs/notas-divergencias-specs.md` §6 y §7.

### Tareas programadas afectadas por la modalidad `EN_MESA`

Los pedidos en mesa no se pagan al inicio, por lo que tres tareas existentes deben **excluirlos o ajustarlos**:

| Tarea | Ajuste | Test requerido |
|-------|--------|----------------|
| Expiración de pedidos sin pago a los 30 min (RN-03) | Filtrar `modalidad <> 'EN_MESA'`. Sin esto, la tarea cancelaría las cuentas abiertas mientras los comensales aún comen | Un pedido `EN_MESA` con 30 min o más sin pago **no** se cancela; uno de delivery/recojo en las mismas condiciones **sí** |
| Conciliación con Mercado Pago (RF-PAG-04) | Considerar solo pagos con `canal = 'ONLINE'`; los presenciales no tienen `mp_payment_id` que consultar | Un pago `PRESENCIAL` nunca es consultado en Mercado Pago |
| Alerta de pedido demorado (RF-PED-11) | Para `EN_MESA`, medir desde `enviado_cocina_at` y solo si ya fue enviado a cocina | Un pedido en mesa sin enviar no genera alerta; uno enviado y sin cambio de estado, sí |
| **Liberación de mesa ocupada por reserva** *(tarea nueva)* | Cada minuto: toda mesa `OCUPADA` con una reserva `ASISTIO` cuya `hora_fin` ya pasó y **sin cuenta `ABIERTA`** vuelve a `LIBRE` (o `RESERVADA` si corresponde) y se avisa a los Mozos de la sede. Con cuenta `ABIERTA` nunca se libera | Reserva `ASISTIO` sin cuenta y con `hora_fin` pasada → la mesa queda libre; con cuenta `ABIERTA` → sigue ocupada; la liberación manual se rechaza (409) si hay cuenta `ABIERTA` y, si procede, queda en la auditoría |

> **Real:** la autocancelación (RN-03) y la conciliación (RF-PAG-04) excluyen `EN_MESA` y `canal = PRESENCIAL`; la alerta de demora mide desde `enviado_cocina_at`; la liberación de mesas la hace `reconciliar_mesas` (módulo `atencion_mesa`, cada 60 s), que además completa las reservas `asistio` sin cuenta pasada su hora de fin. Evidencia: `docs/notas-divergencias-specs.md` §7; `scheduler.py`.

---

## 7. Datos iniciales (seed)

> **Real (`backend/seed.py`):** 3 sedes (nombres provisionales `Sede 1`, `Sede 2` y `Sede 3` con direcciones de ejemplo en Ayacucho), 7 categorías, productos de demostración por sede, 4 mesas por sede, los 14 parámetros globales de §3.1, un catálogo inicial de 4 cupones, 1 `SUPER_ADMIN` y 1 `ADMIN_SEDE`, 1 `COCINA` y 1 `MOZO` por sede. Las credenciales de demostración están únicamente en `backend/seed.py` y no se reproducen en este documento.

- 3 registros en `sedes`.
- 7 registros en `categorias` (sección 3.3).
- Parámetros globales (sección 3.1).
- 1 usuario `SUPER_ADMIN`.
- 1 cuenta `COCINA`, 1 `ADMIN_SEDE` y 1 `MOZO` (demostración) por sede.
- Carta de ejemplo por sede para demostración.

---

## 8. Trazabilidad módulo → tablas

| Módulo | Tablas |
|--------|--------|
| Autenticación y Seguridad | usuarios, tokens_recuperacion |
| Menú Digital | categorias, productos, producto_etiquetas, recomendaciones_dia, favoritos, calificaciones |
| Pedidos | pedidos, pedido_detalles, pedido_historial_estados |
| Pagos | pagos, webhook_eventos |
| Reservas de Mesas | mesas, reservas, lista_espera |
| Atención en Mesa | cuentas (usa mesas, pedidos y pagos) |
| Fidelización | cuentas_fidelizacion, movimientos_puntos, catalogo_cupones, cupones |
| Inventario | insumos, recetas, movimientos_inventario |
| Administración Multisede | sedes, parametros, auditoria |
| Panel de Cocina (KDS) | usa pedidos y pedido_historial_estados (sin tablas propias; muestra `mesa_id` en los pedidos en mesa) |
| Notificaciones | sin tablas propias (Redis + Socket.IO) |

> **Real:** el modelo implementa **25 tablas** (más `alembic_version`; la 25.ª es `lista_espera`). Las cuatro tablas de diseño `producto_etiquetas`, `recomendaciones_dia`, `favoritos` y `calificaciones` se crearon en el Paso 26 (hoy el modelo tiene 29 tablas); dos tablas reales no estaban en la spec —`pedido_alertas_demora`, `incidentes_inventario`—. El diseño suma en realidad 27 tablas (no 25 como indicaba el conteo anterior). Los nombres reales de las tablas de reservas son `mesa` y `reserva`.

**Total (diseño original): 25 tablas** (24 + `cuentas`). Las del MVP: sedes, parametros, usuarios, categorias, productos, pedidos, pedido_detalles, pedido_historial_estados, pagos, webhook_eventos (10).

---

## 9. Puntos abiertos

- **Nombres y direcciones de las 3 sedes**: pendientes para el seed (hoy provisionales: `Sede 1` a `Sede 3`).
- **Índices de rendimiento de §4 y cola Redis de §5:** diseño pendiente de implementar o de ajustar la spec.
- **Pedido por QR (HU-58, 2.ª etapa):** falta definir cómo se modela el pedido "pendiente de confirmación del Mozo" (por ejemplo, un origen `QR` más un estado o marca de confirmación). Se resuelve al especificar esa etapa; no afecta a lo ya definido.
- **Puntos en pedido en mesa con cliente identificado:** *resuelto* — se acreditan al **cerrar la cuenta** (RN-08). El `UQ(pedido_id, tipo)` de `movimientos_puntos` sigue evitando duplicados.
- **Identificación del cliente en mesa:** cómo se asocia `pedidos.usuario_id` (el Mozo busca al cliente, o este escanea un código). A definir junto con el QR.
