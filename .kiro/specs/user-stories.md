# user-stories.md — Raíz Andina

**Sistema Integral de Pedidos y Gestión — Cadena Raíz Andina (3 sedes, Ayacucho)**
Curso: Arquitectura de Software (IS488, G2) · Autor: Jhonatan Conde Taquiri (27221201) · Metodología: Scrum + SDD

> Historias de usuario agrupadas por épica (una por módulo). Cada historia se traza a los requisitos de `requirements.md` y sus criterios de aceptación se escriben en formato **Dado / Cuando / Entonces**, listos para convertirse en pruebas.

---

## Convenciones

- **HU-NN**: historia de usuario. **CA**: criterio de aceptación.
- **Prioridad:** `MVP` o `INC` (igual que en `requirements.md`).
- **Puntos:** esfuerzo relativo en escala Fibonacci (1, 2, 3, 5, 8, 13).
- Actores: Cliente (A1), Cocina (A2), Administrador de Sede (A3), Súper Administrador (A4), Mozo (A5).

---

## Épica E0 — Autenticación y Seguridad

### HU-01 · Registrarme como cliente
**Como** cliente **quiero** crear una cuenta **para** guardar mi historial, favoritos y puntos.
Prioridad: MVP · Puntos: 2 · Trazabilidad: RF-AUT-01
- **CA1** Dado que ingreso nombre, correo, teléfono y contraseña válidos, cuando envío el formulario, entonces se crea mi cuenta con rol CLIENTE y quedo con sesión iniciada.
- **CA2** Dado un correo ya registrado, cuando intento registrarme, entonces veo un error y no se crea la cuenta.
- **CA3** Dada una contraseña de menos de 8 caracteres, cuando envío, entonces se rechaza con un mensaje claro.
- **CA4** Dado el formulario de registro, cuando navego por teclado o desde un móvil, entonces puedo mostrar u ocultar la contraseña y regresar al inicio de sesión o a la carta.

### HU-02 · Iniciar sesión
**Como** usuario de cualquier rol **quiero** iniciar sesión con correo y contraseña **para** acceder a mis funciones.
Prioridad: MVP · Puntos: 3 · Trazabilidad: RF-AUT-02, RF-AUT-05, RNF-07
- **CA1** Dadas credenciales correctas, cuando inicio sesión, entonces recibo un token con mi rol y sede, y se me lleva a mi panel (cliente `/`, administrador `/admin`, cocina `/cocina`).
- **CA2** Dadas credenciales incorrectas, cuando inicio sesión, entonces veo "correo o contraseña incorrectos" sin indicar cuál falló.
- **CA3** Dados demasiados intentos fallidos seguidos, cuando vuelvo a intentar, entonces recibo un aviso de espera (límite de peticiones).
- **CA4** Dada una cuenta desactivada, cuando inicio sesión, entonces se me niega el acceso.
- **CA5** Dada la pantalla de inicio de sesión, cuando uso los enlaces de ayuda, entonces puedo abrir la recuperación, el registro o la carta. Puedo mostrar u ocultar mi contraseña sin enviar el formulario.

### HU-03 · Mantener y cerrar sesión
**Como** usuario **quiero** que mi sesión se renueve sola y poder cerrarla **para** no volver a escribir mi contraseña a cada rato y proteger mi cuenta.
Prioridad: MVP · Puntos: 2 · Trazabilidad: RF-AUT-03, RF-AUT-04
- **CA1** Dado que mi token de acceso expiró y mi token de refresco sigue vigente, cuando hago una acción, entonces la sesión se renueva sin pedirme contraseña.
- **CA2** Dado que cierro sesión, cuando alguien intenta usar mi token anterior, entonces el sistema lo rechaza.

### HU-04 · Comprar como invitado
**Como** cliente sin cuenta **quiero** hacer un pedido dando solo mis datos de contacto **para** comprar rápido.
Prioridad: MVP · Puntos: 3 · Trazabilidad: RF-AUT-06, RN-13
- **CA1** Dado que no tengo sesión, cuando confirmo un pedido, entonces se me piden nombre, teléfono y correo, y el pedido se registra sin cuenta.
- **CA2** Dado que terminé mi pedido como invitado, entonces recibo un código de pedido y un token de seguimiento de 32 bytes, mostrado una sola vez y guardado localmente por código de pedido.
- **CA3** Dado que soy invitado, entonces no acumulo puntos ni puedo guardar favoritos ni calificar.
- **CA4** Dado que cambio de dispositivo o borro los datos del navegador, entonces entiendo que no podré recuperar el seguimiento de ese pedido de invitado.

### HU-05 · Gestionar cuentas del personal
**Como** Súper Administrador **quiero** crear, desactivar y asignar sede a cuentas de Administrador, Cocina y Mozo **para** controlar quién opera cada sede.
Prioridad: MVP · Puntos: 3 · Trazabilidad: RF-AUT-08, RN-15
- **CA1** Dado que creo una cuenta ADMIN_SEDE, COCINA o MOZO, cuando no indico sede, entonces el sistema no la guarda.
- **CA2** Dado que desactivo una cuenta, cuando esa persona intenta entrar, entonces se le niega el acceso.
- **CA3** Dado que ya existe una cuenta COCINA en una sede, cuando intento crear otra en la misma sede, entonces el sistema lo impide (cuenta compartida por sede).

### HU-06 · Recuperar mi contraseña
**Como** usuario **quiero** restablecer mi contraseña por correo **para** recuperar el acceso si la olvido.
Prioridad: INC · Puntos: 3 · Trazabilidad: RF-AUT-07
- **CA1** Dado un correo registrado, cuando pido recuperar, entonces recibo un enlace válido por 30 minutos.
- **CA2** Dado un enlace ya usado o vencido, cuando lo abro, entonces se rechaza.
- **CA3** Dado un correo no registrado, cuando pido recuperar, entonces veo el mismo mensaje de éxito (no se revela si el correo existe).
- **CA4** Dado un enlace incompleto o rechazado, cuando el formulario muestra el error, entonces puedo solicitar un enlace nuevo. Cuando la contraseña se actualiza, puedo regresar al inicio de sesión.

---

## Épica E1 — Menú Digital

### HU-07 · Seleccionar sede
**Como** cliente **quiero** elegir la sede antes de ver la carta **para** pedir de la sucursal que me corresponde.
Prioridad: MVP · Puntos: 2 · Trazabilidad: RF-MEN-00, RN-01, RN-02
- **CA1** Dado que entro al sistema sin sede elegida, cuando intento ver la carta, entonces se me pide seleccionar una de las sedes activas.
- **CA2** Dado que elegí una sede, entonces la carta, el carrito y el tiempo estimado corresponden solo a esa sede.
- **CA3** Dado que tengo productos en el carrito, cuando cambio de sede, entonces se me pide confirmar y el carrito se vacía.

### HU-08 · Ver la carta
**Como** cliente **quiero** ver la carta por categorías con foto, precio y disponibilidad **para** decidir qué pedir.
Prioridad: MVP · Puntos: 3 · Trazabilidad: RF-MEN-01, RF-MEN-02, RNF-02
- **CA1** Dada una sede seleccionada, cuando abro la carta, entonces veo los productos activos agrupados en las 7 categorías, en su orden.
- **CA2** Dado un producto agotado, entonces aparece marcado como "Agotado" y no puedo agregarlo al carrito.
- **CA3** Dado que la carta está en caché, cuando la abro, entonces carga dentro de la meta de RNF-02.

### HU-09 · Gestionar productos de mi sede
**Como** Administrador de Sede **quiero** crear, editar y activar/desactivar productos **para** mantener la carta al día, incluidos platos de temporada.
Prioridad: MVP · Puntos: 5 · Trazabilidad: RF-MEN-03, RN-04, RN-16
- **CA1** Dado que creo un producto con nombre, categoría, descripción y precio mayor a 0, entonces aparece en la carta de mi sede.
- **CA2** Dado que cambio el precio de un producto, entonces los pedidos ya hechos conservan su precio original.
- **CA3** Dado que desactivo un producto, entonces deja de verse en la carta pero sigue en el historial de pedidos.
- **CA4** Dado que soy administrador de una sede, entonces no puedo ver ni editar productos de otra sede.
- **CA5** Toda creación o edición queda registrada en la auditoría.

### HU-10 · Subir la foto de un producto
**Como** Administrador de Sede **quiero** subir la foto de cada plato **para** que la carta sea atractiva.
Prioridad: MVP · Puntos: 3 · Trazabilidad: RF-MEN-04
- **CA1** Dada una imagen JPG/PNG/WebP de hasta 5 MB, cuando la subo, entonces se guarda en Cloudinary y se muestra en el producto.
- **CA2** Dado que reemplazo la foto, entonces la anterior se elimina de Cloudinary.
- **CA3** Dado un archivo de otro tipo o más grande, entonces se rechaza.

