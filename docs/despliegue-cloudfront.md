# Dominio definitivo y CloudFront

Coordinación al 29/11/2026 entre la infraestructura de entrada (DNS, certificado, CloudFront) y la aplicación. Dominio `raiz-andina.com`, comprado en Spaceship. Complementa el [plan de despliegue](despliegue-sandbox.md).

`Navegador → raiz-andina.com (Cloudflare Pages)` y `Navegador → api.raiz-andina.com (CloudFront) → origen VPC → ALB interno :80 → web :5000`

> El dominio público y la API se verificaron el 30/11/2026. La sección 1 conserva la situación previa, seguida por la configuración aplicada. [Evidencia actual](evidencias/sprint3/actividad-3/RESUMEN.md) · [Evidencia del despliegue y de la deriva](evidencias/sprint3/actividad-3/despliegue-aws-20261129.md)

## 1. Estado del ALB (consultado en solo lectura)

| Elemento | Valor observado |
| --- | --- |
| `raiz-andina-pc4-internal` | Interno, en las subredes privadas `raiz-andina-data-a` y `-b` (`10.42.20.0/24`, `10.42.21.0/24`) |
| Listener | HTTP 80, una regla por defecto hacia el target group |
| Security group | Entrada 80 solo desde otro security group (vista previa temporal) |
| Target group | HTTP 5000, sonda `/api/health/live`, drenaje 60 s |
| Afinidad | `lb_cookie` activa, 300 s |
| `idle_timeout` | 120 s |
| `X-Forwarded-For` | Modo `append` |
| CloudFront y ACM | Sin orígenes VPC, distribuciones ni certificados en la consulta |

## 2. Requisitos para la infraestructura

| Pieza | Configuración | Fuente |
| --- | --- | --- |
| Certificado | ACM en `us-east-1` para `api.raiz-andina.com`, validado por DNS | [Requisitos de certificados](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/cnames-and-https-requirements.html) |
| Origen VPC | El ALB interno, HTTP 80. La VPC ya tiene internet gateway | [Orígenes VPC](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html) |
| Security group del ALB | Entrada 80 desde `CloudFront-VPCOrigins-Service-SG` (existe tras crear el origen). Es más estricto que la lista de prefijos de CloudFront | Misma guía |
| Comportamiento | Un solo comportamiento por defecto: HTTPS, todos los métodos, caché `CachingDisabled` | |
| Política de solicitud al origen | `AllViewer`: reenvía cabeceras, cookies y consulta | [Políticas administradas](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/using-managed-origin-request-policies.html) |
| Función en la solicitud del visitante | **Obligatoria:** asigna a `cf-connecting-ip` la IP del visitante (`event.viewer.ip`), sobrescribiendo cualquier valor recibido | [CloudFront Functions](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/cloudfront-functions.html) |
| Respuestas | Sin política que reemplace CORS ni páginas de error personalizadas | |
| WebSocket | Habilitado en las distribuciones; requiere reenviar las cabeceras `Sec-WebSocket-*` | [WebSockets](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/distribution-working-with.websockets.html) |
| DNS de la API | `CNAME api` hacia la distribución, **solo DNS (sin proxy)**. Con el proxy de Cloudflare, CloudFront vería la IP de Cloudflare | |
| DNS de validación ACM | Solo DNS | |
| Frontend | `raiz-andina.com` como dominio personalizado de Pages; redirigir `www` al dominio raíz | |
| Nameservers | En Spaceship, apuntar a Cloudflare | |

La guía de orígenes VPC consultada excluye gRPC y no menciona WebSocket entre sus límites: **comprobar el upgrade en la distribución real**. Revisar el efecto de CloudFront sobre el crédito del plan antes de crear recursos.

## 3. Configuración de la aplicación

