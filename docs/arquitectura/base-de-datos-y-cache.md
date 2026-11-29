# Base de datos y estrategia de caché

## 1. Resumen

- **Motor:** MySQL 8.0 (InnoDB), según `.kiro/specs/database.md:6`. Las pruebas de `pytest` usan SQLite, que ignora `SELECT ... FOR UPDATE`.
- **ORM y migraciones:** SQLAlchemy mediante Flask-SQLAlchemy y Alembic mediante Flask-Migrate. Hay 26 revisiones en `backend/migrations/versions/`, con una sola cabeza: `d4a9c1e7b3f2`.
- **Redis:** caché de la carta, revocación de JWT, límites de peticiones, colas RQ, mensajes de Socket.IO, resultados temporales de reportes y bandeja de correo de desarrollo. No es la fuente de verdad del negocio.
- **Alcance:** modelo de datos, índices, transacciones y concurrencia, caché y limitaciones. Se basa en la lectura del código y de documentos existentes; para redactarlo no se consultó ninguna base ni se hicieron mediciones.

## 2. Modelo de datos

Los modelos declaran **30 tablas** en `backend/app/models/`, las mismas que crean las migraciones (sin contar la tabla de control de Alembic).

| Tabla principal | Propósito | Modelo |
|---|---|---|
| `sedes` | Locales de la cadena; delimitan la operación. | `backend/app/models/sede.py:9` |
| `usuarios` | Cuentas y roles. | `backend/app/models/usuario.py:12` |
| `categorias` | Categorías de la carta, por sede o globales heredadas. | `backend/app/models/categoria.py:8` |
| `productos` | Platillos de cada sede (en el código la tabla se llama `productos`). | `backend/app/models/producto.py:9` |
| `pedidos` | Pedidos y su estado de preparación y de pago. | `backend/app/models/pedido.py:18` |
| `pedido_detalles` | Líneas de cada pedido. | `backend/app/models/detalle_pedido.py:6` |
| `pagos` | Intentos de cobro, reembolsos y comprobantes. | `backend/app/models/pago.py:9` |
| `webhook_eventos` | Notificaciones recibidas de la pasarela, sin repetir. | `backend/app/models/webhook_evento.py:9` |
| `mesa` | Mesas de cada sede. | `backend/app/models/mesa.py:6` |
| `reserva` | Reservas de mesa. | `backend/app/models/reserva.py:13` |
| `lista_espera` | Inscripciones cuando no hay mesa. | `backend/app/models/lista_espera.py:9` |
| `cuentas` | Cuentas de atención en mesa. | `backend/app/models/cuenta.py:9` |
| `insumos` | Stock por sede. | `backend/app/models/insumo.py:12` |
| `recetas` | Insumos que consume cada producto. | `backend/app/models/receta.py:6` |
| `movimientos_inventario` | Entradas, salidas y reversiones de stock. | `backend/app/models/movimiento_inventario.py:12` |
| `cuentas_fidelizacion` | Saldo y nivel de puntos por cliente. | `backend/app/models/fidelizacion.py:14` |
| `movimientos_puntos` | Historial de puntos. | `backend/app/models/fidelizacion.py:84` |

Las otras 13 tablas son: `auditoria`, `calificaciones`, `catalogo_cupones`, `cupones`, `favoritos`, `incidentes_inventario`, `parametros`, `pedido_alertas_demora`, `pedido_historial_estados`, `producto_etiquetas`, `recomendaciones_dia`, `sede_portadas`, `tokens_recuperacion`.

**Diferencias con la especificación:** `.kiro/specs/database.md` usa en parte los nombres de diseño `mesas` y `reservas`; las tablas reales son `mesa` y `reserva`. Varias notas del documento describen un corte anterior (12 migraciones, reembolso y lista de espera pendientes). Aquí prevalece el código.

### Relaciones principales

Las claves foráneas salen de los modelos. `|o` indica una referencia opcional.