### HU-11 · Marcar un producto como agotado
**Como** Administrador de Sede **quiero** marcar un plato como agotado **para** que nadie lo pida cuando se acabó.
Prioridad: MVP · Puntos: 1 · Trazabilidad: RF-MEN-05, RN-07
- **CA1** Dado que marco un producto como agotado, entonces en menos de 5 s aparece como "Agotado" en la carta de los clientes.
- **CA2** Dado que lo desmarco, entonces vuelve a estar disponible.

### HU-12 · Buscar y filtrar en la carta
**Como** cliente **quiero** buscar por nombre y filtrar por categoría, precio y etiqueta **para** encontrar rápido lo que quiero.
Prioridad: INC · Puntos: 2 · Trazabilidad: RF-MEN-06
- **CA1** Dado que escribo "tallarín", entonces veo solo los productos cuyo nombre lo contiene, sin importar tildes ni mayúsculas.
- **CA2** Dado que combino filtros, entonces el resultado cumple todos a la vez.

### HU-13 · Etiquetar productos
**Como** Administrador de Sede **quiero** poner etiquetas *más vendido*, *nuevo* y *picante* **para** orientar al cliente.
Prioridad: INC · Puntos: 1 · Trazabilidad: RF-MEN-07
- **CA1** Dado que asigno una o varias etiquetas, entonces se muestran como distintivos en el producto.

### HU-14 · Publicar el plato recomendado del día
**Como** Administrador de Sede **quiero** elegir un plato recomendado del día **para** destacarlo en la carta.
Prioridad: INC · Puntos: 2 · Trazabilidad: RF-MEN-08
- **CA1** Dado que elijo un producto de mi sede para hoy, entonces aparece destacado al inicio de la carta.
- **CA2** Dado que ya hay un recomendado hoy, cuando elijo otro, entonces reemplaza al anterior (uno por día y sede).

### HU-15 · Guardar favoritos
**Como** cliente registrado **quiero** marcar platos como favoritos **para** encontrarlos después.
Prioridad: INC · Puntos: 2 · Trazabilidad: RF-MEN-09
- **CA1** Dado que marco un producto, entonces aparece en mi lista de favoritos.
- **CA2** Dado que vuelvo a tocarlo, entonces se quita de la lista.

### HU-16 · Calificar un plato
**Como** cliente registrado **quiero** calificar con estrellas los platos que compré **para** dar mi opinión.
Prioridad: INC · Puntos: 3 · Trazabilidad: RF-MEN-10, RN-14
- **CA1** Dado que tengo un pedido entregado con ese producto, cuando lo califico de 1 a 5, entonces se guarda y se actualiza el promedio.
- **CA2** Dado que no lo he comprado, entonces no puedo calificarlo.
- **CA3** Dado que ya lo califiqué, cuando vuelvo a calificar, entonces se actualiza mi calificación (no se duplica).

### HU-17 · Carta con efecto visual
**Como** cliente **quiero** una carta con desplazamiento parallax **para** que la experiencia sea atractiva.
Prioridad: INC · Puntos: 3 · Trazabilidad: RF-MEN-11, RNF-11
- **CA1** Dado que desplazo la carta, entonces las imágenes de sección se mueven con efecto parallax.
- **CA2** Dado un celular de 360 px o la opción de "reducir movimiento" activa, entonces la carta sigue siendo usable.

> **Paso 26 (menú incremento) — estado real y precisiones.** **HU-12:** se filtra en el NAVEGADOR sobre la carta ya cargada de la sede (sin recargar ni volver a llamar al servidor; la caché y la meta RNF-02 no cambian); la búsqueda ignora tildes y mayúsculas; los filtros por categoría, rango de precio (mínimo y máximo) y etiqueta se combinan con «Y»; hay botón «Limpiar filtros», estado vacío en español y anuncio de la cantidad de resultados; los agotados se muestran atenuados, no se ocultan. **HU-13:** «más vendido» es SOLO manual (lo asigna el administrador); el automático queda para después del Paso 27; `PUT /api/platillos/{id}/etiquetas` reemplaza el conjunto (lista vacía = quitarlas), `MAS_VENDIDO` / `NUEVO` / `PICANTE`, 422 `ETIQUETA_NO_PERMITIDA`; ADMIN_SEDE solo de su sede (otra: 404) y SUPER_ADMIN de cualquiera. **HU-14:** un recomendado por sede y día (UNIQUE sede + fecha, reemplazo por upsert); «hoy» es la fecha de Lima; se consulta por fecha SIN caché (`GET /api/recomendado-del-dia?sede_id=`), así que al cambiar de día deja de mostrarse sin tarea programada; el producto debe ser activo y de la sede (otra sede: 404; inactivo: 422 `PRODUCTO_INACTIVO`); si luego se agota se muestra con «Agotado» y si se desactiva ya no se destaca; el SUPER_ADMIN debe indicar `sede_id`. **HU-15:** `PUT` y `DELETE /api/favoritos/{id}` idempotentes (el botón alterna entre ambos), `GET /api/favoritos?sede_id=` filtra por la sede activa; solo CLIENTE con sesión (el invitado no ve el corazón); la carta cacheada NO incluye favoritos. **HU-16 (RN-14):** solo califica un CLIENTE con un pedido ENTREGADO suyo que contenga el producto y cuyo pago NO esté REEMBOLSADO; una calificación por usuario y producto (la nueva actualiza la anterior, aun con peticiones simultáneas); estrellas de 1 a 5 (422 `ESTRELLAS_INVALIDAS`); sin compra: 403 `CALIFICACION_NO_PERMITIDA`; un pedido EN_MESA no puede ligarse a un cliente registrado (se crea sin `usuario_id`), así que queda excluido de forma natural; el promedio (1 decimal, la mitad hacia arriba) y el total salen de un GROUP BY al armar la carta, que se invalida al calificar; si el pedido se reembolsa DESPUÉS de calificar, la calificación se conserva (pero ya no se puede cambiar). **HU-17:** CA2 cumplido (con 360 px y «reducir movimiento» la carta carga sin errores y es usable); CA1 cumplido **en el encabezado de la carta** (dos capas GSAP con scrub); sin imágenes de sección porque las categorías no tienen imagen. Pendiente de la Fase 4 (pulido visual): un efecto adicional sobre las imágenes de producto o de categoría.

---

### Precisión posterior al Paso 27 — HU-13

`MAS_VENDIDO` sustituye su semántica manual temporal. Es un distintivo virtual y exclusivo del cálculo D1: por sede, toma los últimos 30 días inclusivos con reloj de Lima, cuenta unidades de pagos confirmados no reembolsados ni «por devolver» y pedidos no cancelados, y marca solo el producto activo top 1. Los empates se resuelven por menor `producto_id`; sin ventas válidas no se marca ninguno y un producto agotado puede conservarlo. Las filas manuales históricas se ignoran al responder. `PUT /api/platillos/{id}/etiquetas` conserva solo `NUEVO` y `PICANTE`; `MAS_VENDIDO` responde 422 `ETIQUETA_CALCULADA`. El ranking se guarda en Redis por sede y fecha de corte durante cinco minutos y se recalcula si Redis no está disponible.

## Épica E2 — Pedidos

### HU-18 · Armar mi carrito
**Como** cliente **quiero** agregar, quitar y cambiar cantidades en mi carrito **para** preparar mi pedido.
Prioridad: MVP · Puntos: 3 · Trazabilidad: RF-PED-01, RN-02, RN-07
- **CA1** Dado un producto disponible, cuando lo agrego, entonces aparece en el carrito con su precio y el subtotal se actualiza.
- **CA2** Dado que cambio la cantidad a 0, entonces el producto se quita.
- **CA3** Dado que un producto del carrito se agota antes de confirmar, entonces se me avisa y no puedo confirmar hasta quitarlo.
- **CA4** Puedo agregar una nota por producto (ej. "sin ají").

### HU-19 · Confirmar mi pedido
**Como** cliente **quiero** elegir delivery o recojo y confirmar **para** que el restaurante reciba mi pedido.
Prioridad: MVP · Puntos: 5 · Trazabilidad: RF-PED-02, RF-PED-03, RN-03, RN-04
- **CA1** Dado que elijo delivery, entonces debo indicar dirección y se suma el costo de delivery al total.
- **CA2** Dado que elijo recojo, entonces no se pide dirección ni se cobra delivery.
- **CA3** Dado que confirmo, entonces el pedido se crea en estado Recibido con pago Pendiente, con los precios del momento, y paso a la pantalla de pago.
- **CA4** Dado que no pago en 30 minutos, entonces el pedido se cancela automáticamente.
- **CA5** El carrito incorpora los datos de delivery o recojo y de contacto; el primer pedido de invitado recorre sede, carta, carrito con datos, confirmación y pago (cinco pantallas). `/checkout` redirige a `/carrito`.

