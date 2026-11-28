# Sistema de diseño V1a

## Tipografía

| Nivel | Fuente | Tamaño | Peso | Interlineado | Color |
| --- | --- | ---: | ---: | ---: | --- |
| Título de página | Bricolage Grotesque | 30 px | 700 | 1.2 | tinta |
| Título de tarjeta | Bricolage Grotesque | 20 px | 700 | 1.3 | tinta |
| Texto base | DM Sans | 16 px | 400 | 1.6 | tinta |
| Texto secundario | DM Sans | 14 px | 400 | 1.55 | secundario |
| Etiqueta | DM Sans | 13 px | 600 | 1.4 | secundario |
| Monto o KPI | DM Sans | 30 px | 700 | 1.2 | tinta, cifras tabulares |
| Encabezado de tabla | DM Sans | 13 px | 600 | 1.4 | encabezado de tabla |

Bricolage Grotesque se reserva para títulos. DM Sans se usa para controles, texto y datos. Fraunces cursiva solo se usa como acento editorial puntual. Los valores numéricos usan cifras tabulares.

## Color y contraste

La interfaz toma el letrero de madera de la marca como referencia: fondo cálido `#EBDCC3`, superficie `#FBF3E6`, espresso `#2E1C12` para títulos y texto, terracota `#9C4A1E` para acciones primarias, madera `#B9773A` para líneas y bordes destacados, y dorado `#E0A84A` para detalles y el distintivo “Más vendido”. El borde de tarjeta es `#DCC3A0`; los campos usan `#8B5A36` para conservar el contraste de componente requerido.

## Tarjetas, bordes y sombras

Las tarjetas usan radio de 12 px, borde de 1 px con el token de borde y una sombra cálida: `0 1px 2px rgba(46,28,18,.06), 0 6px 16px rgba(46,28,18,.06)`. Los títulos de tarjeta y sección usan espresso y una línea corta de madera; los KPI añaden una línea superior dorada. Los botones secundarios conservan texto espresso y borde madera, sin radio de pastilla.
## Inventario base de controles

## Acceso y recuperación de cuenta

Inicio de sesión, registro, recuperación y restablecimiento comparten un panel crema con el logo de Raíz Andina. Los títulos y las acciones primarias usan Fraunces y los campos usan DM Sans. El fondo decorativo en WebP se inspira en los patios de Ayacucho. El panel se adapta al ancho disponible y admite desplazamiento vertical en pantallas bajas.

La acción principal se distingue por el relleno terracota y muestra un texto de espera durante el envío. Los enlaces de navegación tienen un foco visible. Cada control de visibilidad de contraseña opera sobre su propio campo y se puede activar con teclado.

## Mi cuenta

Mi cuenta comparte la barra oscura de la carta y usa una portada inspirada en Ayacucho. El perfil y las acciones quedan encima de la navegación por secciones. En escritorio, el saldo acompaña al catálogo de canje y los paneles de actividad se muestran lado a lado. En móvil, el contenido se apila con los mismos enlaces y acciones. Los datos del perfil se consultan en un diálogo y la contraseña se cambia mediante el servicio de autenticación existente.

## Selector público de sedes

El selector usa la barra oscura de la carta y conserva la portada «Conoce nuestras sedes». Las tarjetas tienen la fotografía encima de la información y se distribuyen desde el margen izquierdo. La cuadrícula muestra hasta tres columnas en pantallas amplias y baja a una en móvil. La cabecera permanece visible durante la carga, cuando faltan sedes y si se necesita reintentar la consulta.

## Seguimiento de pedido

El seguimiento de compra y el de Takeaway comparten la presentación. En escritorio, el estado y el detalle quedan junto al resumen y las acciones. En pantallas estrechas se usa una columna y las etapas se muestran en vertical en móviles. Los datos de contacto y las fotos se incorporan desde la sede y la carta pública cuando están disponibles. La actualización del flujo de compra usa eventos en vivo y Takeaway conserva su consulta periódica.

## Paneles operativos y administrativos (V2 y V3)