```mermaid
erDiagram
    sedes |o--o{ usuarios : "sede_id"
    sedes |o--o{ categorias : "sede_id"
    sedes ||--o{ productos : "sede_id"
    categorias ||--o{ productos : "categoria_id"
    sedes ||--o{ pedidos : "sede_id"
    usuarios |o--o{ pedidos : "usuario_id"
    pedidos ||--o{ pedido_detalles : "pedido_id"
    productos ||--o{ pedido_detalles : "producto_id"
    pedidos ||--o{ pagos : "pedido_id"
    sedes ||--o{ mesa : "sede_id"
    sedes ||--o{ reserva : "sede_id"
    mesa ||--o{ reserva : "mesa_id"
    usuarios |o--o{ reserva : "usuario_id"
    sedes ||--o{ insumos : "sede_id"
    productos ||--o{ recetas : "producto_id"
    insumos ||--o{ recetas : "insumo_id"
    insumos ||--o{ movimientos_inventario : "insumo_id"
    pedidos |o--o{ movimientos_inventario : "pedido_id"
```

## 3. Índices y rendimiento

Además de las claves primarias, MySQL usa los índices de las claves foráneas y de las restricciones únicas. Los siguientes son los índices con nombre declarados en los modelos.

### 3.1 Índices de rendimiento (migración `e4b7c1a9d305`)

`backend/migrations/versions/e4b7c1a9d305_indices_de_rendimiento.py` crea los cuatro y su cabecera indica las consultas.

| Índice | Columnas | Consulta a la que sirve | Declarado en |
|---|---|---|---|
| `ix_pedidos_sede_created` | `pedidos(sede_id, created_at)` | Historial y panel de pedidos por sede y fecha; dashboard | `backend/app/models/pedido.py:22` |
| `ix_pedidos_usuario_created` | `pedidos(usuario_id, created_at)` | `GET /api/pedidos/mis-pedidos` | `backend/app/models/pedido.py:23` |
| `ix_pedidos_estado_pago_created` | `pedidos(estado_pago, created_at)` | Tarea de autocancelación (RN-03), cada 60 s | `backend/app/models/pedido.py:24` |
| `ix_productos_sede_activo_cat` | `productos(sede_id, activo, categoria_id)` | Carta por sede, categoría y estado activo | `backend/app/models/producto.py:12` |

El `downgrade` asegura antes un índice para cada clave foránea afectada (`backend/migrations/versions/e4b7c1a9d305_indices_de_rendimiento.py:34`).

### 3.2 Otros índices con uso documentado

El uso se toma de la sección de índices de `.kiro/specs/database.md:653`.

| Índice | Columnas | Consulta a la que sirve | Declarado en |
|---|---|---|---|
| `ix_pedidos_sede_modalidad_enviado` | `pedidos(sede_id, modalidad, enviado_cocina_at)` | Cola del KDS para pedidos en mesa | `backend/app/models/pedido.py:20` |
| `ix_pedidos_cuenta` | `pedidos(cuenta_id)` | Pedidos de una cuenta | `backend/app/models/pedido.py:21` |
| `ix_pagos_estado_created_at` | `pagos(estado, created_at)` | Conciliación con Mercado Pago | `backend/app/models/pago.py:11` |
| `ix_pagos_cuenta` | `pagos(cuenta_id)` | Pagos de una cuenta cerrada | `backend/app/models/pago.py:12` |
| `ix_reserva_mesa_fecha_estado_hora` | `reserva(mesa_id, fecha, estado, hora)` | Cruces de horario y bloqueo de disponibilidad | `backend/app/models/reserva.py:18` |
| `ix_reserva_sede_fecha_estado` | `reserva(sede_id, fecha, estado)` | Reservas del día | `backend/app/models/reserva.py:19` |
| `ix_cuentas_sede_estado` | `cuentas(sede_id, estado)` | Cuentas abiertas de la sede | `backend/app/models/cuenta.py:18` |
| `ix_cuentas_mozo_estado` | `cuentas(mozo_id, estado)` | Cuentas abiertas de un mozo | `backend/app/models/cuenta.py:19` |
| `ix_lista_espera_sede_fecha_estado` | `lista_espera(sede_id, fecha, estado)` | Aviso al liberarse una mesa | `backend/app/models/lista_espera.py:12` |
| `ix_movimiento_inventario_insumo_created` | `movimientos_inventario(insumo_id, created_at)` | Historial de movimientos | `backend/app/models/movimiento_inventario.py:15` |
| `ix_auditoria_sede_created` | `auditoria(sede_id, created_at)` | Consulta de auditoría | `backend/app/models/auditoria.py:33` |
| `ix_cupones_usuario_estado` | `cupones(usuario_id, estado)` | Cupones disponibles del cliente | `backend/app/models/fidelizacion.py:62` |