### HU-20 · Seguir mi pedido en tiempo real
**Como** cliente **quiero** ver el estado de mi pedido y el tiempo estimado **para** saber cuándo estará listo.
Prioridad: MVP · Puntos: 5 · Trazabilidad: RF-PED-04, RF-PED-05, RF-PED-06, RF-NOT-02, RNF-03
- **CA1** Dado que la cocina cambia el estado, entonces lo veo actualizado en 2 s o menos sin recargar la página.
- **CA2** Dado mi pedido confirmado, entonces veo un tiempo estimado calculado según los pedidos en cola y la modalidad.
- **CA3** Dado que soy invitado, entonces puedo seguir solo mi pedido con su código y token de seguimiento; sin token válido el sistema no revela si el pedido existe.
- **CA4** Los estados solo avanzan en orden: Recibido → En preparación → Listo → Entregado.

### HU-21 · Gestionar los pedidos de mi sede
**Como** Administrador de Sede **quiero** ver y filtrar los pedidos de mi sede **para** controlar la operación.
Prioridad: MVP · Puntos: 3 · Trazabilidad: RF-PED-07, RF-AUT-05
- **CA1** Dado que abro el panel, entonces veo los pedidos de mi sede filtrables por estado, estado de pago y fecha.
- **CA2** Dado que abro un pedido, entonces veo su detalle, cliente, modalidad, pago e historial de estados.
- **CA3** Nunca veo pedidos de otra sede.

### HU-22 · Ver mi historial de pedidos
**Como** cliente registrado **quiero** ver mis pedidos anteriores **para** recordar qué pedí y cuánto pagué.
Prioridad: INC · Puntos: 2 · Trazabilidad: RF-PED-08
- **CA1** Dado que tengo pedidos, entonces los veo ordenados del más reciente al más antiguo, con fecha, sede, total y estado.
- **CA2** Dado que abro `/mi-cuenta`, entonces veo mis datos de perfil y mi historial paginado mediante `GET /api/pedidos/mis-pedidos`, con enlace al seguimiento de cada pedido.
- **CA3** Dado que no tengo pedidos, entonces veo un estado vacío en español; nunca veo pedidos ni tokens de seguimiento de otro cliente.

### HU-23 · Repetir un pedido
**Como** cliente registrado **quiero** repetir un pedido anterior con un clic **para** no volver a armarlo.
Prioridad: INC · Puntos: 3 · Trazabilidad: RF-PED-09
- **CA1** Dado un pedido anterior propio **en cualquier estado** (incluido Cancelado), cuando elijo "Repetir pedido" en `/mi-cuenta`, entonces sus productos pasan al carrito con los **precios actuales**, con la cantidad y la nota originales (la cantidad nunca se limita ni se modifica) y su imagen actual (`imagen_url`, puede ser nula: el carrito usa su icono de reemplazo), y se reemplaza el carrito sin mezclarlo. No se copian la modalidad, la dirección ni el cupón. Los pedidos en mesa no se pueden repetir.
- **CA2** Dado que algún producto ya no está disponible, entonces se agrega el resto y se avisa, una sola vez en `/carrito`, cuáles no se agregaron y por qué. Los motivos (`NO_EXISTE`, `OTRA_SEDE`, `DESACTIVADO`, `AGOTADO`; si se cumplen varios, gana el primero de esa lista) se muestran en español; un motivo desconocido muestra un texto genérico. Si ninguno está disponible, se informa y no cambia ni el carrito ni la sede.
- **CA3** Dado que el pedido era de otra sede, entonces se me pide confirmar el cambio de sede antes de cargar nada; si el carrito tiene productos, una sola confirmación cubre el cambio de sede y el reemplazo. Con la misma sede y el carrito vacío no se pide confirmación.
- **CA4** Dado que el precio de un producto cambió desde el pedido original, entonces el aviso en `/carrito` muestra "antes → ahora".
- **CA5** Dado un pedido inexistente, de otro cliente o en mesa, entonces la API responde 404 idéntico (no revela cuál). Dado que la sede del pedido está desactivada, responde 409 con código `SEDE_INACTIVA` y el mensaje "Esa sede ya no está disponible"; no se ofrece otra sede. Solo el rol CLIENTE puede repetir (los demás reciben 403; sin sesión, 401).

### HU-24 · Cancelar mi pedido
**Como** cliente **quiero** cancelar mi pedido mientras no se empiece a preparar **para** corregir un error.
Prioridad: INC · Puntos: 3 · Trazabilidad: RF-PED-10, RN-05
- **CA1** Dado un pedido en estado Recibido, cuando lo cancelo, entonces pasa a Cancelado y se avisa a la cocina y al administrador.
- **CA2** Dado que ya estaba pagado, entonces se genera el reembolso automáticamente.
- **CA3** Dado un pedido En preparación o posterior, entonces la opción de cancelar no está disponible.

> **Implementada (Paso 21).** `POST /api/pedidos/{id}/cancelar-cliente` (CLIENTE dueño o invitado con `X-Seguimiento-Token`; pedido ajeno o inexistente: 404 uniforme; solo RECIBIDO y no EN_MESA, con el mismo mensaje y 422 de la cancelación existente), con botón «Cancelar pedido» en el seguimiento y en Mi cuenta. **Corrección de una divergencia spec/código:** antes figuraba «Implementado» pero no existía endpoint de cliente (la ruta `POST /api/pedidos/{id}/cancelar` es solo del Mozo para pedidos EN_MESA). **CA1:** la cancelación devuelve el cupón, revierte el stock y avisa a cocina y administrador por el evento `pedido_estado_cambiado`. **CA2:** si el pedido tiene un pago ONLINE confirmado, el reembolso es **automático y sincrónico**: primero se reembolsa y solo si la pasarela acepta se cancela (en la misma transacción); si la pasarela falla responde 502 `ERROR_PASARELA` y el pedido NO se cancela; si el método de pago no admite reembolso automático responde 422 `METODO_NO_REEMBOLSABLE` («Este método de pago no permite reembolso automático. Contacta al restaurante.») y el pedido NO se cancela. **CA3:** el cliente solo puede cancelar en RECIBIDO; el administrador puede reembolsar y cancelar también desde EN_PREPARACION o LISTO por la excepción de HU-30.

> **Mini paso V18.** Al cancelar un pedido con un **pago PENDIENTE** (por expiración a los 30 min, por el cliente o por el personal) se pide a Mercado Pago que anule ese pago, después del commit de la cancelación y sin bloqueos; un fallo no impide cancelar y un 400 con código 2018 (el pago ya no era anulable) se registra sin error. Verificado en el sandbox con tarjeta «en proceso» (200); con PagoEfectivo **no verificado** (el sandbox no deja crear pagos de ese método).


### HU-25 · Alerta de pedido demorado
**Como** Administrador de Sede **quiero** una alerta cuando un pedido lleva mucho tiempo sin cambiar de estado **para** intervenir a tiempo.
Prioridad: INC · Puntos: 2 · Trazabilidad: RF-PED-11, RF-NOT-05
- **CA1** Dado un pedido pagado sin cambio de estado por más del tiempo configurado (15 min por defecto), entonces recibo una alerta en mi panel.
- **CA2** La alerta se emite una sola vez por pedido y estado.

---

## Épica E3 — Pagos

### HU-26 · Pagar mi pedido en línea
**Como** cliente **quiero** iniciar pagos en línea con Yape o tarjeta **para** completar mi compra.

Los tickets vigentes de PagoEfectivo ya emitidos conservan la consulta y conciliación.
Prioridad: MVP · Puntos: 8 · Trazabilidad: RF-PAG-01, RNF-09
- **CA1** Dado un pedido pendiente de pago, cuando abro el pago, entonces veo los métodos de Mercado Pago con el monto exacto del pedido.
- **CA2** Dado que pago con éxito, entonces veo la confirmación y mi pedido pasa a la cocina.
- **CA3** Dado que el pago falla, entonces veo el motivo y puedo intentar de nuevo sin rehacer el pedido.
- **CA4** El sistema nunca guarda datos de mi tarjeta.

#### Presentación del pago en línea (HU-26)

- La pantalla conserva la navegación pública, reutiliza la portada original de la sede con la capa oscura y presenta el pago en un panel crema centrado.
- Tarjeta y Yape ocupan columnas de igual ancho cuando hay espacio. La vista usa las marcas habilitadas, los recursos gráficos de Mercado Pago y un resumen visual del pedido, con adaptación a pantallas estrechas.
- Los estados de carga, error, reintento y los datos de prueba conservan sus acciones y condiciones. El formulario de tarjeta de Mercado Pago conserva sus propios campos, los eventos y la configuración del SDK.