| Dónde | Variable | Valor |
| --- | --- | --- |
| web, worker, scheduler | `FRONTEND_URL` | `https://raiz-andina.com` |
| web, worker, scheduler | `CORS_ORIGINS` | `https://raiz-andina.com,https://raiz-andina-33q.pages.dev`; el segundo es temporal, por si el DNS no propaga |
| web | `RATELIMIT_LOGIN` | `20 per minute` por IP, temporal (base: 5). Los demás límites no cambian |
| web | `TRUSTED_PROXY_CIDRS` | Subredes del ALB |
| Pages | `VITE_API_URL` | `https://api.raiz-andina.com/api` |
| Pages | `VITE_MP_MODO_PRUEBA` | `true` |
| Pages | `VITE_MP_PUBLIC_KEY` | Solo tras resolver la rotación de Mercado Pago |

Las genera `preparar_despliegue_ecs.py revisiones --origen https://raiz-andina.com --origen https://raiz-andina-33q.pages.dev --limite-login "20 per minute" --ip-cliente-cloudfront`. Ambos valores temporales se aprobaron el 29/11/2026 y deben revertirse cuando el dominio esté estable.

### IP del cliente

Sin configurar, todas las solicitudes llegan con la IP del ALB y **comparten un único límite de inicios de sesión**. Con `TRUSTED_PROXY_CIDRS`, la aplicación lee `CF-Connecting-IP` únicamente cuando el par inmediato pertenece a las subredes del ALB, e ignora `X-Forwarded-For`.

**La confianza depende de dos controles de infraestructura:** la función sobrescribe la cabecera y solo CloudFront alcanza el ALB. Sin la función, un visitante podría elegir su IP y eludir el límite. Por eso la entrada del security group se abre después de asociarla, y no queda ninguna otra regla de entrada.

### Socket.IO y afinidad

El cliente (`socket.io-client` 4.8.4) usa `["websocket", "polling"]` sin `tryAllTransports`, así que **no recurre a long-polling** si el WebSocket falla. Cada conexión WebSocket queda en una tarea y no depende de la cookie de afinidad; Valkey reparte los eventos. Una red que bloquee WebSocket se queda sin tiempo real, aunque la API sigue respondiendo. Si se habilitara el respaldo, habría que enviar credenciales desde el cliente para conservar `AWSALB`.

## 4. Orden

1. DNS y certificado.
2. Imagen nueva publicada y revisiones desplegadas una sola vez, con los orígenes definitivos ([plan](despliegue-sandbox.md#5-pasos-del-despliegue)). Aún sin tráfico público.
3. Origen VPC, distribución y función asociada; al final, la entrada del security group.
4. Verificación (sección 5).
5. Registro `api` y Pages. Retirar la vista previa.

No exponer la distribución con la imagen anterior a las correcciones. Sin Mercado Pago, los pagos responden 503: es lo esperado mientras no se resuelva la rotación. El webhook sigue desactivado.

## 5. Verificación posterior

| Prueba | Esperado |
| --- | --- |
| `GET https://api.raiz-andina.com/api/health/ready` | 200, sin nombre de base |
| Preflight desde `https://raiz-andina.com` con `Authorization` | Origen permitido |
| Preflight y Socket.IO desde otro origen | Rechazados |
| Upgrade WebSocket | 101 |
| Eventos con dos tareas web | El cliente recibe el cambio aunque lo origine la otra tarea |
| Veintiún inicios de sesión fallidos desde una red | 429 en esa red; otra red sigue entrando |
| Los mismos intentos con `CF-Connecting-IP` falsa y distinta en cada uno | El límite se aplica igual: la cabecera falsa no cambia la IP |
| `/api/dev/correos/ultimo` | 404 |
| Acceso directo al ALB desde fuera de la VPC | Imposible |
| CSP en modo de reporte | Sin violaciones de Cloudinary ni Socket.IO |

La sonda del target group es `/api/health/live`; la [guía](despliegue.md#5-sondas-observabilidad-y-capacidad) pide `/api/health/ready`. Cambiarla es una decisión aparte.