### 3.3 Otros índices: uso inferido

Para estos, la columna de consulta es una **inferencia a partir de las columnas**; no se verificó contra un plan de ejecución.

| Índice | Columnas | Consulta a la que sirve | Declarado en |
|---|---|---|---|
| `ix_reserva_usuario_fecha` | `reserva(usuario_id, fecha)` | Reservas de un cliente registrado por fecha | `backend/app/models/reserva.py:20` |
| `ix_mesa_sede_activo_tipo_capacidad` | `mesa(sede_id, activo, tipo_ocasion, capacidad)` | Búsqueda de mesas candidatas | `backend/app/models/mesa.py:10` |
| `ix_movimientos_puntos_usuario_creado` | `movimientos_puntos(usuario_id, created_at)` | Historial de puntos del cliente | `backend/app/models/fidelizacion.py:87` |
| `ix_insumos_sede_activo` | `insumos(sede_id, activo)` | Insumos activos de una sede | `backend/app/models/insumo.py:15` |
| `ix_incidente_inventario_sede_estado` | `incidentes_inventario(sede_id, estado)` | Incidentes de una sede por estado | `backend/app/models/incidente_inventario.py:12` |
| `ix_alerta_demora_sede_alertado` | `pedido_alertas_demora(sede_id, alertado_at)` | Alertas de una sede por fecha | `backend/app/models/pedido_alerta_demora.py:12` |
| `ix_producto_etiquetas_etiqueta` | `producto_etiquetas(etiqueta)` | Productos con una etiqueta | `backend/app/models/producto_etiqueta.py:9` |
| `ix_recomendaciones_dia_producto` | `recomendaciones_dia(producto_id)` | Recomendaciones de un producto | `backend/app/models/recomendacion_dia.py:9` |
| `ix_favoritos_producto` | `favoritos(producto_id)` | Favoritos de un producto | `backend/app/models/favorito.py:8` |
| `ix_calificaciones_producto` | `calificaciones(producto_id)` | Calificaciones de un producto | `backend/app/models/calificacion.py:15` |

Además, `sede_portadas.sede_id` declara `index=True` (`backend/app/models/sede_portada.py:12`).

### 3.4 Análisis EXPLAIN existente

Se transcribe lo registrado. No se repitió.

> Entran `pedidos(sede_id, created_at)`, `pedidos(usuario_id, created_at)`, `pedidos(estado_pago, created_at)` y `productos(sede_id, activo, categoria_id)`. Se dejó fuera `pedidos(sede_id, estado, pagado_at)` (KDS): ordena por `COALESCE(pagado_at, enviado_cocina_at)` y el índice no evita el `filesort`. `EXPLAIN` sobre tablas temporales con 60.000 pedidos y 10.000 productos sintéticos; con 25 % de pagos pendientes el optimizador no usa el índice de autocancelación, con 0,5 % sí.
>
> Fuente: `docs/notas-divergencias-specs.md:260`

> Sin índice a propósito: `pedidos(sede_id, estado, pagado_at)` para el KDS. La consulta ordena por `COALESCE(pagado_at, enviado_cocina_at)`, una expresión que ese índice no puede usar: con `FORCE INDEX` el plan sigue haciendo `filesort` y estima 12.000 filas. Se revisará con datos reales en la prueba de carga de la Fase 4. `lista_espera` sigue sin existir.
>
> Fuente: `.kiro/specs/database.md:657`

La tabla de índices de ese mismo documento todavía lista `pedidos(sede_id, estado, pagado_at)`, pero ese índice no está en los modelos. La última frase de la cita sobre `lista_espera` también está desactualizada: la tabla ya existe.

Existe además una medición registrada para reportes:

> * Evidencia PC2. En raiz_andina_e2e, upgrade -> downgrade de un paso -> upgrade restauro el mismo SHOW CREATE TABLE auditoria, ignorando AUTO_INCREMENT, y comprobo la limpieza de una fila EXPORTAR/reportes. La cadena desde cero llega a a6d9e4b7c215. Con 3.017 pedidos, maximo 196.8 ms para 30 dias y 387.5 ms para 90; EXPLAIN uso indices existentes, sin justificar uno nuevo para confirmado_at.
>
> Fuente: `docs/notas-divergencias-specs.md:467`

