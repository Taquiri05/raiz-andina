# Evidencia · Pago en el sandbox de Mercado Pago (local)

**Fecha:** 29/11/2026. **Ejecutó:** el equipo, en su equipo local. Los datos del resultado son los que el equipo reportó de la salida del verificador; no se adjuntan capturas ni credenciales.

## Entorno

| Elemento | Valor |
| --- | --- |
| Base | `raiz_andina_e2e` (aislada) |
| Arranque | [iniciar_prueba_pagos.ps1](../../../../backend/scripts/iniciar_prueba_pagos.ps1) |
| Pasarela | `MercadoPagoPasarela` (API de Payments) |
| Credenciales | De prueba, prefijo `TEST-` |
| Webhook | No usado: sin URL pública |

## Resultado

| Dato | Valor |
| --- | --- |
| Pedido | `RAIZ-V4N4P6` |
| Monto | S/ 25.00 |
| Método | `TARJETA` (tarjeta de prueba) |
| Consulta `GET /v1/payments/{id}` | HTTP 200 |
| `status` / `status_detail` | `approved` / `accredited` |
| `live_mode` | `False` |
| Veredicto | `RESULTADO: CUMPLE`, 8 de 8 controles |

Controles de [verificar_sandbox_mp.py](../../../../backend/scripts/verificar_sandbox_mp.py) en modo `pago`: id distinto de la simulación `dev-`; id numérico; pago reconocido por el proveedor; `live_mode` falso; referencia externa igual al código del pedido; monto coincidente; aprobado en el proveedor; confirmado en la aplicación.

## Qué acredita

Las credenciales de prueba existentes siguen vigentes y el entorno local cobra contra el sandbox, sin dinero real y sin la simulación interna. La confirmación llegó sin webhook, por consulta al proveedor.

## Qué no acredita

El funcionamiento en AWS, el webhook ni su firma, Yape y PagoEfectivo, la conciliación periódica con worker y scheduler, el rechazo de pagos y Cloudinary.
