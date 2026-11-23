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

## Paneles operativos y administrativos (V2 y V3)

Los paneles de sede y Súper Administración comparten un único contenedor de
contenido: `w-full max-w-7xl mx-auto`, dentro de `p-4 sm:p-6`. Las páginas no
deben redefinir anchos máximos para evitar columnas desalineadas entre rutas.
El mismo `max-w-7xl` y el mismo padding se aplican a cabecera, pestañas y
contenido. En móvil las pestañas permanecen en una sola fila desplazable con
ajuste por pestaña; la activa se centra al navegar y el aviso textual indica
que hay más secciones.

Los layouts de sede y superadministraciÃ³n usan la misma superficie, borde, logo optimizado y pestaÃ±as de la identidad global. Las tablas conservan su semÃ¡ntica y, si desplazan horizontalmente, su contenedor es una regiÃ³n con foco y nombre accesible. Los encabezados de tabla, ayudas y estados usan 14 px como mÃ­nimo; `text-xs` se reserva para identificadores tÃ©cnicos.

`/cocina` es la Ãºnica excepciÃ³n deliberada: `tema-cocina` delimita estos tokens sin introducir un modo oscuro global. Fondo `#2E1C12`, superficie `#3B2619`, tarjeta `#4B3020`, texto `#FBF3E6`, secundario `#D9C6A8`, borde `#AA8969`, foco/oro `#E0A84A`, Ã©xito `#236B52` y error `#A43220`. El verificador de contraste comprueba texto/fondo, secundario/fondo, borde/tarjeta, foco/superficie y texto sobre acciones/estados; el tablero usa estado textual ademÃ¡s del color y desactiva animaciones con `prefers-reduced-motion`.

Los grÃ¡ficos de reportes conservan tabla accesible, roles, nombres y `data-testid`; la informaciÃ³n no depende solo del color. Sus series y textos usan tokens CSS globales y el contenedor admite desplazamiento interno solo en pantallas estrechas.

El sondeo de V1a registra 149 usos de `Button`, 52 de `Input` y 17 de `Select`; persisten 21 `button`, 11 `input` y 5 `select` nativos. La guía de desarrollo muestra estos conteos como línea base para priorizar futuras migraciones, sin cambiar por sí misma la semántica de los controles nativos.