El panel de sede usa un único contenedor de
contenido: `w-full max-w-7xl mx-auto`, dentro de `p-4 sm:p-6`. Las páginas no
deben redefinir anchos máximos para evitar columnas desalineadas entre rutas.
El mismo `max-w-7xl` y el mismo padding se aplican a cabecera, pestañas y
contenido. En móvil las pestañas permanecen en una sola fila desplazable con
ajuste por pestaña; la activa se centra al navegar y el aviso textual indica
que hay más secciones.

En Súper Administración, la navegación ocupa una barra lateral fija al desplazarse en escritorio y una cuadrícula debajo de la cabecera en pantallas estrechas. Las seis secciones comparten la paleta cálida, el título de página y la indicación de ruta activa. Las tablas conservan su semántica y, cuando necesitan desplazamiento horizontal, se desplazan dentro de una región con foco y nombre accesible.

Sedes muestra el resumen administrativo y abre con el filtro Activas. La búsqueda admite mayúsculas y evita exigir tildes. Los detalles se abren en un diálogo con navegación por teclado, y las acciones bajan debajo de los datos conforme se reduce el ancho.

En Cuentas, los cuatro indicadores distinguen el total activo y los tres roles con icono, texto y color. En escritorio, la búsqueda, los selectores y «Nueva cuenta» comparten una fila sobre la tabla. En tablet y móvil se reorganizan los filtros y las cuentas se muestran como tarjetas con su propio botón «Acciones».

En Parámetros, el resumen distingue el total, los valores editables, las categorías y la última modificación registrada en hora de Lima. Las pestañas se ajustan a varias filas en pantallas estrechas. Cada fila destaca el valor actual y agrupa su detalle y su acción de edición. El diálogo conserva la confirmación con el valor anterior y el nuevo.

En Fidelización, el resumen muestra los niveles, el total de cupones, el umbral de Oro y su multiplicador. El catálogo abre en Activos y permite consultar Todos e Inactivos mediante filtros con contador. Las tarjetas distinguen el tipo de descuento, los requisitos de canje y el estado. En pantallas estrechas, los formularios y las acciones se ajustan al espacio disponible.

En Reportes del Súper Administrador, las fechas, las sedes, los periodos rápidos y las exportaciones comparten una barra que se ajusta al ancho disponible. Los cinco indicadores se distinguen por nombre, icono y color. En escritorio, el gráfico diario y la tabla por sede comparten la primera fila cuando están visibles todas las sedes. En pantallas estrechas, los paneles se apilan y las tablas anchas se desplazan dentro de su propia región.

En Auditoría, los filtros se aplican a todo el registro, mientras que el buscador encuentra usuarios o recursos en la página visible. El resumen compara la actividad de hoy con la de ayer en hora de Lima y usa los totales del registro. La paginación empieza con veinte resultados por página y permite elegir otra cantidad. Las acciones llevan texto, color e icono y el detalle conserva la comparación entre los valores anteriores y nuevos.

`/cocina` es la Ãºnica excepciÃ³n deliberada: `tema-cocina` delimita estos tokens sin introducir un modo oscuro global. Fondo `#2E1C12`, superficie `#3B2619`, tarjeta `#4B3020`, texto `#FBF3E6`, secundario `#D9C6A8`, borde `#AA8969`, foco/oro `#E0A84A`, Ã©xito `#236B52` y error `#A43220`. El verificador de contraste comprueba texto/fondo, secundario/fondo, borde/tarjeta, foco/superficie y texto sobre acciones/estados; el tablero usa estado textual ademÃ¡s del color y desactiva animaciones con `prefers-reduced-motion`.

Los grÃ¡ficos de reportes conservan tabla accesible, roles, nombres y `data-testid`; la informaciÃ³n no depende solo del color. Sus series y textos usan tokens CSS globales y el contenedor admite desplazamiento interno solo en pantallas estrechas.

El sondeo de V1a registra 149 usos de `Button`, 52 de `Input` y 17 de `Select`; persisten 21 `button`, 11 `input` y 5 `select` nativos. La guía de desarrollo muestra estos conteos como línea base para priorizar futuras migraciones, sin cambiar por sí misma la semántica de los controles nativos.
