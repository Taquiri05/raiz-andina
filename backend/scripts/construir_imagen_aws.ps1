#Requires -Version 7.0
<#
.SYNOPSIS
    Construye en local la imagen linux/arm64 (objetivo aws) del backend desde el commit actual.

.DESCRIPTION
    Equivale a buildspec.yml cuando no hay proyecto CodeBuild. El contexto sale de `git archive HEAD`, así que no
    entra ningún archivo sin confirmar ni un .env. Descarga la CA pública de RDS y exige el SHA-256 indicado.

    Sin -Publicar no escribe en AWS. Con -Publicar pide confirmación, sube la imagen a ECR (almacenamiento que
    consume crédito) e informa el digest y el escaneo.

.EXAMPLE
    ./backend/scripts/construir_imagen_aws.ps1
.EXAMPLE
    ./backend/scripts/construir_imagen_aws.ps1 -Publicar
#>
[CmdletBinding()]
param(
    [switch] $Publicar,
    # Bundle oficial de us-east-2 consultado el 29/11/2026. Si AWS lo cambia, verificarlo antes de actualizar.
    [ValidatePattern('^[a-f0-9]{64}$')]
    [string] $CaSha256 = 'd46e1bdfda05c8e7644e50930806a19b139a222542bf0348082fb59ece2b5fa5',
    [string] $Perfil = 'raiz-andina',
    [string] $Region = 'us-east-2',
    [string] $Repositorio = 'raiz-andina/backend'
)

$ErrorActionPreference = 'Stop'
$raiz = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)

function Assert-Salida([string] $Mensaje) {
    if ($LASTEXITCODE -ne 0) { throw $Mensaje }
}

$pendientes = git -C $raiz status --porcelain -- backend buildspec.yml
Assert-Salida 'No se pudo consultar Git.'
if ($pendientes) { throw 'Hay cambios sin confirmar en backend/. Haz el commit antes de construir.' }
$sha = (git -C $raiz rev-parse HEAD).Trim()
$etiqueta = "$($sha.Substring(0, 12))-arm64"
$local = "${Repositorio}:$etiqueta"

$temporal = Join-Path ([System.IO.Path]::GetTempPath()) "raiz-imagen-$([guid]::NewGuid().ToString('N'))"
$null = New-Item -ItemType Directory -Path $temporal
try {
    $paquete = Join-Path $temporal 'fuente.tar'
    git -C $raiz archive --format=tar --output $paquete HEAD backend
    Assert-Salida 'git archive falló.'
    tar -xf $paquete -C $temporal
    Assert-Salida 'No se pudo extraer el código.'
    $contexto = Join-Path $temporal 'backend'

    $ca = Join-Path $contexto 'rds-us-east-2.crt'
    Invoke-WebRequest -Uri "https://truststore.pki.rds.amazonaws.com/$Region/$Region-bundle.pem" -OutFile $ca
    if ((Get-FileHash -LiteralPath $ca -Algorithm SHA256).Hash.ToLowerInvariant() -cne $CaSha256) {
        throw 'El SHA-256 de la CA de RDS no coincide con el esperado.'
    }

    docker buildx build --platform linux/arm64 --target aws --no-cache-filter runtime --provenance=false `
        --label "org.opencontainers.image.revision=$sha" --load --tag $local $contexto
    Assert-Salida 'La construcción de la imagen falló.'
}
finally {
    Remove-Item -LiteralPath $temporal -Recurse -Force -ErrorAction SilentlyContinue
}

$plataforma = docker image inspect --format '{{.Os}}/{{.Architecture}}' $local
if ($plataforma -cne 'linux/arm64') { throw "Plataforma inesperada: $plataforma" }

# Comprobación sin red: usuario sin privilegios, CA y migrador presentes, sin .env y módulos importables.
$prueba = @'
import os, pathlib, ssl
assert os.getuid() != 0
assert ssl.create_default_context(cafile="/etc/ssl/rds-us-east-2.pem").cert_store_stats()["x509_ca"]
assert pathlib.Path("/app/scripts/migrar_aws.py").is_file()
assert not [p for p in pathlib.Path("/app").rglob(".env*")]
import app, config, gunicorn, scripts.migrar_aws, worker, scheduler
assert config.Config.CLOUDINARY_ELIMINACION_REMOTA is False
print("Comprobacion de la imagen: correcta")
'@
$prueba | docker run --rm -i --platform linux/arm64 --network none $local python -
Assert-Salida 'La comprobación de la imagen falló.'
"Imagen local lista: $local (commit $sha)"

if (-not $Publicar) {
    'No se publicó en ECR. Usa -Publicar cuando esté autorizado.'
    return
}

if ((Read-Host 'Esto sube la imagen a ECR y consume crédito. Escribe PUBLICAR para continuar') -cne 'PUBLICAR') {
    throw 'Publicación cancelada.'
}
$uri = aws ecr describe-repositories --repository-names $Repositorio --profile $Perfil --region $Region `
    --query 'repositories[0].repositoryUri' --output text
Assert-Salida 'No se pudo consultar el repositorio ECR.'
$registro = $uri.Split('/')[0]
$destinoDocker = docker context inspect --format '{{.Endpoints.docker.Host}}'
Assert-Salida 'No se pudo consultar el contexto de Docker.'
docker tag $local "${uri}:$etiqueta"
Assert-Salida 'No se pudo etiquetar la imagen.'
# El almacén de credenciales de Windows no admite el token de ECR (12 h): se usa una configuración de Docker
# temporal, que se borra siempre.
$configuracion = Join-Path ([System.IO.Path]::GetTempPath()) "raiz-ecr-$([guid]::NewGuid().ToString('N'))"
$null = New-Item -ItemType Directory -Path $configuracion
try {
    $token = aws ecr get-login-password --profile $Perfil --region $Region
    Assert-Salida 'No se pudo autenticar en ECR.'
    $acceso = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes("AWS:$token"))
    [System.IO.File]::WriteAllText((Join-Path $configuracion 'config.json'),
        "{`"auths`":{`"$registro`":{`"auth`":`"$acceso`"}}}")
    docker --config $configuracion -H $destinoDocker push "${uri}:$etiqueta"
    Assert-Salida 'No se pudo publicar la imagen.'
}
finally {
    Remove-Item -LiteralPath $configuracion -Recurse -Force -ErrorAction SilentlyContinue
    $token = $null
    $acceso = $null
}
$digest = aws ecr describe-images --repository-name $Repositorio --image-ids "imageTag=$etiqueta" `
    --profile $Perfil --region $Region --query 'imageDetails[0].imageDigest' --output text
Assert-Salida 'No se pudo obtener el digest.'
aws ecr wait image-scan-complete --repository-name $Repositorio --image-id "imageDigest=$digest" `
    --profile $Perfil --region $Region
Assert-Salida 'El escaneo no terminó. Revísalo antes de continuar.'
$hallazgos = aws ecr describe-image-scan-findings --repository-name $Repositorio --image-id "imageDigest=$digest" `
    --profile $Perfil --region $Region --no-paginate --query 'imageScanFindings.findingSeverityCounts' --output json
Assert-Salida 'No se pudo leer el escaneo.'
"Digest: $digest"
"Hallazgos por severidad: $($hallazgos -join '')"
'Revisa los hallazgos HIGH y CRITICAL antes de registrar revisiones.'