### HU-27 · Solo pedidos pagados llegan a cocina
**Como** Administrador de Sede **quiero** que la cocina reciba únicamente pedidos con pago confirmado **para** no preparar comida que no se cobró.
Prioridad: MVP · Puntos: 5 · Trazabilidad: RF-PAG-02, RF-PAG-03, RNF-10
- **CA1** Dado que Mercado Pago confirma el pago mediante notificación (webhook), entonces el pago pasa a Confirmado y el pedido aparece en el KDS.
- **CA2** Dado que la misma notificación llega dos veces, entonces el pago se registra una sola vez.
- **CA3** Dada una notificación no auténtica, entonces se rechaza y no cambia nada.
- **CA4** Dado un pedido con pago Pendiente o Fallido, entonces no aparece en el KDS.
- **CA5** Dado un pedido en mesa, entonces aparece en el KDS sin pago previo (excepción a RN-03, ver HU-54).

### HU-28 · Recuperar pagos cuyo aviso no llegó
**Como** cliente **quiero** que mi pago se confirme aunque falle el aviso de Mercado Pago **para** no quedarme cobrado y sin pedido.
Prioridad: INC · Puntos: 3 · Trazabilidad: RF-PAG-04, RNF-10
- **CA1** Dado un pago pendiente sin notificación tras el tiempo configurado, entonces el sistema consulta a Mercado Pago y actualiza el estado.
- **CA2** Dado que Mercado Pago indica éxito, entonces el pedido sigue el mismo flujo que con la notificación, sin duplicarse.

### HU-29 · Recibir mi comprobante digital
**Como** cliente **quiero** un comprobante de mi pago **para** tener constancia de la compra.
Prioridad: INC · Puntos: 3 · Trazabilidad: RF-PAG-05, RF-NOT-03
- **CA1** Dado un pago confirmado, entonces puedo ver y descargar el comprobante con número, fecha, sede, detalle y total.
- **CA2** Dado que di un correo, entonces el comprobante también me llega por correo.

> **Implementada (Paso 19).** Precisiones: (1) es una **constancia interna de pago** de Raíz Andina, no un comprobante electrónico SUNAT, y el documento lo dice con una leyenda; (2) número `RA-AAAA-NNNNNNNN` (año de la confirmación en hora de Lima e id del pago a 8 dígitos); (3) **solo pagos en línea** (canal ONLINE): un pedido EN_MESA o un pago presencial no tiene comprobante (404 uniforme); (4) lo ven el dueño (JWT), el invitado con su token de seguimiento y el staff de la sede (Administrador de Sede de su sede y Super Admin; COCINA no); (5) **el correo se envía al cliente registrado con correo y también al invitado, al correo que dio al comprar** (`pedidos.invitado_email`, obligatorio), con el PDF adjunto; (6) los pagos confirmados antes del Paso 19 reciben su número al pedir el comprobante; no se les envía correo retroactivo; (7) un pago `REEMBOLSADO` sigue siendo visible con el sello y la fecha (el flujo de reembolso es la HU-30). Sin SMTP real hasta la Fase 4: en desarrollo el correo se guarda como `.eml`.

### HU-30 · Emitir un reembolso
**Como** Administrador de Sede **quiero** reembolsar un pago desde mi panel **para** resolver cancelaciones o reclamos.
Prioridad: INC · Puntos: 5 · Trazabilidad: RF-PAG-06, RN-05, RN-08, RN-16
- **CA1** Dado un pago confirmado de mi sede, cuando lo reembolso, entonces se procesa en Mercado Pago y el pago pasa a Reembolsado.
- **CA2** Dado que el pedido había generado puntos, entonces esos puntos se revierten.
- **CA3** El reembolso queda en la auditoría con mi usuario.

> **Implementada (Paso 21).** `POST /api/admin/pagos/{id}/reembolso` (cuerpo opcional `{"motivo"}` de hasta 200 caracteres; ADMIN_SEDE solo de su sede —pago de otra sede: 404 uniforme—, SUPER_ADMIN de cualquiera, COCINA/MOZO/CLIENTE 403, sin token 401) y botón «Reembolsar» en el detalle del pedido del panel. Precisiones: (1) reembolso **total** y solo de pagos **ONLINE con tarjeta o Yape** (verificados en el sandbox de Mercado Pago); PagoEfectivo no pudo probarse y, como todo lo demás, responde 422 `METODO_NO_REEMBOLSABLE`; los pagos presenciales y los pedidos EN_MESA no se reembolsan; (2) es una **excepción explícita por reclamo** a RN-05, HU-24 CA3 y RN-06: el pedido RECIBIDO, EN_PREPARACION o LISTO pasa a CANCELADO (el cupón se devuelve; el stock solo se revierte desde RECIBIDO); un pedido ENTREGADO **no cambia de estado** ni devuelve el cupón (solo el pago pasa a Reembolsado), y uno ya CANCELADO con pago confirmado reembolsa solo el pago; `pedidos.estado_pago` pasa a REEMBOLSADO; (3) **CA2:** los puntos se revierten una sola vez si ya estaban acreditados y es un no-op si no; (4) **CA3:** la auditoría usa la entidad `pagos` y la acción `REEMBOLSAR`, con el motivo, el estado previo del pedido y el id del reembolso enmascarado a los últimos 4 caracteres; (5) errores `{error, codigo}`: `METODO_NO_REEMBOLSABLE` 422, `YA_REEMBOLSADO` 409, `PAGO_NO_CONFIRMADO` 409, `REEMBOLSO_RECHAZADO` 422, `ERROR_PASARELA` 502 (sin cambios y reintentable). El correo de reembolso se encola en RQ tras `pago_reembolsado` ([suscriptor](../../backend/app/modules/pagos/comprobante_bootstrap.py) y [pruebas](../../backend/tests/integration/test_comprobante.py)). Pendientes: reembolso parcial, reembolso de pagos presenciales y reconciliación de reembolsos hechos fuera del sistema.

> **Mini paso V18 (pago tardío y cancelación de un pedido pagado).** (1) **Pago tardío:** si Mercado Pago aprueba un pago DESPUÉS de que su pedido se canceló, el pago queda CONFIRMADO (el dinero entró) pero el pedido **no revive**: no se descuenta stock, no se publica `pago_confirmado` (ni cocina ni correo) y se publica `pago_tardio_detectado`; tras el commit —dentro del request del webhook, hasta ~13 s por los tiempos de espera de la pasarela— se reembolsa automáticamente (origen `pago_tardio`). Si la pasarela falla, el pago queda «CONFIRMADO sobre pedido CANCELADO» y un job cada 2 min lo reintenta hasta `REEMBOLSO_REINTENTOS_MAX` (5), con un máximo de 20 pagos por ciclo; al agotar el tope —o de inmediato si el método no admite reembolso automático (PagoEfectivo) o Mercado Pago rechaza el reembolso— queda **«por devolver»** con UNA sola alerta al administrador de la sede (`pago_por_devolver`). (2) **Devolución manual:** `POST /api/admin/pagos/{id}/devolucion-manual` (motivo obligatorio de hasta 200 caracteres; ADMIN_SEDE de la sede —otra sede: 404—, SUPER_ADMIN; COCINA/MOZO/CLIENTE 403; sin token 401) para un pago ONLINE CONFIRMADO cuyo pedido está CANCELADO: pago REEMBOLSADO con `mp_refund_id` nulo, `reembolsado_por` y auditoría con el motivo; no llama a la pasarela ni publica `pago_reembolsado`. (3) **Cancelación por el personal:** `PATCH /api/pedidos/{id}/estado` a CANCELADO sobre un pedido con pago ONLINE confirmado reembolsa y cancela de forma atómica (solo ADMIN_SEDE de su sede y SUPER_ADMIN; **COCINA recibe 403** `PEDIDO_PAGADO_SOLO_ADMIN`); con un método no reembolsable responde 422 `METODO_NO_REEMBOLSABLE` y el pedido queda intacto; sin pago confirmado se comporta como siempre. (4) **Lo que ven las personas:** el cliente ve en el seguimiento «Tu pedido venció, pero recibimos tu pago. Ya lo estamos devolviendo» / «se devolvió» / «Contacta al restaurante…»; el comprobante muestra «Pedido cancelado, pago pendiente de devolución» mientras no se devuelva (y el sello REEMBOLSADO después); el administrador tiene el filtro «Pagados y cancelados», el botón «Marcar devolución manual» y una alerta en vivo. Pendientes: correo, reembolso parcial y `date_of_expiration` de PagoEfectivo (Fase 4).