El registro no detalla el equipo ni la carga concurrente, por lo que no debe leerse como rendimiento en producción.

## 4. Transacciones y concurrencia

No se usa una columna de versión (bloqueo optimista): no hay `version_id_col` en `backend/app`. Las carreras se controlan con bloqueos de fila, actualizaciones condicionadas, restricciones únicas y puntos de guardado.

### 4.1 Pagos

- **Orden de bloqueo:** primero el pago y después el pedido (`backend/app/modules/pagos/application/reembolso.py:3`).
- **Confirmación:** bloquea el pago por su identificador externo (`backend/app/modules/pagos/infrastructure/repositories.py:24`) y luego el pedido (`backend/app/modules/pagos/infrastructure/repositories.py:31`); el caso de uso empieza en `backend/app/modules/pagos/application/confirmation.py:30`.
- **Expiración de pedidos:** respeta el mismo orden (`backend/app/modules/pedidos/infrastructure/cancelacion.py:73`, `backend/app/modules/pedidos/infrastructure/cancelacion.py:79`).
- **Webhooks repetidos:** `evento_id` es único (`backend/app/models/webhook_evento.py:12`) y el alta usa un punto de guardado (`backend/app/modules/pagos/infrastructure/workflow_repositories.py:123`).
- **Identificadores únicos:** `mp_payment_id`, `mp_refund_id` y `comprobante_numero` (`backend/app/models/pago.py:49`, líneas 49, 50 y 53).

### 4.2 Reembolsos

- Bloquea el pago (`backend/app/modules/pagos/application/reembolso.py:109`) y después el pedido (`backend/app/modules/pagos/application/reembolso.py:112`); los `FOR UPDATE` están en `backend/app/modules/pagos/infrastructure/reembolso_repository.py:29` y `backend/app/modules/pagos/infrastructure/reembolso_repository.py:36`.
- La llamada a la pasarela ocurre con ambos bloqueos tomados y con un tiempo de espera corto (`backend/app/modules/pagos/application/reembolso.py:4`).
- La clave de idempotencia es determinista por pago (`backend/app/modules/pagos/domain/reembolso.py:149`).

### 4.3 Reservas

- La selección y el alta ocurren en una transacción (`backend/app/modules/reservas/application/service.py:396`).
- Se bloquean las mesas candidatas en orden estable (`backend/app/modules/reservas/infrastructure/repositories.py:119`, `backend/app/modules/reservas/infrastructure/repositories.py:122`) y las reservas activas (`backend/app/modules/reservas/infrastructure/repositories.py:135`).
- El solape de horarios **no** tiene una restricción única en la base: depende de esos bloqueos.
- En atención en mesa, la mesa se bloquea (`backend/app/modules/atencion_mesa/infrastructure/repositories.py:37`) y un índice único funcional impide dos cuentas abiertas (`backend/app/models/cuenta.py:14`).

### 4.4 Inventario

- El descuento corre en un punto de guardado (`backend/app/modules/inventario/infrastructure/repositories.py:551`) y bloquea los insumos ordenados por `id` (`backend/app/modules/inventario/infrastructure/repositories.py:566`, `backend/app/modules/inventario/infrastructure/repositories.py:567`).
- La resta es atómica y condicionada a que alcance el stock (`backend/app/modules/inventario/infrastructure/repositories.py:577`, `backend/app/modules/inventario/infrastructure/repositories.py:578`).
- La unicidad `(insumo_id, pedido_id, tipo)` evita repetir movimientos (`backend/app/models/movimiento_inventario.py:14`); un `IntegrityError` se trata como operación ya aplicada (`backend/app/modules/inventario/infrastructure/repositories.py:594`).

### 4.5 Puntos de fidelización

- La cuenta se obtiene bloqueada (`backend/app/modules/fidelizacion/infrastructure/repositories.py:31`) y su creación evita el interbloqueo documentado en `backend/app/modules/fidelizacion/infrastructure/repositories.py:34`.
- El canje toma ese bloqueo (`backend/app/modules/fidelizacion/application/service.py:224`).
- `UNIQUE(pedido_id, tipo)` decide los movimientos repetidos (`backend/app/models/fidelizacion.py:86`, `backend/app/modules/fidelizacion/infrastructure/repositories.py:89`).
- Un cupón pasa a `USADO` solo si sigue `DISPONIBLE` (`backend/app/modules/fidelizacion/infrastructure/repositories.py:226`).
- Una restricción impide saldos negativos (`backend/app/models/fidelizacion.py:16`).

