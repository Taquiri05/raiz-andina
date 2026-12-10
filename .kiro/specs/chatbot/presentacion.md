# Asistente Raíz Andina · Presentación visual

Esta especificación desarrolla CHAT-05 de [requisitos](requirements.md) y el widget definido en [diseño](design.md). Se aplica solo al frontend del asistente.

| Elemento | Criterio de aceptación |
|---|---|
| Lanzador | Robot chef en SVG con gorro, tazón de cerámica andina y burbuja de conversación. Visible tras la comprobación existente de disponibilidad. Ayuda «Pregúntale a nuestra IA» con ratón y teclado. |
| Panel | Cabecera marrón con textiles y montañas, avatar, nombre y estado procedente de la comprobación existente. Cuerpo crema con bienvenida, preguntas rápidas con iconos, mensajes diferenciados y tarjetas de carta. |
| Controles | Reiniciar, minimizar, cerrar, escribir y enviar con nombres accesibles y foco visible. Aviso de privacidad bajo el campo. |
| Adaptación | Panel anclado abajo a la derecha en escritorio y con márgenes seguros en móviles. Cabecera y escritura visibles, desplazamiento dentro del historial, ajuste al área visible con teclado y sin desbordamiento horizontal. |
| Movimiento | Animación breve del lanzador. Las preferencias de movimiento reducido desactivan las animaciones. |

Validar a 320 × 568, 360 × 800, 390 × 844, 768 × 1024, 1366 × 768, 1440 × 900, 1920 × 1080 y 2560 × 1440. Comprobar lanzamiento, minimización, cierre y reapertura, historial largo, tarjetas, teclado y movimiento reducido mediante datos locales simulados.


## Evidencia local

Chromium verificó las ocho resoluciones y los estados cerrado, abierto y minimizado. Se comprobaron foco y Escape, movimiento reducido, historial con desplazamiento, tarjetas, cierre con reinicio y reducción simulada del área visible por el teclado en los tres tamaños móviles. Se inspeccionaron las vistas de 320 × 568 y 1440 × 900 y el resultado con tarjetas. Las pruebas usaron respuestas simuladas y bloquearon la red externa.

Pasaron 194 pruebas Jest. En la revisión final se volvieron a verificar las tres pruebas del widget y la compilación de Vite.