> **Mini paso V18c (la devolución manual también cancela el pedido activo; HU-24, HU-30, RF-PAG-06).** Un pedido pagado con un método no reembolsable (PagoEfectivo) ya no queda atascado: el administrador (ADMIN_SEDE de la sede o SUPER_ADMIN) registra la devolución manual desde el detalle del pedido —motivo obligatorio y casilla «Ya devolví el dinero al cliente»— también cuando el pedido está **RECIBIDO, EN_PREPARACION o LISTO**: el pedido se cancela (sale de cocina, el cliente ve «el restaurante te devolvió el dinero», el cupón vuelve y el stock se revierte solo desde RECIBIDO) y el pago queda REEMBOLSADO sin llamar a la pasarela. Si el pedido ya fue **ENTREGADO**, no cambia de estado: solo el pago, y los puntos de fidelización se revierten una vez. Tarjeta y Yape siguen por «Reembolsar» (422 `REEMBOLSO_AUTOMATICO_DISPONIBLE` si se intenta la vía manual sobre un pedido activo o entregado). La cancelación del cliente y el `PATCH` con PagoEfectivo siguen dando 422 con «Contacta al restaurante».

---

## Épica E4 — Panel de Cocina (KDS)

### HU-31 · Ver los pedidos en el tablero
**Como** Personal de Cocina **quiero** ver los pedidos pagados en columnas por estado **para** organizar la preparación sin papel.
Prioridad: MVP · Puntos: 5 · Trazabilidad: RF-KDS-01, RF-KDS-02, RF-KDS-04, RF-KDS-05, RF-NOT-01
- **CA1** Dado que abro el KDS, entonces veo las columnas Recibido, En preparación y Listo con los pedidos de mi sede.
- **CA2** Cada tarjeta muestra número, productos, cantidades, notas, modalidad y tiempo transcurrido.
- **CA3** Los pedidos en línea (delivery y recojo) se ordenan por hora de pago, el más antiguo primero.
- **CA4** Dado que llega un pedido pagado, entonces aparece en el tablero sin recargar, con un aviso sonoro.
- **CA5** No veo precios, pagos ni datos de otras sedes.
- **CA6** Dado un pedido EN_MESA, entonces la tarjeta muestra "Mesa N" en lugar de Delivery/Recojo.
- **CA7** Los pedidos se ordenan por hora de entrada a cocina, el más antiguo primero: la hora de pago confirmado para los pedidos en línea y la hora de envío a cocina para los pedidos en mesa.

### HU-32 · Avanzar el estado de un pedido
**Como** Personal de Cocina **quiero** mover un pedido con un toque **para** informar el avance.
Prioridad: MVP · Puntos: 3 · Trazabilidad: RF-KDS-03, RN-06
- **CA1** Dado un pedido en Recibido, cuando lo toco, entonces pasa a En preparación; luego a Listo.
- **CA2** No puedo retroceder un estado.
- **CA3** Cada cambio se refleja en el cliente y en el panel del administrador en 2 s o menos.

### HU-33 · Registrar la entrega
**Como** Administrador de Sede **quiero** marcar un pedido Listo como Entregado **para** cerrar el ciclo del pedido.
Prioridad: MVP · Puntos: 2 · Trazabilidad: RF-KDS-06
- **CA1** Dado un pedido en Listo, cuando lo marco, entonces pasa a Entregado y se registra la hora.
- **CA2** Dado un pedido en otro estado, entonces no puedo marcarlo como Entregado.
- **CA3** Dado un pedido en mesa, entonces lo marca Entregado el Mozo (ver HU-55); yo puedo hacerlo como respaldo cuando no hay mozo.

---

## Épica E5 — Notificaciones en tiempo real

### HU-34 · Avisos solo para quien corresponde
**Como** usuario **quiero** recibir solo las notificaciones de mi sede o de mis propios pedidos **para** no ver información ajena.
Prioridad: MVP · Puntos: 3 · Trazabilidad: RF-NOT-06, RF-AUT-05
- **CA1** Dado que soy cocina o administrador de una sede, entonces solo recibo eventos de esa sede.
- **CA2** Dado que soy cliente, entonces solo recibo eventos de mis pedidos y reservas.
- **CA3** Dado que pierdo la conexión, cuando se restablece, entonces la pantalla se actualiza con el estado real.
- **CA4** Dado que soy invitado, entonces el servidor solo me une a la sala del pedido cuyo código y token de seguimiento presenté durante el *handshake*.

### HU-35 · Alertas operativas
**Como** Administrador de Sede **quiero** recibir alertas de stock bajo y pedidos demorados **para** reaccionar a tiempo.
Prioridad: INC · Puntos: 2 · Trazabilidad: RF-NOT-05
- **CA1** Dado que ocurre una alerta, entonces aparece en mi panel en tiempo real y queda en una lista de alertas del día.

---

## Épica E6 — Reservas de Mesas

### HU-36 · Reservar una mesa
**Como** cliente —registrado o invitado— **quiero** ver la disponibilidad y reservar **para** asegurar mi mesa.
Prioridad: INC · Puntos: 8 · Trazabilidad: RF-RES-01, RF-RES-02, RF-RES-03, RN-11, RN-12
- **CA1** Dado que elijo sede, fecha, hora y número de personas, entonces veo en tiempo real si hay disponibilidad.
- **CA2** Dado que hay disponibilidad, cuando reservo, entonces se me asigna automáticamente la mesa más pequeña que alcance y la reserva queda confirmada.
- **CA3** Dos clientes no pueden obtener la misma mesa en horarios que se cruzan.
- **CA4** Solo puedo reservar dentro del horario de la sede (`sedes.hora_apertura` y `hora_cierre`) y con al menos 1 hora de anticipación (`reserva_anticipacion_min`); si no, recibo un mensaje claro en el campo hora.
- **CA5** Si reservo como invitado, recibo un código y un token de seguimiento una sola vez; el navegador lo conserva para consultar o cancelar mi reserva. Si reservo con mi cuenta, la veo en "Mis reservas" y no necesito token.
- **CA6** Límite conocido: el token del invitado vive solo en el almacenamiento local de su navegador. Si el invitado cambia de dispositivo o borra los datos del navegador, **pierde el acceso a esa reserva** aunque conserve el código (las reservas nuevas no se consultan ni se cancelan solo con el código); para cancelarla debería comunicarse con la sede. Mientras no exista un canal de recuperación (correo o SMS), esta limitación se acepta.

### HU-37 · Cancelar mi reserva
**Como** cliente —registrado o invitado— **quiero** cancelar mi reserva **para** liberar la mesa si no podré ir.
Prioridad: INC · Puntos: 2 · Trazabilidad: RF-RES-06, RF-NOT-04
- **CA1** Dada una reserva confirmada cuya hora no ha llegado, cuando la cancelo, entonces pasa a Cancelada y la mesa queda libre.
- **CA2** Solo el dueño puede cancelarla: el registrado con su sesión y el invitado con su código y su token. Cualquier otra persona recibe un 404 idéntico al de un código inexistente.
- **CA3** Las reservas anteriores a este cambio (sin token) se siguen cancelando con su código.

#### Presentación de «Consulta tu reserva» (HU-36 CA5, HU-37)

- Las rutas `/reservas/codigo` y `/reservas/codigo/:codigo` presentan la misma barra pública, el fondo de la sede y la capa oscura de Reservas. La sección Reservas permanece resaltada en la navegación.
- La consulta muestra el buscador, el código, el estado, los datos disponibles y las acciones en un panel adaptable. Los datos se organizan en columnas cuando hay espacio y se redistribuyen en pantallas estrechas. Si la llegada ya figura registrada, la vista muestra el aviso correspondiente.
- Se conservan la consulta con sesión o token del invitado, la actualización en vivo, la copia de código y la cancelación con confirmación. Los estados de carga, código inválido y reserva no encontrada conservan su información y navegación.

#### Presentación de la confirmación inmediata (HU-36 CA5)

- Al finalizar una reserva, la confirmación reutiliza la portada, la capa oscura y el panel ancho de la consulta. El código, el resumen de la mesa y los botones se acomodan según el ancho de pantalla.
- Se conservan el mensaje de confirmación, el acceso mediante código, el aviso para invitados o clientes registrados y las acciones de copiar, consultar o cancelar, volver a la carta y hacer otra reserva.