### 4.6 Verificación concurrente

El estado es el registrado en `.kiro/specs/quality-scenarios.md`; **no se ejecutó ningún script para este documento**. Las instrucciones están en `backend/scripts/README.md`.

| Escenario | Tema | Script | Estado registrado | Lo que falta | Fuente |
|---|---|---|---|---|---|
| ESC-13 | Eventos duplicados | `backend/scripts/verificar_puntos_concurrentes.py` | Cumple; validado en MySQL de desarrollo con filas propias; falta repetir en base aislada | Repetir el script en una base aislada `_test` | `.kiro/specs/quality-scenarios.md:92` |
| ESC-14 | Reservas simultáneas | `backend/scripts/verificar_reservas_concurrentes.py` | Pendiente | Ejecutar el script contra MySQL en una base aislada y registrar el resultado | `.kiro/specs/quality-scenarios.md:93` |
| ESC-15 | Consumo simultáneo de stock | `backend/scripts/verificar_inventario_concurrente.py` | Pendiente | Ejecutar con concurrencia real en una base aislada y registrar el resultado | `.kiro/specs/quality-scenarios.md:94` |
| ESC-22 | Apertura simultánea de mesa | `backend/scripts/verificar_cuentas_concurrentes.py` | Cumple; validado en MySQL de desarrollo con filas propias; falta repetir en base aislada | Repetir en base aislada `_test`; no se midió el p95 ≤ 1.5 s de la respuesta | `.kiro/specs/quality-scenarios.md:104` |
| ESC-23 | Reembolso doble o contra cancelación | `backend/scripts/verificar_reembolso_concurrente.py` | Cumple; validado en MySQL de desarrollo con filas propias; falta repetir en base aislada | Repetir en una base aislada `_test` | `.kiro/specs/quality-scenarios.md:103` |
| ESC-24 | Pago tardío | `backend/scripts/verificar_pago_tardio_concurrente.py` | Cumple; validado en MySQL de desarrollo con filas propias; falta repetir en base aislada | Repetir en una base aislada `_test` | `.kiro/specs/quality-scenarios.md:102` |
| ESC-25 | Calificación, recomendado y favorito | `backend/scripts/verificar_menu_concurrente.py` | Cumple; validado en MySQL de desarrollo con filas propias; falta repetir en base aislada | Repetir en una base aislada `_test` | `.kiro/specs/quality-scenarios.md:101` |

ESC-14 y ESC-15 tienen mecanismo y script, pero figuran como **pendientes**: no se afirma que hayan pasado. Los que cumplen se validaron en MySQL de desarrollo y les falta repetirse en una base aislada. Para la lista de espera existe también `backend/scripts/verificar_lista_espera_concurrente.py`, fuera de los escenarios de esta tabla.

## 5. Estrategia de caché con Redis

El diseño AWS usa ElastiCache Valkey 9.0 en `cache.t4g.small` en subredes privadas y conserva el protocolo y el cliente Redis. RDS MySQL 8.4 LTS conserva la fuente de verdad. La [guía de despliegue](../despliegue.md) documenta TLS, acceso privado y compatibilidad pendiente.

### 5.1 Qué se cachea

| Dato | Clave | TTL | Fuente |
|---|---|---|---|
| Carta pública de una sede (JSON) | `carta:publica:sede:{sede_id}` | 300 s | `backend/app/modules/menu/infrastructure/carta_cache.py:10` |
| Ranking de más vendidos | `carta:mas-vendido:sede:{sede_id}:{fecha}` | 300 s | `backend/app/modules/menu/infrastructure/carta_cache.py:11` |
| Conjunto de sedes cacheadas | `carta:publica:sedes` | sin TTL | `backend/app/modules/menu/infrastructure/carta_cache.py:12` |
| Claves de ranking de una sede | `carta:mas-vendido:claves:{sede_id}` | sin TTL | `backend/app/modules/menu/infrastructure/carta_cache.py:13` |
| Contador de aciertos | `carta:cache:aciertos` | sin TTL | `backend/app/modules/menu/infrastructure/carta_cache.py:14` |
| Contador de fallos | `carta:cache:fallos` | sin TTL | `backend/app/modules/menu/infrastructure/carta_cache.py:15` |

