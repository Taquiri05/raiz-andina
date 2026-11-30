# Galería y validación de interfaces · Sprint 3

Las imágenes del [README principal](../../../../README.md#galería-de-la-aplicación) son capturas de la aplicación ejecutada localmente con datos de demostración. La portada, la carta y la vista móvil se reutilizaron de la revisión responsive. Las vistas de administración, cocina, salón, pago y seguimiento se capturaron con Playwright y respuestas de API sintéticas. No se autenticaron usuarios reales ni se realizaron cobros para generar las imágenes.

## Cobertura funcional por rol

La regresión del Sprint 3 seleccionó 172 casos sin @mp y registró 171 aprobados y una omisión de Cloudinary. Los archivos enlazados permiten localizar los recorridos de cada rol. [Resultado E2E](../actividad-2/08-validacion-final.md) · [Validación de rutas por rol](../actividad-1-validacion-e2e.md)

| Rol | Recorrido de referencia | Captura |
| --- | --- | --- |
| Cliente | [Carta](../../../../frontend/e2e/paso09-menu-cliente.spec.js) · [Carrito y checkout](../../../../frontend/e2e/paso10-carrito-checkout.spec.js) | [Carta](carta.webp) · [Pago](pago.webp) · [Seguimiento](seguimiento.webp) |
| Mozo | [Atención en mesa](../../../../frontend/e2e/paso20-atencion-mesa.spec.js) | [Salón](mozo.webp) |
| Cocina | [Tablero KDS](../../../../frontend/e2e/paso12-kds-cocina.spec.js) | [Cocina](cocina.webp) |
| Administrador de sede | [Administración de sede](../../../../frontend/e2e/paso13-admin-sede.spec.js) | [Catálogo de sede](admin-sede.webp) |
| Superadministrador | [Administración global](../../../../frontend/e2e/paso14-super-admin.spec.js) | [Sedes](superadmin.webp) |

## Validación responsive

La revisión local en Chromium probó 15 anchos, de 320 a 3840 px, y 255 combinaciones correspondientes a 17 rutas. La carta, el carrusel, los filtros y la navegación también se revisaron en escenarios dirigidos a móvil, tablet y laptop. Los flujos usaron datos sintéticos y tráfico local interceptado.

A partir de 1280 px se compararon 18 pares de capturas de portada, filtros y tarjetas. Dieciséis coincidieron píxel a píxel. En los otros dos pares, a 1920 px, variaron 28 píxeles de borde en cada captura, sin cambios visibles de distribución. La matriz describe Chromium en los tamaños indicados. [Portada de escritorio](portada.webp) · [Portada a 390 px](movil.webp)