### HU-38 · Entrar a la lista de espera
**Como** cliente —registrado o invitado— **quiero** anotarme en lista de espera cuando no hay mesa **para** enterarme si se libera una.
Prioridad: INC · Puntos: 3 · Trazabilidad: RF-RES-05, RF-NOT-04
- **CA1** Dado que no hay disponibilidad, entonces puedo inscribirme —registrado (JWT) o invitado (nombre, contacto y un token que se entrega una sola vez)— para esa sede, fecha, hora, número de personas y tipo de ocasión (`POST /api/reservas/lista-espera`). Si sí hay mesa libre responde 409 `HAY_DISPONIBILIDAD`; si ninguna mesa activa de la sede alcanza, 422 `SIN_MESA_ADECUADA`; sede desactivada, 409 `SEDE_INACTIVA`; fuera del horario de la sede o sin la anticipación mínima, los mismos errores y textos que reservar (`FUERA_DE_HORARIO`, `ANTICIPACION_INSUFICIENTE`).
- **CA2** Dado que se libera una mesa adecuada, entonces se avisa **en orden de llegada** (FIFO por creación y, si empatan, por id) a tantas personas como mesas libres haya en su franja y nunca más: la entrada pasa a `NOTIFICADO` y recibe `lista_espera_actualizada` en tiempo real (el registrado, con su JWT; el invitado, con el token de su entrada). Sin correo ni SMS, un invitado que cierra la página se entera al volver con su token.
- **CA3** Dado que fui avisado, entonces tengo una ventana (`lista_espera_ventana_min`, 15 min por defecto) para reservar. **No se retiene la mesa**: si otra persona reserva antes, el 409 normal de reservar lo resuelve. Si la ventana vence sin reservar, la entrada pasa a `EXPIRADA` y se avisa a la siguiente. Si reservo (misma identidad, sede y fecha, franja solapada), pasa a `CONVERTIDA` en la misma transacción.
- **CA4** Dado el invariante por franja, entonces solo compiten entradas cuyos intervalos `[hora, hora + bloqueo_reserva_horas)` se solapan: una avisada para las 13:00 no bloquea el aviso de otra para las 20:00, pero sí el de otra para las 13:30.
- **CA5** Dado que quiero salir, entonces `POST /api/reservas/lista-espera/{id}/cancelar` la pasa a `CANCELADA` (solo desde `ESPERANDO` o `NOTIFICADO`). Una entrada ajena, inexistente o con token incorrecto responde el mismo 404. Puedo ver mi estado y mi posición (`GET /api/reservas/lista-espera/{id}`) y, si soy cliente registrado, mis entradas activas (`/mias`).
- **CA6** Dados los límites, entonces no puedo repetir la misma entrada (409 `LISTA_ESPERA_DUPLICADA`) ni superar `lista_espera_max_activas` entradas activas (3 por defecto; 409 `LIMITE_LISTA_ESPERA`), y la inscripción tiene límite de peticiones (429).
- **Limitación:** el invitado solo conserva su acceso mientras no borre los datos del navegador; sin correo no hay recuperación.
- **Estado:** implementada (Fase 3).

### HU-39 · Controlar las reservas del día
**Como** Administrador de Sede **quiero** ver las reservas de hoy y marcar llegadas **para** atender en el salón.
Prioridad: INC · Puntos: 3 · Trazabilidad: RF-RES-07, RF-RES-04, RN-20
- **CA1** Dado que abro reservas, entonces veo las del día de mi sede ordenadas por hora, con mesa y personas.
- **CA2** Puedo marcar cada reserva como Asistió o No-show. Al marcar **Asistió**, la mesa pasa a **Ocupada**.
- **CA3** Dada una reserva sin llegada tras la tolerancia (15 min por defecto), entonces se cancela sola como No-show y la mesa se libera.
- **CA4** Dada una reserva *Asistió* sin cuenta abierta, cuando pasa su hora de fin, entonces la mesa vuelve a Libre sola; también puedo liberarla manualmente (RN-20).

### HU-40 · Gestionar mesas
**Como** Administrador de Sede **quiero** registrar las mesas de mi sede con su capacidad **para** que las reservas se asignen bien.
Prioridad: INC · Puntos: 2 · Trazabilidad: RF-RES-08
- **CA1** Puedo crear, editar y desactivar mesas; el número de mesa no se repite en la sede.
- **CA2** Una mesa desactivada no se asigna a nuevas reservas.

> **Nota:** las mesas nacen con este módulo (HU-40). La atención en mesa (épica E10) las reutiliza y agrega el estado *Ocupada* y las cuentas, por lo que E10 se construye **después** de Reservas completo (núcleo e incremento): depende de marcar *Asistió* (HU-39).

---

## Épica E7 — Fidelización

### HU-41 · Acumular puntos y ver mi nivel
**Como** cliente registrado **quiero** ganar puntos por mis compras y ver mi nivel **para** obtener beneficios.
Prioridad: INC · Puntos: 5 · Trazabilidad: RF-FID-01, RF-FID-02, RF-FID-04, RN-08, RN-09
- **CA1** Dado un pedido pagado que pasa a Entregado, entonces recibo 1 punto por cada S/ 1, multiplicado según mi nivel.
- **CA2** Puedo ver mi saldo, mi nivel (Bronce/Plata/Oro) y el historial de movimientos.
- **CA3** Dado que alcanzo el umbral del siguiente nivel, entonces subo de nivel y se me notifica.
- **CA4** Dado un pedido en mesa en el que me identifiqué, entonces mis puntos se acreditan al cerrar la cuenta, no al entregar el pedido.

### HU-42 · Canjear puntos por un cupón
**Como** cliente registrado **quiero** canjear mis puntos por cupones y usarlos en un pedido **para** ahorrar.
Prioridad: INC · Puntos: 5 · Trazabilidad: RF-FID-03, RN-10
- **CA1** Dado que tengo puntos suficientes y el nivel requerido, cuando canjeo, entonces se descuentan los puntos y recibo un cupón con fecha de vencimiento.
- **CA2** Dado un cupón disponible, cuando lo aplico al pedido, entonces el descuento se refleja en el total.
- **CA3** Solo puedo usar un cupón por pedido, y un cupón usado o vencido no se acepta.

### HU-43 · Configurar el programa de fidelización
**Como** Súper Administrador **quiero** definir el catálogo de cupones y los umbrales de nivel **para** controlar el programa.
Prioridad: INC · Puntos: 3 · Trazabilidad: RF-FID-05
- **CA1** Puedo crear, editar y desactivar cupones del catálogo (puntos requeridos, descuento, vigencia, nivel mínimo).
- **CA2** Puedo cambiar los umbrales y multiplicadores de nivel.

---

## Épica E8 — Inventario

### HU-44 · Registrar insumos y recetas
**Como** Administrador de Sede **quiero** registrar mis insumos y la receta de cada plato **para** controlar el stock.
Prioridad: INC · Puntos: 5 · Trazabilidad: RF-INV-01, RF-INV-02
- **CA1** Puedo crear insumos con unidad, stock actual y stock mínimo.
- **CA2** Puedo definir la receta de un producto indicando insumos y cantidades por unidad.
- **CA3** Solo puedo usar insumos de mi propia sede en las recetas.

### HU-45 · Descuento automático de stock
**Como** Administrador de Sede **quiero** que el stock se descuente solo al venderse un plato **para** no registrar a mano cada venta.
Prioridad: INC · Puntos: 5 · Trazabilidad: RF-INV-03, RF-INV-05, RNF-10
- **CA1** Dado un pago confirmado (delivery/recojo), entonces se descuentan los insumos de la receta de cada producto por la cantidad vendida.
- **CA2** Dado que un insumo ya no alcanza para una unidad más de algún producto, entonces ese producto se marca agotado automáticamente.
- **CA3** Un mismo pedido nunca descuenta stock dos veces.
- **CA4** Dado que el pedido se reembolsa, entonces el stock se revierte.
- **CA5** Dado un pedido en mesa, entonces el descuento ocurre al enviarlo a cocina (aparece en el KDS), no al pagar (ver HU-55 y RN-19).

### HU-46 · Alerta de stock mínimo
**Como** Administrador de Sede **quiero** una alerta cuando un insumo baje de su mínimo **para** reponer a tiempo.
Prioridad: INC · Puntos: 2 · Trazabilidad: RF-INV-04
- **CA1** Dado que un insumo queda por debajo de su stock mínimo, entonces recibo una alerta en tiempo real.

### HU-47 · Reponer stock y ver movimientos
**Como** Administrador de Sede **quiero** registrar reposiciones y ver el historial de movimientos **para** saber qué entró y qué salió.
Prioridad: INC · Puntos: 3 · Trazabilidad: RF-INV-06, RF-INV-07
- **CA1** Dado que registro una reposición, entonces el stock aumenta y queda el movimiento con mi usuario y fecha.
- **CA2** Dado que un producto estaba agotado automáticamente, cuando la reposición cubre su receta, entonces vuelve a estar disponible.
- **CA3** Puedo filtrar el historial por insumo, tipo y fecha.

---

## Épica E9 — Administración Multisede