El TTL es `5 * 60` (`backend/app/modules/menu/infrastructure/carta_cache.py:9`) y se aplica en `backend/app/modules/menu/infrastructure/carta_cache.py:55` y `backend/app/modules/menu/infrastructure/carta_cache.py:77`.

El patrón es *cache-aside*: se lee Redis y, si no hay valor, se consulta MySQL y se guarda (`backend/app/modules/menu/infrastructure/carta_cache.py:36`). La caché de carta se usa al listar categorías con sede (`backend/app/modules/menu/infrastructure/repositories.py:65`); sin sede, se lee MySQL (`backend/app/modules/menu/infrastructure/repositories.py:62`).

Otros usos de Redis:

| Uso | Clave | TTL | Fuente |
|---|---|---|---|
| Token revocado | `jwt:revocado:{jti}` | vida restante del token | `backend/app/extensions.py:68` |
| Cierre de sesiones de una cuenta | `jwt:sesiones_desde:{id}` | duración del token de refresco | `backend/app/extensions.py:69` |
| Límites de peticiones | prefijo `limite` | según la ventana | `backend/config.py:53` |
| Exportaciones largas | `reportes:exportacion:{id}` | 3600 s | `backend/app/modules/reportes/infrastructure/exportaciones_async.py:17` |
| Correo de desarrollo | `dev:correos:{destinatario}` | 3600 s, máximo 20 | `backend/app/modules/autenticacion/infrastructure/mailer.py:12` |

### 5.2 Invalidación

- **Por sede:** borra la carta y los rankings de esa sede (`backend/app/modules/menu/infrastructure/carta_cache.py:85`).
- **Todas las sedes:** borra las cartas registradas en el conjunto; no borra las claves de ranking, que expiran por TTL (`backend/app/modules/menu/infrastructure/carta_cache.py:99`).
- **Quién invalida:** las escrituras de Menú tras su commit, salvo el caso del último punto (por ejemplo, `backend/app/modules/menu/infrastructure/repositories.py:212`), y las etiquetas, el recomendado y las calificaciones (`backend/app/modules/menu/application/destacados.py:63`, `backend/app/modules/menu/application/opiniones.py:80`).
- **Riesgo detectado al leer el código (no reproducido):** cuando Inventario cambia el agotado automático llama con `confirmar=False` (`backend/app/modules/inventario/infrastructure/repositories.py:701`); Menú hace `flush` e invalida **antes** del commit externo (`backend/app/modules/menu/infrastructure/repositories.py:258`, `backend/app/modules/menu/infrastructure/repositories.py:259`). Una lectura simultánea podría volver a cachear el valor anterior hasta que venza el TTL.

### 5.3 Métricas de aciertos y fallos

- Un acierto incrementa su contador (`backend/app/modules/menu/infrastructure/carta_cache.py:46`) y un fallo el suyo (`backend/app/modules/menu/infrastructure/carta_cache.py:54`).
- `metricas()` devuelve aciertos, fallos, total y tasa de acierto (`backend/app/modules/menu/infrastructure/carta_cache.py:111`). Son globales, no por sede, y no incluyen el ranking de más vendidos.
- Se consultan en `GET /api/carta/cache-metricas`, para `SUPER_ADMIN` y `ADMIN_SEDE` (`backend/app/modules/menu/presentation/routes.py:45`).
- Las pruebas de la caché están en `backend/tests/unit/test_cache_carta.py`.

### 5.4 Cuando Redis cae

| Función | Comportamiento | Código | Prueba |
|---|---|---|---|
| Carta | Se lee desde MySQL | `backend/app/modules/menu/infrastructure/carta_cache.py:43` | `backend/tests/integration/test_redis_degradado.py:42` |
| Pedido y pago | Se registran igualmente | La persistencia es en MySQL; ver la prueba | `backend/tests/integration/test_redis_degradado.py:57` |
| Límite de inicio de sesión | Pasa a memoria del proceso | `backend/config.py:44` | `backend/tests/integration/test_redis_degradado.py:83` |
| Revocación de JWT | *Fail-open*: un token revocado puede seguir valiendo hasta expirar | `backend/app/extensions.py:197` | `backend/tests/integration/test_redis_degradado.py:106` |
| Métricas | Ceros y `degradado: true` | `backend/app/modules/menu/infrastructure/carta_cache.py:118` | No está en ese archivo de prueba |

