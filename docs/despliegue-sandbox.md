# Siguiente despliegue · Mercado Pago Sandbox y Cloudinary en AWS

Procedimiento del equipo, redactado el 29/11/2026. El estado de partida es histórico. Para el orden vigente, consultar la [guía de integración manual](despliegue.md#6-integración-y-despliegue-manual). Cada paso que escribe en AWS, en un registro o en un proveedor requiere autorización. Punto de partida: [pago en sandbox verificado en local](evidencias/sprint3/actividad-3/pago-sandbox-mercadopago.md). Contrato y secretos: [integraciones](integraciones.md).

> Ejecutado el 29/11/2026 con Cloudinary y sin Mercado Pago: [evidencia](evidencias/sprint3/actividad-3/despliegue-aws-20261129.md). La sección 1 describe la situación previa.

## 1. Estado de partida (consultado en solo lectura)

| Elemento | Estado |
| --- | --- |
| Servicios | Web 2/2, worker 1/1, scheduler 1/1, revisión `:2`, imagen anterior a las correcciones |
| SSM | Sin parámetros de Mercado Pago ni de Cloudinary |
| Definiciones de tarea | Fuera de CloudFormation. La pila `raiz-andina-pc4-services` fija el ARN de la revisión `:2` en cada servicio |
| Construcción | No hay proyecto CodeBuild. La CD documentada no puede ejecutarse todavía |
| Entrada pública | ALB interno sin acceso público. Vista previa temporal detenida. Entrada prevista: [CloudFront](despliegue-cloudfront.md) |
| Plan AWS | FREE, crédito restante informado por la API: USD 120 |

## 2. Rotación de credenciales

Las credenciales se compartieron antes y se consideran comprometidas: **no se exponen en un despliegue público** hasta rotarlas.

### Cloudinary: rotación sin perder imágenes

Rotar la clave no modifica los recursos. [verificar_cloudinary.py](../backend/scripts/verificar_cloudinary.py) lo comprueba con consultas de solo lectura. Desde la raíz del repositorio, con una carpeta privada fuera de él:

```powershell
$inventario = Join-Path $env:USERPROFILE 'cloudinary-antes-de-rotar.json'
& '.\backend\venv\Scripts\python.exe' '.\backend\scripts\verificar_cloudinary.py' inventario $inventario
```

1. Con la clave actual en `backend\.env`, ejecutar el inventario. Debe terminar en `CUMPLE`.
2. En [Settings → API Keys](https://console.cloudinary.com/app/settings/api-keys), **Generate New API Key**. Puede pedir un código por correo.
3. Poner la clave y el secreto nuevos en `backend\.env`, con el Bloc de notas.
4. Repetir el segundo comando con `comparar` en lugar de `inventario`. Debe aceptar la clave y mostrar `faltan: 0 | cambiaron: 0`.
5. Actualizar los demás entornos: `.env` de la raíz, copia anterior `raiz-andina`, secretos de CI y SSM (`-Grupo Cloudinary`, con `-Rotar` si ya existían).
6. Solo entonces, poner la clave anterior en **Disabled**. No eliminarla ni borrar recursos.
7. Ejecutar `comparar` otra vez y comprobar que la carta muestra sus imágenes.

Si algo falla antes del paso 6, la clave anterior sigue vigente. [Rotación de claves](https://cloudinary.com/documentation/developer_onboarding_faq_find_credentials).

### Mercado Pago

La documentación consultada describe la renovación solo para credenciales **de producción** ([buenas prácticas](https://www.mercadopago.com.pe/developers/es/docs/checkout-api-payments/best-practices/credentials-best-practices/secure-credentials)); **no se encontró un procedimiento para las de prueba**. Revisar si el panel ofrece renovarlas o consultar a soporte. No crear cuentas alternativas ni eludir la verificación de identidad.

**Bloqueo vigente:** mientras no se resuelva, no se publica la aplicación con Mercado Pago. Si alguna vez se compartieron credenciales de producción, renovarlas con prioridad.

## 3. Confirmación de pagos sin Webhook Secret

No requiere código ni un indicador nuevo: ya existen dos vías que usan la misma confirmación idempotente que el webhook. La primera se verificó en local.

| Vía | Dónde corre | Cuándo actúa |
| --- | --- | --- |
| Consulta al abrir el seguimiento | web | Pago en línea pendiente; la pantalla recarga cada 6 s y se consulta como máximo cada 5 s por pedido |
| Conciliación periódica | scheduler encola, worker ejecuta | Cada 2 min, pagos con más de 5 min, hasta `PAGOS_CONCILIACION_MAX_INTENTOS` |

Configuración:

- `MP_ACCESS_TOKEN` en web y worker.
- `PAGOS_CONCILIACION_MAX_INTENTOS=15` en worker. Con el valor por defecto, 5, las consultas terminan hacia los 15 minutos y el pedido vence a los 30 (`pedido_pago_expira_min`). Con 15 cubren ese plazo.
- **No** referenciar `MP_WEBHOOK_SECRET`: una referencia a un parámetro inexistente impide arrancar la tarea.
- No registrar la URL del webhook en Mercado Pago todavía. Sin secreto, el endpoint responde 401.

Límites: con la pantalla cerrada, la confirmación tarda unos 5 a 7 minutos. Un PagoEfectivo pagado cerca del vencimiento o después puede no detectarse a tiempo; demostrar con tarjeta o Yape.

## 4. Frontend definitivo en Cloudflare Pages

| Opción | Valor |
| --- | --- |
| Directorio raíz / salida | `frontend` / `dist` |
| Comando | `npm run build:public` |
| Node.js | `24.11.1` |
| `VITE_API_URL` | `https://api.raiz-andina.com/api` |
| `VITE_MP_PUBLIC_KEY` | Public Key de prueba, la pareja del Access Token |
| `VITE_MP_MODO_PRUEBA` | `true` |

No definir otras variables `VITE_*` salvo `VITE_NOMINATIM_EMAIL`: la compilación pública las rechaza. En el backend, `FRONTEND_URL` y `CORS_ORIGINS` deben ser el origen exacto del frontend, sin barra final.

**Comprobado el 29/11/2026** con marcadores y salida fuera del repositorio: la compilación pública termina bien, incluye la clave dada, no genera `404.html` y produce `_headers` con la CSP en modo de reporte para `api.raiz-andina.com`. No publicar esta configuración hasta que ese host exista.

## 5. Pasos del despliegue

| # | Paso | Escribe en | Comprobación |
| --- | --- | --- | --- |
| 1 | Árbol de `backend/` confirmado en Git | Git local | SHA identificado |
| 2 | Rotar Cloudinary (sección 2) | Proveedor | `comparar` en `CUMPLE` |
| 3 | `guardar_secretos_ssm.ps1 -Grupo Cloudinary`. Mercado Pago solo tras resolver su rotación | SSM | `-Verificar` |
| 4 | `construir_imagen_aws.ps1` (local) | Nada | Imagen `linux/arm64` comprobada |
| 5 | `construir_imagen_aws.ps1 -Publicar` | ECR | Digest y escaneo `COMPLETE`; decidir sobre hallazgos altos o críticos |
| 6 | `preparar_despliegue_ecs.py revisiones` y revisar los tres JSON | Nada | Solo cambios previstos |
| 7 | Registrar las tres revisiones | ECS | Tres ARN |
| 8 | `preparar_despliegue_ecs.py plantilla` y conjunto de cambios | CloudFormation | Solo cambian `TaskDefinition` |
| 9 | Ejecutar el conjunto de cambios | ECS | Servicios estables y readiness |
| 10 | Verificar heartbeat, logs y una imagen nueva sin perder la anterior | Solo pruebas | Evidencia fechada |

[construir_imagen_aws.ps1](../backend/scripts/construir_imagen_aws.ps1) y [preparar_despliegue_ecs.py](../backend/scripts/preparar_despliegue_ecs.py) reemplazan a CodeBuild y a la CD mientras no exista el proyecto. La CD sigue sin poder ejecutarse sin CodeBuild.

### Pasos 4 a 6

```powershell
& '.\backend\scripts\construir_imagen_aws.ps1' -Publicar
$digest = Read-Host 'Digest sha256 informado'
$salida = Join-Path $env:USERPROFILE 'raiz-despliegue'
& '.\backend\venv\Scripts\python.exe' '.\backend\scripts\preparar_despliegue_ecs.py' revisiones --digest $digest --salida $salida --origen https://raiz-andina.com --origen https://raiz-andina-33q.pages.dev --limite-login '20 per minute' --ip-cliente-cloudfront --cloudinary
```

`--cloudinary` exige sus parámetros ya rotados y cargados en SSM. `--mercadopago --mp-rotado` declara que las credenciales ya se rotaron; sin ambos no se incluye Mercado Pago y **la aplicación desplegada no puede cobrar** (responde 503).

### Pasos 7 a 9

Iniciar el primer bloque en la raíz del repositorio.

```powershell
$salida = Join-Path $env:USERPROFILE 'raiz-despliegue'
$raiz = (Get-Location).Path
Set-Location -LiteralPath $salida
$comun = @('--profile', 'raiz-andina', '--region', 'us-east-2', '--no-cli-pager')
$arn = @{}
foreach ($servicio in 'web', 'worker', 'scheduler') {
    $arn[$servicio] = aws ecs register-task-definition --cli-input-json "file://$servicio.json" --query 'taskDefinition.taskDefinitionArn' --output text @comun
    if ($LASTEXITCODE -ne 0) { throw "No se registro $servicio" }
}
& "$raiz\backend\venv\Scripts\python.exe" "$raiz\backend\scripts\preparar_despliegue_ecs.py" plantilla --web $arn.web --worker $arn.worker --scheduler $arn.scheduler --salida $salida
if ($LASTEXITCODE -ne 0) { throw 'No se genero la plantilla' }
aws cloudformation create-change-set --stack-name raiz-andina-pc4-services --change-set-name sandbox-1 --template-body file://plantilla-nueva.json @comun
if ($LASTEXITCODE -ne 0) { throw 'No se creo el conjunto de cambios' }
aws cloudformation wait change-set-create-complete --stack-name raiz-andina-pc4-services --change-set-name sandbox-1 @comun
aws cloudformation describe-change-set --stack-name raiz-andina-pc4-services --change-set-name sandbox-1 --query 'Changes[].ResourceChange.[Action,LogicalResourceId,Replacement]' --output table @comun
```

**Detenerse y revisar.** Se esperan tres `Modify` con `Replacement` en `False`. Solo entonces:

```powershell
$comun = @('--profile', 'raiz-andina', '--region', 'us-east-2', '--no-cli-pager')
aws cloudformation execute-change-set --stack-name raiz-andina-pc4-services --change-set-name sandbox-1 @comun
if ($LASTEXITCODE -ne 0) { throw 'No se ejecuto el cambio' }
aws cloudformation wait stack-update-complete --stack-name raiz-andina-pc4-services @comun
if ($LASTEXITCODE -ne 0) { throw 'La actualizacion no termino bien: revisar eventos' }
aws ecs wait services-stable --cluster raiz-andina --services raiz-andina-web raiz-andina-worker raiz-andina-scheduler @comun
```

La pila actualiza los tres servicios en la misma operación, sin el orden worker, web, scheduler de la guía; es admisible porque no hay migraciones nuevas. Confirmar antes que la revisión Alembic de RDS coincide con el código.

Mantener `MAIL_BACKEND=archivo` y no definir `CLOUDINARY_ELIMINACION_REMOTA`.

**Reversión:** crear otro conjunto de cambios con `plantilla-anterior.json` (revisiones `:2`). Esa imagen **no protege las imágenes de Cloudinary**; sus tareas no tienen credenciales, así que no pueden borrarlas.

## 6. Acceso público con raiz-andina.com

El dominio se compró en Spaceship (29/11/2026). La entrada de la API será CloudFront con origen VPC hacia el ALB interno; requisitos, configuración y verificación en [dominio y CloudFront](despliegue-cloudfront.md). No se renueva la URL temporal. Mercado Pago sigue fuera del despliegue público hasta resolver su rotación, y el webhook permanece desactivado.