### HU-48 · Gestionar sedes
**Como** Súper Administrador **quiero** registrar y editar las sedes **para** mantener sus datos y horarios al día.
Prioridad: MVP · Puntos: 2 · Trazabilidad: RF-ADM-01
- **CA1** Puedo crear y editar sedes con nombre, dirección, teléfono y horario.
- **CA2** Dado que desactivo una sede, entonces deja de aparecer al seleccionar sede y no acepta pedidos ni reservas.
  *Evidencia (pedidos):* `POST /api/pedidos` responde 409 `SEDE_INACTIVA` ("Esa sede ya no está disponible.") para invitado y cliente, antes de validar productos y sin dejar filas; `GET /api/pedidos/{id}/repetir` da el mismo 409; el carrito muestra el aviso y "Elegir otra sede" sin vaciarse. Código: `pedidos/domain/sede.py`, `pedidos/application/service.py`; pruebas `test_sede_activa_pedidos.py`, `test_pedido_sede_inactiva.py`, E2E `fase3-sede-inactiva-checkout`. Un pedido pendiente ya creado puede seguir pagándose.
  *Evidencia (reservas):* `crear_reserva` rechaza la sede desactivada con 404 "Sede no disponible." (`reservas/application/service.py`); el código difiere del de pedidos (ver notas §15.3).
- **CA3** Dado el listado de sedes, cuando busco por nombre o dirección o elijo un estado, entonces veo las sedes que coinciden y puedo consultar su dirección, horario, teléfono y estado desde «Ver detalles».

### HU-49 · Ver el dashboard de ventas
**Como** Administrador de Sede o Súper Administrador **quiero** un dashboard con gráficos **para** entender cómo van las ventas.
Prioridad: INC · Puntos: 5 · Trazabilidad: RF-ADM-02
- **CA1** Veo ventas por día, por producto y por método de pago en un rango de fechas.
- **CA2** El Administrador de Sede ve solo su sede; el Súper Administrador ve cada sede y el total.

### HU-50 · Reportes consolidados y exportación
**Como** Súper Administrador **quiero** reportes de las 3 sedes exportables a PDF y Excel **para** analizarlos y presentarlos.
Prioridad: INC · Puntos: 5 · Trazabilidad: RF-ADM-03, RF-ADM-04
- **CA1** Dado un rango de fechas, entonces obtengo un reporte comparativo de las 3 sedes.
- **CA2** Puedo exportarlo a PDF o Excel; el Administrador de Sede puede exportar los de su sede.
- **CA3** Dado un reporte pesado, entonces se genera en segundo plano y se me avisa cuando está listo.

### HU-51 · Consultar la auditoría
**Como** Súper Administrador **quiero** ver quién hizo qué cambio y cuándo **para** tener control y trazabilidad.
Prioridad: INC · Puntos: 3 · Trazabilidad: RF-ADM-05, RN-16
- **CA1** Veo cada registro con usuario, sede, acción, entidad, fecha y los datos antes/después.
- **CA2** Puedo filtrar por usuario, sede, entidad y fecha.
- **CA3** Nadie puede editar ni borrar registros de auditoría.

### HU-52 · Configurar parámetros del sistema
**Como** Súper Administrador **quiero** ajustar tiempos, tolerancias, puntos y costo de delivery **para** adaptar el sistema sin tocar código.
Prioridad: INC · Puntos: 2 · Trazabilidad: RF-ADM-06
- **CA1** Puedo cambiar cada parámetro global o por sede.
- **CA2** El cambio se aplica en las siguientes operaciones sin reiniciar el sistema.

---

## Épica E10 — Atención en Mesa

> Operación de salón con el rol **Mozo (A5)**. Todo INC. Reutiliza las mesas creadas en Reservas (HU-40), por lo que se construye **después** de Reservas completo (núcleo e incremento), pues depende de marcar *Asistió* (HU-39).

### HU-53 · Ver las mesas de mi sede
**Como** Mozo **quiero** ver el estado de las mesas de mi sede en tiempo real **para** saber cuáles atender.
Prioridad: INC · Puntos: 3 · Trazabilidad: RF-MES-01, RF-MES-12, RF-AUT-05, RN-20, RN-24
- **CA1** Dado que abro mi panel, entonces veo las mesas de mi sede con su estado: Libre, Reservada u Ocupada.
- **CA2** Dado que una mesa cambia de estado (otra toma una cuenta, llega una reserva), entonces lo veo actualizado sin recargar.
- **CA3** Nunca veo mesas, cuentas ni pedidos de otra sede, ni accedo a reportes ni inventario.
- **CA4** Dada una mesa Ocupada sin cuenta abierta (reserva *Asistió* que no abrió cuenta), cuando la libero, entonces vuelve a Libre; si tiene una cuenta abierta, el sistema no me deja liberarla.
- **CA5** Dado que tengo cuentas abiertas, cuando abro "Mis cuentas", entonces veo cada una con su mesa, total y el estado de sus pedidos; el Administrador de Sede ve las de toda su sede.

### HU-54 · Abrir cuenta y tomar pedido en mesa
**Como** Mozo **quiero** abrir una cuenta en una mesa y tomar sus pedidos con la carta de la sede **para** atender a los comensales.
Prioridad: INC · Puntos: 8 · Trazabilidad: RF-MES-02, RF-MES-03, RF-MES-04, RN-03, RN-17, RN-23
- **CA1** Dada una mesa Libre, cuando abro una cuenta, entonces la mesa pasa a Ocupada y queda una cuenta Abierta a mi nombre.
- **CA2** Dada una cuenta Abierta, cuando tomo un pedido con la carta de la sede, entonces se registra en modalidad **en mesa**, ligado a esa cuenta, con los precios del momento.
- **CA3** Una cuenta puede acumular varios pedidos de la misma mesa; el total de la cuenta es la suma de sus pedidos.
- **CA4** El pedido en mesa no exige dirección ni pago previo; se crea en estado Recibido y **no** se cancela por falta de pago (excepción a RN-03).
- **CA5** El pedido en mesa es anónimo; no acumula puntos salvo que el cliente se identifique con su cuenta.
- **CA6** Dada una mesa con una reserva confirmada dentro de los próximos 90 min, cuando abro una cuenta para un cliente sin reserva, entonces el sistema me avisa y puedo continuar si confirmo que el cliente terminará a tiempo.
- **CA7** Dada una mesa con una cuenta ya abierta, o con una reserva *Asistió* pendiente de abrir cuenta, cuando intento abrir otra cuenta, entonces el sistema lo impide; la cuenta de esa reserva se abre desde la propia reserva.

### HU-55 · Enviar a cocina, recibir el aviso y entregar
**Como** Mozo **quiero** enviar el pedido a cocina, enterarme cuando esté Listo y marcarlo Entregado **para** llevarlo a la mesa.
Prioridad: INC · Puntos: 5 · Trazabilidad: RF-MES-05, RF-MES-06, RF-MES-11, RF-KDS-06, RF-NOT-07, RF-INV-03, RN-05, RN-19
- **CA1** Dado un pedido en mesa, cuando lo envío a cocina, entonces aparece en el KDS en Recibido con su número de mesa y se descuenta el inventario en ese momento; luego solo Cocina lo mueve a En preparación y Listo.
- **CA2** Dado que cocina marca el pedido como Listo, entonces recibo un aviso en tiempo real.
- **CA3** Dado un pedido en mesa en estado Listo, cuando lo llevo, entonces lo marco Entregado (en mesa lo hace el Mozo; el Administrador de Sede puede hacerlo como respaldo si no hay mozo).
- **CA4** No puedo marcar Entregado un pedido que no esté en Listo.
- **CA5** Dado un pedido en mesa en estado Recibido, enviado o no a cocina, cuando lo cancelo, entonces pasa a Cancelado, se recalcula el total de la cuenta y, si ya se había enviado, se revierte el stock y desaparece del KDS.
- **CA6** Dado un pedido en mesa En preparación o posterior, entonces no puedo cancelarlo.

### HU-56 · Cerrar la cuenta con cobro presencial
**Como** Mozo **quiero** cerrar la cuenta registrando el pago **para** cobrar y liberar la mesa.
Prioridad: INC · Puntos: 5 · Trazabilidad: RF-MES-07, RF-PAG-07, RN-18, RN-20
- **CA1** Dada una cuenta Abierta con sus pedidos, cuando la cierro, entonces registro el pago presencial (efectivo o tarjeta) por el total de la cuenta.
- **CA2** Dado que cierro la cuenta, entonces pasa a Cerrada y la mesa vuelve a **Libre**.
- **CA3** El cobro presencial es manual: no genera webhook de Mercado Pago, pero sí queda registrado con su canal (presencial) y método.
- **CA4** No puedo cerrar una cuenta que tenga pedidos aún sin entregar (salvo que se cancelen primero).

### HU-57 · Crear cuentas de Mozo
**Como** Súper Administrador **quiero** crear, desactivar y asignar sede a las cuentas de Mozo **para** habilitar la atención en mesa por sede.
Prioridad: INC · Puntos: 2 · Trazabilidad: RF-AUT-08, RN-24
- **CA1** Dado que creo una cuenta MOZO, cuando no indico sede, entonces el sistema no la guarda (la sede es obligatoria, igual que Cocina y Admin).
- **CA2** Puede haber varias cuentas de Mozo por sede.
- **CA3** Dado que desactivo una cuenta de Mozo, cuando esa persona intenta entrar, entonces se le niega el acceso.