El aviso se registra una vez por caída (`backend/app/extensions.py:73`) y la recuperación también (`backend/app/extensions.py:90`). Estas pruebas simulan el fallo con dobles; no detienen un servidor Redis real.

## 6. Limitaciones y trabajo futuro

- **Carga (entorno local, una laptop, una repetición por etapa):** resultados, condiciones y evidencia en [`docs/evidencias/carga/RESUMEN.md`](../evidencias/carga/RESUMEN.md). No demuestran el comportamiento en producción.
  - **Caché de la carta:** acierto entre 99.91 % y 99.96 % en E1–E4 y E3-B (ESC-01 pide ≥ 90 %).
  - **ESC-01 y ESC-02 con 1 000 usuarios:** con la configuración desplegada (A, 1 worker × 8 hilos) **no cumplen** (p95 de la carta 1.8 s y de crear pedido 1.9 s); con B (4 workers, no desplegada) **cumplen** (25 ms y 180 ms; sin pagos). 0 pedidos perdidos y 0 % de error en ambas. La corrida A usó batería y la B corriente, así que la diferencia no se atribuye solo a los workers. ESC-04: A no cumple; B parcial (sin autoescalado).
  - **ESC-07 (Redis detenido unos 5 minutos):** antes del cortocircuito, 5.08 % de errores en la corrida, con tiempos de espera de 30 s; después, 0 errores, 570 de 570 pedidos y p95 móvil de la carta de 0.6 s como máximo (meta ≤ 2 s). Quedan respuestas aisladas de hasta ~8 s sin causa determinada.
  - **Estrés (E4, solo A):** hasta 2 000 usuarios sin errores, con la latencia degradada (p95 de la carta 7.4 s). El pico de ESC-04 es de 200 a 1 000.
- **Escenarios de Locust:** carta, pedidos, seguimiento y cocina en `loadtests/locustfile.py`, y límite de login en `loadtests/locustfile_login.py`; sin Socket.IO ni pagos.
- **Tiempos de consultas:** fuera de la medición de reportes citada en 3.4, no hay tiempos registrados en las fuentes revisadas. El `EXPLAIN` usó datos sintéticos; el índice del KDS queda por revisar con datos reales.
- **Concurrencia:** ejecutar ESC-14 y ESC-15 en una base aislada y repetir allí los demás.
- **Caché:** revisar la invalidación previa al commit descrita en 5.2 y reproducirla con una prueba antes de cambiarla.
- **Documentación:** actualizar en `.kiro/specs/database.md` las notas de índices, claves de Redis y migraciones que ya no coinciden con el código.

## 7. Tabla resumen

| Aspecto | Decisión | Archivo | Evidencia |
|---|---|---|---|
| Persistencia | MySQL como fuente de verdad | `.kiro/specs/database.md` | Especificación y 26 migraciones |
| Rendimiento | Cuatro índices compuestos | `backend/migrations/versions/e4b7c1a9d305_indices_de_rendimiento.py` | `EXPLAIN` con datos sintéticos |
| Pagos y reembolsos | Bloqueo pago y luego pedido | `backend/app/modules/pagos/application/reembolso.py` | ESC-23 y ESC-24: cumplen en desarrollo; falta base aislada |
| Reservas | `FOR UPDATE` en orden estable | `backend/app/modules/reservas/infrastructure/repositories.py` | ESC-14 pendiente |
| Inventario | Resta atómica y unicidad | `backend/app/modules/inventario/infrastructure/repositories.py` | ESC-15 pendiente |
| Puntos | Bloqueo de cuenta y unicidad | `backend/app/modules/fidelizacion/infrastructure/repositories.py` | ESC-13: cumple en desarrollo; falta base aislada |
| Caché de carta | Por sede, TTL de 300 s e invalidación | `backend/app/modules/menu/infrastructure/carta_cache.py` | `backend/tests/unit/test_cache_carta.py` |
| Redis caído | Degradación por función | `backend/app/extensions.py` | `backend/tests/integration/test_redis_degradado.py` |
| Carga | Medida en entorno local; con 1 000 usuarios la configuración desplegada no cumple ESC-01 ni ESC-02 | `loadtests/locustfile.py` | `docs/evidencias/carga/RESUMEN.md` |
