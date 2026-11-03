# Acta del Sprint 3 — Pedidos y Pagos con Mercado Pago

| Dato | Valor |
|------|-------|
| **Fase** | 2 — Construcción del MVP |
| **Fechas** | Registradas: Paso 10 el 25/09/2026; Pasos 6b y 11 el 27/09/2026. Los Pasos 5 y 6 no tienen fecha registrada. |
| **Tag de Git** | `v0.3-sprint3` |

## 1. Planning
- **Objetivo:** que el cliente pueda pedir y pagar.
- **HU comprometidas:** HU-18, 19, 20, 21, 26 y 27.
- **Pasos:** 5 (Pedidos), 6 (Pagos, inicialmente con Culqi), 6b (migración a Mercado Pago), 10 (carrito y checkout) y 11 (pago y seguimiento en tiempo real).

## 2. Avance
- **Terminado:** pedido con precios congelados y código público, estados con historial, tiempo real por Socket.IO, cancelación automática de pedidos sin pago, pagos con tarjeta, Yape y PagoEfectivo, webhook idempotente y seguimiento del pedido.
- **Bugs corregidos:**
  - Los handlers de Socket.IO solo se enlazaban al primer `create_app()`.
  - El carrito vacío disparaba una redirección que pisaba la confirmación del pedido.
  - Faltaba el header `X-Idempotency-Key` en `POST /v1/payments`.
  - El token del frontend podía arrastrar un monto propio; ahora el backend ignora cualquier monto distinto al total del pedido.
- **Impedimentos:**
  - Culqi exigía RUC con negocio; el 27/09 se migró a Mercado Pago (el 24/09 y el 25/09 se había confirmado que la afiliación de Culqi seguía en mantenimiento).
  - Las credenciales de la app de Mercado Pago tipo "API de Orders" se trataban como producción (401); se creó una segunda app tipo "API de Payments" con credenciales `TEST-`.
  - El Card Payment Brick no inicializa en el Chromium de Playwright; las pruebas de tarjeta tokenizan directo contra Mercado Pago.
- **Pruebas:** pytest 319/319 (Paso 5), 355/355 (Paso 6) y 399/399 (Paso 6b); Playwright 15/15 (Paso 10) y 23/23 (Paso 11).
- **No verificado en vivo:** PagoEfectivo (método no habilitado en la cuenta de prueba) y Yape aprobado con OTP real.

## 3. Review
- **Incremento:** flujo cliente completo: carta → carrito → checkout → pago → seguimiento en vivo.
- **Observaciones del docente:** sin registro.

## 4. Retrospectiva
- **Qué funcionó:** mockear los servicios externos en pytest hizo que el cambio de pasarela no rompiera los tests; el Paso 12 se adelantó cuando el Paso 11 quedó bloqueado.
- **Qué mejorar:** validar la cuenta de la pasarela antes de diseñar sobre ella.
- **Acción:** verificar credenciales y disponibilidad del proveedor al iniciar cada integración externa.