### HU-58 · Pedir desde la mesa por QR
**Como** cliente sentado en una mesa **quiero** pedir escaneando el QR de la mesa **para** no esperar al mozo; el mozo confirma antes de pasar a cocina.
Prioridad: INC *(2.ª etapa)* · Puntos: 5 · Trazabilidad: RF-MES-09, RN-17
- **CA1** Dado que escaneo el QR de una mesa, entonces veo la carta de esa sede y puedo armar un pedido para esa mesa.
- **CA2** Dado que envío el pedido por QR, entonces queda pendiente de confirmación del Mozo y aún no entra a cocina.
- **CA3** Dado que el Mozo confirma el pedido, entonces se agrega a la cuenta de la mesa y sigue el flujo de la modalidad en mesa.

---

## Estado de implementación (Fase 01, corte 07/11/2026)

No se elimina ni se rebaja ninguna historia. **Implementada** = existe código y pruebas; **Pendiente** = sin implementación encontrada; **Parcial** o **No verificado** según se indica. Evidencia por requisito en `requirements.md` §5.11.

| Historias | Estado | Nota |
|-----------|--------|------|
| HU-01 a 05 | Implementadas | Autenticación y cuentas del personal |
| HU-06 | Parcial | El enlace se genera; el correo va a una bandeja de desarrollo (SMTP pendiente) |
| HU-07 a 11 | Implementadas | Sede, carta, productos, foto y agotado |
| HU-12 | Implementada (Paso 26c) | Buscador y filtros en el navegador (`utils/busqueda.js`, `BarraFiltrosCarta.jsx`); pruebas `unit-busqueda-carta.spec.js`, `fase3-menu-buscador.spec.js` |
| HU-13, 14 | Implementadas (Paso 26a) | Etiquetas y plato recomendado del día (`menu/application/destacados.py`); pruebas `test_etiquetas_recomendado.py`, E2E `fase3-menu-etiquetas-recomendado` |
| HU-15, 16 | Implementadas (Paso 26b) | Favoritos y calificaciones (`menu/application/opiniones.py`); pruebas `test_favoritos_calificaciones.py`, E2E `fase3-menu-favoritos-calificaciones`, script `verificar_menu_concurrente.py` |
| HU-17 | CA2 cumplido; CA1 cumplido en el encabezado (Paso 26c) | Parallax GSAP solo en `CartaHero.jsx`; las categorías no tienen imagen, así que no hay «imágenes de sección» |
| HU-18 a 22, 24, 25 | Implementadas | Carrito, pedido, seguimiento, panel, historial, cancelación y alerta de demora |
| HU-23 | Implementada | `GET /api/pedidos/{id}/repetir`, botón en `/mi-cuenta`; pruebas `test_repetir_pedido_application.py`, `test_repetir_pedido.py`, E2E `fase3-paso18-repetir-pedido` |
| HU-26, 27, 28 | Implementadas | Pago en línea, solo pagados a cocina y conciliación |
| HU-29 | Implementada | `GET /api/pedidos/{id}/comprobante` (JSON) y `.pdf`; vista `/pedido/:codigo/comprobante`; correo por tarea RQ; pruebas `test_comprobante_dominio.py`, `test_comprobante.py`, E2E `fase3-comprobante` |
| HU-24 | Implementada | `POST /api/pedidos/{id}/cancelar-cliente`; pruebas `test_cancelacion_cliente.py`, E2E `fase3-cancelacion-cliente` |
| HU-30 | Implementada | `POST /api/admin/pagos/{id}/reembolso`; pruebas `test_reembolso.py`, `test_reembolso_dominio_y_servicio.py`, `test_reembolso_mercadopago.py`, E2E `fase3-reembolso`, script `verificar_reembolso_concurrente.py` |
| HU-31 a 33 | Implementadas | KDS y entrega |
| HU-34, 35 | Implementadas | Salas por sede y alertas operativas |
| HU-36, 37, 39, 40 | Implementadas | HU-36 y HU-37 también para el invitado (token de seguimiento) |
| HU-38 | Implementada | `modules/lista_espera/`, `/api/reservas/lista-espera`, página `/reservas/lista-espera/:id`; pruebas `test_lista_espera.py`, `test_lista_espera_socketio.py`, E2E `fase3-lista-espera`, `scripts/verificar_lista_espera_concurrente.py` |
| HU-41 a 43 | Implementadas | Fidelización |
| HU-44 a 47 | Implementadas | Inventario |
| HU-48, 51, 52 | Implementadas | Sedes, auditoría y parámetros |
| HU-49 | Parcial | El panel operativo mantiene métricas del día. La vista del Paso 27 muestra un gráfico por día, tablas por producto y método de pago, y alcance por rol y sede. Véase [reportes de ventas](../../docs/reportes-ventas.md#pantallas-accesibilidad-y-pruebas). |
| HU-50 | Implementada (Paso 27) | Rango D1, comparativo, Excel/PDF, cola RQ para más de 31 días, Redis TTL 1 h y aviso Socket.IO privado; `test_reportes_ventas.py`, `test_exportaciones_reportes_async.py`, E2E `paso27-dashboard-reportes` |
| HU-53 a 57 | Implementadas | Atención en mesa |
| HU-58 | Pendiente (fuera de alcance) | Pedido por QR, 2.ª etapa |

### Precisiones respaldadas por código

* **HU-25 CA2:** la unicidad por pedido y estado la garantiza `UNIQUE(pedido_id, estado)` en `pedido_alertas_demora`.
* **HU-33 CA3 y HU-55 CA3:** la entrega de un pedido en mesa se registra con `PATCH /api/pedidos/{id}/estado` y `ENTREGADO`; el Mozo solo puede esa transición y solo en pedidos `EN_MESA`.
* **HU-39:** *Asistió* con `POST /api/reservas/{id}/asistio`; No-show con `POST /api/reservas/{id}/no-show` o automático (60 s). No existe un estado `no_show`: la reserva pasa a `cancelada`. Los estados están en minúscula. El fin de la reserva se calcula con `reserva_duracion_min` (90 min).
* **HU-41:** los puntos se calculan sobre el total del pedido (con delivery y ya con el cupón descontado), hacia abajo; **CA4** (cliente identificado en mesa) está pendiente porque HU-58 no existe y `cuenta_cerrada` llega con `usuario_id` nulo.
* **HU-42 CA2:** el cupón se aplica con el campo opcional `cupon_codigo` de `POST /api/pedidos`, solo para clientes con sesión.
* **HU-43 CA2:** los umbrales y multiplicadores se editan en `GET/PUT /api/admin/fidelizacion/niveles` (valida Oro > Plata y multiplicadores ≥ 1).
* **HU-49:** `reservas_hoy` se filtra por sede e `ingresos_estimados` solo suma pagos confirmados (Clean 6.69).
* **HU-53 CA1:** el tablero se consulta con `GET /api/mesas/salon`.
* **HU-54 CA6 y CA7:** el 409 trae un `codigo` (`mesa_con_cuenta_abierta`, `reserva_asistio_pendiente`, `aviso_reserva_proxima`).
* **HU-55 CA5 y CA6:** cancelar un pedido en mesa fuera de `RECIBIDO` responde 422.

---

## Resumen

| Épica | Historias | MVP | INC | Puntos |
|-------|-----------|-----|-----|--------|
| E0 Autenticación y Seguridad | HU-01 a 06 | 5 | 1 | 16 |
| E1 Menú Digital | HU-07 a 17 | 5 | 6 | 27 |
| E2 Pedidos | HU-18 a 25 | 4 | 4 | 26 |
| E3 Pagos | HU-26 a 30 | 2 | 3 | 24 |
| E4 Panel de Cocina (KDS) | HU-31 a 33 | 3 | 0 | 10 |
| E5 Notificaciones | HU-34 a 35 | 1 | 1 | 5 |
| E6 Reservas de Mesas | HU-36 a 40 | 0 | 5 | 18 |
| E7 Fidelización | HU-41 a 43 | 0 | 3 | 13 |
| E8 Inventario | HU-44 a 47 | 0 | 4 | 15 |
| E9 Administración Multisede | HU-48 a 52 | 1 | 4 | 17 |
| E10 Atención en Mesa | HU-53 a 58 | 0 | 6 | 28 |
| **Total** | **58** | **21** | **37** | **199** |

**MVP (21 historias, 71 puntos):** HU-01, 02, 03, 04, 05, 07, 08, 09, 10, 11, 18, 19, 20, 21, 26, 27, 31, 32, 33, 34, 48.
