# Evidencia · Despliegue de la imagen corregida y pruebas de seguridad

**Fecha:** 29/11/2026 en Lima (30/11 en UTC). **Región:** `us-east-2`. Consulta de estado final: 30/11/2026 02:54 UTC.

Dos sesiones coordinadas participaron: **S1** (aplicación y ECS) y **S2** (entrada pública). Cada resultado indica quién lo obtuvo. Los de S2 son los que esa sesión informó; S1 no los reprodujo, salvo donde se indica. No se incluyen credenciales ni la clave temporal de la entrada.

## 1. Imagen

| Dato | Resultado |
| --- | --- |
| Revisión Git de la imagen | `0c6467a9e6b1381fb7e539492129985b8a94a1ac` |
| Construcción | Local, `linux/arm64`, objetivo `aws`, con [construir_imagen_aws.ps1](../../../../backend/scripts/construir_imagen_aws.ps1). Comprobación sin red correcta |
| Digest en ECR | `sha256:9853a95e3e51f7d3c69fb57a711faabd306623a56727a1db314dc63f28768c7e` |
| Escaneo básico ECR | `COMPLETE`: 0 críticas, 0 altas, 1 media (`CVE-2026-91094`, `dpkg`) |

Los commits posteriores hasta `31333f7` no modifican archivos de ejecución de la imagen, por lo que no se reconstruyó.

## 2. Despliegue (S1)

| Paso | Resultado |
| --- | --- |
| Base de datos | Última migración registrada en RDS `d4a9c1e7b3f2`, igual a la del código; sin migraciones nuevas |
| SSM | `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY` y `CLOUDINARY_API_SECRET` de web como `SecureString`, versión 1 |
| Revisiones | `raiz-andina-web:3`, `raiz-andina-worker:3`, `raiz-andina-scheduler:3` |
| Conjunto de cambios `sandbox-e7a1` | Tres `Modify` sin reemplazo; solo `TaskDefinition` |
| `raiz-andina-pc4-services` | `UPDATE_COMPLETE`, de 02:40 a 02:45 UTC |
| Servicios | Web 2/2, worker 1/1, scheduler 1/1, despliegue `COMPLETED`; autoescalado web 2 a 10 |
| ALB | Los dos destinos web `healthy` |
| Logs desde el despliegue | Sin respuestas 5xx en web ni coincidencias de errores de conexión, permisos o configuración; scheduler registró 8 tareas periódicas; el worker completó trabajos (31 a la primera medición) |

Cambios respecto de `:2`: imagen en los tres servicios; `FRONTEND_URL=https://raiz-andina.com`; `CORS_ORIGINS` con ese origen y `https://raiz-andina-33q.pages.dev`; en web, `RATELIMIT_LOGIN=20 per minute`, `TRUSTED_PROXY_CIDRS` con las subredes del ALB y las referencias de Cloudinary; en worker, `PAGOS_CONCILIACION_MAX_INTENTOS=15`. Se mantienen `MAIL_BACKEND=archivo` y el borrado remoto de imágenes apagado. **Sin Mercado Pago ni secreto de webhook.**

El límite de login y el segundo origen son temporales.

**Reversión:** la pila vuelve a las revisiones `:2` con la plantilla anterior, conservada fuera del repositorio. Esa imagen no protege las imágenes de Cloudinary, aunque sus tareas no tienen credenciales.

## 3. Cloudinary

| Prueba (ejecutada en local por el equipo, resultado informado) | Resultado |
| --- | --- |
| Lectura con la clave restringida sobre la carpeta del proyecto | 159 de 159 |
| Subida de una imagen nueva | Correcta |
| Conservación de las imágenes originales | 219 de 219 sin cambios |

La clave restringida recibió el rol de carpeta `Contributor` con [autorizar_clave_cloudinary.py](../../../../backend/scripts/autorizar_clave_cloudinary.py). **La clave Root sigue activa.**

## 4. Pruebas de seguridad de la entrada

