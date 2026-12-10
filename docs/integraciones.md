# Integraciones externas · activación

Estado al 29/11/2026: código preparado en local. **Ninguna integración está activa en AWS**: faltan las credenciales, la imagen nueva, las revisiones de tarea y la entrada pública. El [sandbox de Mercado Pago está verificado en local](evidencias/sprint3/actividad-3/pago-sandbox-mercadopago.md). El [plan del siguiente despliegue](despliegue-sandbox.md) detalla rotación, confirmación sin webhook y orden vigente. Complementa la [guía de despliegue](despliegue.md).

## 1. Webhook de Mercado Pago

| Dato | Valor |
| --- | --- |
| URL futura | `https://api.raiz-andina.com/api/webhooks/mercadopago` |
| Método | `POST`, sin JWT |
| Aplicación | `RaizAndina-CheckoutAPI`, modo de prueba |
| Evento a suscribir | Solo **Pagos** (`payment`) |
| Estado | **No disponible**: el dominio no está comprado y el ALB actual es interno |

### Contrato

- La firma `x-signature` (`ts=...,v1=...`) es un HMAC-SHA256 de `id:{data.id};request-id:{x-request-id};ts:{ts};` con el secreto de la aplicación. Si falta `x-request-id`, ese par se omite. Fuente: [validador del SDK oficial](https://github.com/mercadopago/sdk-python/blob/master/mercadopago/webhook/validator.py).
- `data.id` se toma del parámetro de la URL y, si falta, del cuerpo. Si ambos difieren, se rechaza.
- Antes de validar la firma no se guarda nada. El estado del pago sale siempre de `GET /v1/payments/{id}`.
- Un evento solo se descarta como duplicado cuando ya se aplicó un estado final al mismo pago.

| Respuesta | Situación | Efecto |
| --- | --- | --- |
| 200 | Aplicado, duplicado, pendiente o pago desconocido | Pendiente y desconocido quedan sin procesar y admiten otro aviso |
| 400 | Cuerpo sin un `id` válido | No se guarda |
| 401 | Firma inválida, `data.id` contradictorio o pago inexistente en el proveedor | Solo el último caso queda registrado, sin procesar |
| 503 | Mercado Pago no responde, responde con error o falta el token | Registrado sin procesar |

Mercado Pago reintenta mientras no reciba 200 o 201 ([notificaciones webhook](https://www.mercadopago.com.pe/developers/es/docs/your-integrations/notifications/webhooks)). La conciliación periódica cubre los pagos que sigan pendientes, hasta `PAGOS_CONCILIACION_MAX_INTENTOS`.

### Por validar con la cuenta de prueba

- Una notificación real: firma, `data.id` en la URL y envío de avisos con credenciales de prueba.
- Al entregar un pedido en línea, solo un titular con rol Cliente puede acumular puntos. Para el comprobante y el aviso de reembolso se usa el correo explícito del destinatario si existe, o el de la cuenta si el titular es Cliente. El correo de la cuenta del empleado no se usa como respaldo.
- El Card Payment Brick documenta la opción peruana `C.E`. El backend acepta ese valor y lo envía como `CE` según el catálogo peruano de la API. El Brick también muestra `Otro`, pero el catálogo peruano no publica un identificador equivalente. [Card Payment Brick](https://www.mercadopago.com.pe/developers/es/docs/checkout-bricks/card-payment-brick/introduction) · [Tipos de documento](https://www.mercadopago.com.pe/developers/es/docs/subscriptions/how-tos/payment-methods-by-country).
- Pytest bloquea la red externa y descarta las credenciales de Mercado Pago. Los escenarios `@mp` de Playwright conservan su etiqueta y usan una pasarela simulada, sin tokenizar ni enviar pagos a Sandbox.
- PagoEfectivo se conserva para tickets ya emitidos, conciliación y devoluciones. Los nuevos intentos en línea se limitan a tarjeta y Yape. Para los tickets históricos, la documentación consultada sugiere que en medios fuera de línea la firma podría no servir para validar el origen. En ese caso esos avisos recibirían 401 y dependerían de la conciliación.
- Antigüedad de `ts`: no se limita, para no rechazar reintentos. Repetir un aviso no duplica efectos.
- Las credenciales `TEST-` existentes aprobaron un pago local; la documentación actual muestra `APP_USR` para las de prueba.

## 2. Cloudinary

`CLOUDINARY_ELIMINACION_REMOTA` está **apagada por defecto**: reemplazar la foto de un platillo o quitar una portada actualiza la base y conserva el recurso en Cloudinary. Las subidas crean recursos nuevos. No definir la variable en AWS mientras la base de desarrollo comparta imágenes. Los recursos que dejen de usarse quedan sin referencia y su limpieza es manual.

La protección solo existe en imágenes construidas con este cambio. **No añadir las credenciales de Cloudinary a una tarea que use una imagen anterior.**

## 3. Secretos en SSM

[guardar_secretos_ssm.ps1](../backend/scripts/guardar_secretos_ssm.ps1) requiere PowerShell 7, AWS CLI y el perfil `raiz-andina` con `ssm:PutParameter` y `ssm:DescribeParameters`. Pide cada valor sin mostrarlo y lo envía firmado por HTTPS: no usa argumentos de procesos, variables de entorno ni archivos. Escribir las respuestas en la consola, nunca en un chat o en el comando.

| Parámetro bajo `/raiz-andina/runtime/` | web | worker | Grupo del script |
| --- | --- | --- | --- |
| `MP_ACCESS_TOKEN` | Sí | Sí | `MercadoPagoToken` |
| `MP_WEBHOOK_SECRET` | Sí | | `MercadoPagoWebhook` |
| `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET` | Sí | | `Cloudinary` |

Scheduler y migración no reciben estos parámetros. `MP_PUBLIC_KEY` es pública y se configura como `VITE_MP_PUBLIC_KEY` en Pages.

Desde la raíz del repositorio. Ejecutar la escritura solo con autorización:

```powershell
& '.\backend\scripts\guardar_secretos_ssm.ps1' -Verificar
if (-not $?) { throw 'No se pudo consultar SSM' }
& '.\backend\scripts\guardar_secretos_ssm.ps1' -Grupo MercadoPagoToken, Cloudinary
```

El secreto del webhook se carga después, con `-Grupo MercadoPagoWebhook`. Para reemplazar un valor existente, añadir `-Rotar` y renovar las tareas.

### Permisos IAM revisados el 29/11/2026

Cada rol `raiz-andina-ecs-exec-*` de web, worker, scheduler y migración tiene `ssm:GetParameters` limitado a su ruta y a `shared/`. La simulación de la política permite a web leer su ruta, le niega la de worker y le niega `ssm:PutParameter`. Las rutas nuevas **no requieren cambios de IAM**. Los `SecureString` usan la clave administrada `aws/ssm`, igual que los parámetros que las tareas ya leen.

Observación pendiente, fuera de este cambio: scheduler recibe permiso sobre todo `shared/`, aunque su tarea solo usa `REDIS_URL`.

## 4. Correo

Se mantiene `MAIL_BACKEND=archivo`: **no se entrega ningún correo**. El comprobante queda como `.eml` dentro del contenedor, que es efímero, y la recuperación de contraseña usa la bandeja de Redis, registrando destinatario y asunto en el log.

Para SMTP faltan: dominio remitente, proveedor, `MAIL_*` en web y worker, y salida TCP 587 para **web** (hoy solo la tiene worker).

## 5. Orden de activación

Cada paso en AWS o en un proveedor requiere coordinación previa.

1. Revisar y confirmar los cambios en un commit local, y publicar el código por el flujo autorizado.
2. Guardar `MP_ACCESS_TOKEN` y Cloudinary con el script.
3. Construir y escanear la imagen nueva.
4. Registrar revisiones de web y worker con esa imagen y las referencias `secrets` de la tabla. Revisar antes cómo se gestionan las definiciones en la pila `raiz-andina-pc4-services` para no generar desviaciones.
5. Actualizar worker y web, y comprobar readiness. Los orígenes vigentes están en [dominio y CloudFront](despliegue-cloudfront.md).
6. Probar subida de una imagen nueva y confirmar que la anterior sigue disponible.
7. Con dominio y entrada pública HTTPS: crear `api.raiz-andina.com`, permitir la ruta del webhook sin desafíos de Cloudflare y configurar la URL en modo de prueba.
8. Guardar `MP_WEBHOOK_SECRET`, añadir su referencia a web y redesplegar.
9. En Pages: `VITE_API_URL=https://api.raiz-andina.com/api`, `VITE_MP_PUBLIC_KEY` de prueba y `VITE_MP_MODO_PRUEBA=true`.
10. Hacer un pago de prueba y verificar el aviso, la confirmación única y la conciliación.