Entrada: CloudFront con origen VPC hacia el ALB interno. Durante las pruebas el acceso quedó restringido por una clave temporal en la función de CloudFront.

| Prueba (S2) | Resultado informado |
| --- | --- |
| `/api/health/ready` y `/api/health` | Cumplen, sin nombre de base |
| `/api/dev` y `/apidocs` | 404 |
| CORS de ambos orígenes y rechazo de uno ajeno | Cumple |
| Socket.IO por long-polling | Cumple |
| WebSocket | 101, sostenido hasta el ping |
| Límite de login con `CF-Connecting-IP` falsa y variable | 429 en el intento 21 |
| 49 rutas GET protegidas | 401 o 403 |
| 6 rutas GET de autenticación opcional | 404 |

| Comprobación de solo lectura (S1) | Resultado |
| --- | --- |
| Distribución | Origen VPC, solo HTTPS, caché deshabilitada, política `AllViewer`; sin alias |
| Función en la solicitud del visitante | Publicada; en la revisión previa a la clave temporal sobrescribía `cf-connecting-ip`, limitaba rutas a `/api/` y `/socket.io/` y bloqueaba `/api/dev` |
| Petición sin la clave temporal | 404 |
| Ingreso al ALB | Una regla: TCP 80 desde `CloudFront-VPCOrigins-Service-SG` |
| Certificado de `api.raiz-andina.com` | `PENDING_VALIDATION` |

## 5. Deriva de infraestructura

| Aspecto | Declarado | Real |
| --- | --- | --- |
| `ConnectorIngress` en `raiz-andina-pc4-edge` (`CREATE_COMPLETE`) | TCP 80 desde `ConnectorSg` hacia el security group del ALB | La regla **no existe**; S2 la retiró con autorización del usuario |
| Ingreso desde CloudFront (`sg-0e37cdf977716a29e`) | No figura en las pilas `-edge`, `-base` ni `-services` | Regla creada fuera de CloudFormation |
| `ConnectorSg` | Recurso de la pila | Sigue existiendo, sin la regla |

No se ejecutó la detección de deriva de CloudFormation; la comparación es entre las plantillas y las reglas vigentes.

**Riesgos:** recrear la pila desde su plantilla restauraría el acceso del conector y omitiría el de CloudFront; una actualización o borrado que toque `ConnectorIngress` puede fallar o actuar sobre una regla inexistente.

**Corrección propuesta, pendiente de autorización:** retirar `ConnectorIngress` (y `ConnectorSg` si no tiene otro uso) mediante un conjunto de cambios revisado, e incorporar la regla de CloudFront a una plantilla por importación de recursos, sin recrearla.

## 6. Pendiente

| Elemento | Estado |
| --- | --- |
| Subida a Cloudinary desde AWS | Sin verificar |
| Eventos entre las dos tareas web | Sin verificar |
| Límite de login desde otra red | Sin verificar |
| Certificado, dominio propio y Pages | Pendientes |
| Apertura al público | No realizada |
| Mercado Pago en AWS y webhook | Desactivados hasta resolver la rotación |
| Desactivar la clave Root | Después de probar la subida desde AWS y actualizar los demás entornos |

### Plan de las pruebas funcionales

Escriben datos en RDS o Cloudinary: ejecutarlas requiere autorización del usuario. Usar datos de prueba identificables y no registrar contraseñas, tokens ni la clave temporal.

1. **Eventos entre tareas.** Crear un pedido de invitado; abrir al menos ocho conexiones WebSocket suscritas a ese pedido; provocar un cambio de estado (por ejemplo, cancelarlo) tras confirmar qué evento emite. Esperado: todas lo reciben. Confirmar en los logs que ambas tareas web atendieron conexiones. Deja un pedido cancelado.
2. **Subida desde AWS.** Con un administrador, contar las portadas de una sede con cupo; subir una imagen de prueba; comprobar su URL; quitarla de la sede. Esperado: la galería vuelve a su estado inicial y las imágenes anteriores no cambian. El recurso de prueba permanece en Cloudinary.
