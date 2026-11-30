#Requires -Version 7.0
<#
.SYNOPSIS
    Guarda las credenciales de PRUEBA de las integraciones como SecureString en AWS SSM Parameter Store.

.DESCRIPTION
    Cada valor se pide en consola sin mostrarlo y viaja solo en el cuerpo HTTPS de ssm:PutParameter, firmado
    (SigV4) dentro de este proceso. No pasa por argumentos de procesos, variables de entorno, archivos, portapapeles
    ni historial, y no se imprime. AWS CLI interviene únicamente para entregar las credenciales temporales del
    perfil, que se capturan en memoria.

    No registra definiciones de tarea ni redespliega. Sin -Rotar nunca sobrescribe un parámetro existente.
    Límite: .NET no permite borrar de la memoria las cadenas; cierra la terminal al terminar.

.EXAMPLE
    ./backend/scripts/guardar_secretos_ssm.ps1 -Verificar
    Solo lectura: indica qué parámetros existen, por nombre.

.EXAMPLE
    ./backend/scripts/guardar_secretos_ssm.ps1 -Grupo MercadoPagoToken, Cloudinary
#>
[CmdletBinding()]
param(
    [ValidateSet('MercadoPagoToken', 'MercadoPagoWebhook', 'Cloudinary')]
    [string[]] $Grupo,
    [switch] $Rotar,
    [switch] $Verificar,
    [ValidatePattern('^[A-Za-z0-9_.-]+$')]
    [string] $Perfil = 'raiz-andina',
    [ValidatePattern('^[a-z]{2}-[a-z]+-\d$')]
    [string] $Region = 'us-east-2'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$RaizParametros = '/raiz-andina/runtime'

# Cada proceso recibe solo lo que usa: web cobra, verifica avisos y sube imágenes; worker concilia y reembolsa.
# La llave pública de Mercado Pago no es secreta ni la usa el backend: va en VITE_MP_PUBLIC_KEY (Cloudflare Pages).
$Catalogo = [ordered]@{
    MercadoPagoToken   = @(
        @{ Nombre = 'MP_ACCESS_TOKEN'; Procesos = @('web', 'worker') }
    )
    MercadoPagoWebhook = @(
        @{ Nombre = 'MP_WEBHOOK_SECRET'; Procesos = @('web') }
    )
    Cloudinary         = @(
        @{ Nombre = 'CLOUDINARY_CLOUD_NAME'; Procesos = @('web') }
        @{ Nombre = 'CLOUDINARY_API_KEY'; Procesos = @('web') }
        @{ Nombre = 'CLOUDINARY_API_SECRET'; Procesos = @('web') }
    )
}

function Get-RutaParametro([string] $Proceso, [string] $Nombre) {
    "$RaizParametros/$Proceso/$Nombre"
}

function Get-HuellaHex([byte[]] $Datos) {
    [Convert]::ToHexString([System.Security.Cryptography.SHA256]::HashData($Datos)).ToLowerInvariant()
}

function Get-CodigoHmac([byte[]] $Clave, [string] $Texto) {
    , [System.Security.Cryptography.HMACSHA256]::HashData($Clave, [System.Text.Encoding]::UTF8.GetBytes($Texto))
}

# Firma AWS Signature Version 4. Devuelve el valor de la cabecera Authorization.
function Get-AutorizacionSigV4 {
    param(
        [string] $Metodo, [string] $Consulta, [System.Collections.IDictionary] $Cabeceras, [byte[]] $Cuerpo,
        [string] $IdClave, [string] $ClaveSecreta, [string] $Fecha, [string] $RegionFirma, [string] $Servicio
    )
    $nombres = [string[]] @($Cabeceras.Keys | ForEach-Object { $_.ToLowerInvariant() })
    [Array]::Sort($nombres, [System.StringComparer]::Ordinal)
    $canonicas = ($nombres | ForEach-Object { "${_}:$(([string] $Cabeceras[$_]).Trim())`n" }) -join ''
    $firmadas = $nombres -join ';'
    $solicitud = "$Metodo`n/`n$Consulta`n$canonicas`n$firmadas`n$(Get-HuellaHex $Cuerpo)"
    $dia = $Fecha.Substring(0, 8)
    $alcance = "$dia/$RegionFirma/$Servicio/aws4_request"
    $porFirmar = "AWS4-HMAC-SHA256`n$Fecha`n$alcance`n$(Get-HuellaHex ([System.Text.Encoding]::UTF8.GetBytes($solicitud)))"
    $clave = [System.Text.Encoding]::UTF8.GetBytes("AWS4$ClaveSecreta")
    foreach ($parte in @($dia, $RegionFirma, $Servicio, 'aws4_request')) { $clave = Get-CodigoHmac $clave $parte }
    $firma = [Convert]::ToHexString((Get-CodigoHmac $clave $porFirmar)).ToLowerInvariant()
    "AWS4-HMAC-SHA256 Credential=$IdClave/$alcance, SignedHeaders=$firmadas, Signature=$firma"
}

function Get-CredencialAws {
    $salida = & aws configure export-credentials --profile $Perfil --format process
    if ($LASTEXITCODE -ne 0) { throw "No se pudieron obtener credenciales del perfil '$Perfil'. Inicia sesión y reintenta." }
    try { $datos = [System.Text.Json.JsonDocument]::Parse(($salida -join "`n")).RootElement }
    catch { throw 'AWS CLI devolvió un formato de credenciales inesperado.' }
    $temporal = [System.Text.Json.JsonElement]::new()
    $sesion = if ($datos.TryGetProperty('SessionToken', [ref] $temporal)) { $temporal.GetString() } else { $null }
    @{
        Id      = $datos.GetProperty('AccessKeyId').GetString()
        Secreta = $datos.GetProperty('SecretAccessKey').GetString()
        Sesion  = $sesion
    }
}

# Envía la solicitud. Devuelve el código HTTP y el texto de la respuesta.
function Send-SolicitudSsm([System.Collections.IDictionary] $Cabeceras, [byte[]] $Cuerpo) {
    $manejador = [System.Net.Http.HttpClientHandler]::new()
    $manejador.AllowAutoRedirect = $false
    $cliente = [System.Net.Http.HttpClient]::new($manejador)
    $cliente.Timeout = [TimeSpan]::FromSeconds(30)
    try {
        $mensaje = [System.Net.Http.HttpRequestMessage]::new(
            [System.Net.Http.HttpMethod]::Post, "https://ssm.$Region.amazonaws.com/")
        $mensaje.Content = [System.Net.Http.ByteArrayContent]::new($Cuerpo)
        foreach ($nombre in $Cabeceras.Keys) {
            if ($nombre -eq 'host') { continue }
            if ($nombre -eq 'content-type') {
                [void] $mensaje.Content.Headers.TryAddWithoutValidation($nombre, [string] $Cabeceras[$nombre])
            }
            else { [void] $mensaje.Headers.TryAddWithoutValidation($nombre, [string] $Cabeceras[$nombre]) }
        }
        $respuesta = $cliente.SendAsync($mensaje).GetAwaiter().GetResult()
        @{
            Estado = [int] $respuesta.StatusCode
            Texto  = $respuesta.Content.ReadAsStringAsync().GetAwaiter().GetResult()
        }
    }
    finally { $cliente.Dispose() }
}

function Invoke-OperacionSsm([string] $Operacion, [byte[]] $Cuerpo, [hashtable] $Credencial) {
    $fecha = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ', [cultureinfo]::InvariantCulture)
    $cabeceras = [ordered]@{
        'content-type' = 'application/x-amz-json-1.1'
        'host'         = "ssm.$Region.amazonaws.com"
        'x-amz-date'   = $fecha
        'x-amz-target' = "AmazonSSM.$Operacion"
    }
    if ($Credencial.Sesion) { $cabeceras['x-amz-security-token'] = $Credencial.Sesion }
    $cabeceras['authorization'] = Get-AutorizacionSigV4 -Metodo 'POST' -Consulta '' -Cabeceras $cabeceras -Cuerpo $Cuerpo `
        -IdClave $Credencial.Id -ClaveSecreta $Credencial.Secreta -Fecha $fecha -RegionFirma $Region -Servicio 'ssm'
    $respuesta = Send-SolicitudSsm $cabeceras $Cuerpo
    if ($respuesta.Estado -eq 200) { return @{ Correcto = $true; Texto = $respuesta.Texto; Codigo = $null } }
    # Solo el tipo de error: el mensaje de AWS puede repetir el valor enviado.
    $codigo = "HTTP $($respuesta.Estado)"
    try {
        $tipo = [System.Text.Json.JsonDocument]::Parse($respuesta.Texto).RootElement.GetProperty('__type').GetString()
        $tipo = ($tipo -split '#')[-1]
        if ($tipo -match '^[A-Za-z]{1,80}$') { $codigo = $tipo }
    }
    catch { Write-Verbose 'La respuesta de error no incluye un tipo reconocible.' }
    @{ Correcto = $false; Texto = $null; Codigo = $codigo }
}

# El cuerpo se arma con Utf8JsonWriter para que el valor no pase por parámetros de cmdlets.
function Get-CuerpoPutParameter([string] $Ruta, [securestring] $Valor, [bool] $Sobrescribir) {
    $memoria = [System.IO.MemoryStream]::new()
    $escritor = [System.Text.Json.Utf8JsonWriter]::new(
        [System.IO.Stream] $memoria, [System.Text.Json.JsonWriterOptions]::new())
    $puntero = [IntPtr]::Zero
    try {
        $puntero = [System.Runtime.InteropServices.Marshal]::SecureStringToGlobalAllocUnicode($Valor)
        $escritor.WriteStartObject()
        $escritor.WriteString('Name', $Ruta)
        $escritor.WriteString('Value', [System.Runtime.InteropServices.Marshal]::PtrToStringUni($puntero))
        $escritor.WriteString('Type', 'SecureString')
        $escritor.WriteString('Tier', 'Standard')
        $escritor.WriteBoolean('Overwrite', $Sobrescribir)
        $escritor.WriteEndObject()
        $escritor.Flush()
        , $memoria.ToArray()
    }
    finally {
        if ($puntero -ne [IntPtr]::Zero) { [System.Runtime.InteropServices.Marshal]::ZeroFreeGlobalAllocUnicode($puntero) }
        if ($memoria.Length -gt 0) { [Array]::Clear($memoria.GetBuffer(), 0, [int] $memoria.Length) }
        $escritor.Dispose()
        $memoria.Dispose()
    }
}

# Devuelve $null si el valor sirve; en otro caso, el motivo (sin incluir el valor).
function Test-ValorSecreto([string] $Nombre, [securestring] $Valor) {
    if ($Valor.Length -eq 0) { return 'está vacío' }
    if ($Valor.Length -gt 4096) { return 'supera los 4096 caracteres' }
    $texto = [System.Net.NetworkCredential]::new('', $Valor).Password
    if ($texto -match '[^\x21-\x7E]') { return 'contiene espacios o caracteres no admitidos' }
    if ($texto -match '^<.*>$') { return 'es un marcador de plantilla' }
    if ($Nombre -eq 'CLOUDINARY_CLOUD_NAME' -and $texto -notmatch '^[A-Za-z0-9_-]+$') { return 'no es un nombre de nube válido' }
    $null
}

function Test-PrefijoDePrueba([securestring] $Valor) {
    [System.Net.NetworkCredential]::new('', $Valor).Password.StartsWith('TEST-', [System.StringComparison]::Ordinal)
}

function Read-ValorSecreto([string] $Nombre) {
    $valor = Read-Host -Prompt "$Nombre (no se mostrará)" -AsSecureString
    $motivo = Test-ValorSecreto $Nombre $valor
    if ($motivo) { throw "$Nombre $motivo. No se guardó nada." }
    if ($Nombre -eq 'MP_ACCESS_TOKEN' -and -not (Test-PrefijoDePrueba $valor)) {
        Write-Warning 'El token no empieza por TEST-. Comprueba en el panel que sea una credencial de PRUEBA, nunca productiva.'
        if ((Read-Host -Prompt 'Escribe PRUEBA para confirmar que es una credencial de prueba') -cne 'PRUEBA') {
            throw 'Sin confirmación. No se guardó nada.'
        }
    }
    $valor
}

function Show-EstadoParametro {
    $cuerpo = [System.Text.Encoding]::UTF8.GetBytes(
        '{"MaxResults":50,"ParameterFilters":[{"Key":"Name","Option":"BeginsWith","Values":["' + $RaizParametros + '/"]}]}')
    $credencial = Get-CredencialAws
    $existentes = @{}
    $siguiente = $null
    do {
        $envio = $cuerpo
        if ($siguiente) {
            $envio = [System.Text.Encoding]::UTF8.GetBytes(
                [System.Text.Encoding]::UTF8.GetString($cuerpo).TrimEnd('}') + ',"NextToken":"' + $siguiente + '"}')
        }
        $resultado = Invoke-OperacionSsm 'DescribeParameters' $envio $credencial
        if (-not $resultado.Correcto) { throw "No se pudo consultar SSM: $($resultado.Codigo)." }
        $raiz = [System.Text.Json.JsonDocument]::Parse($resultado.Texto).RootElement
        foreach ($parametro in $raiz.GetProperty('Parameters').EnumerateArray()) {
            $existentes[$parametro.GetProperty('Name').GetString()] = $parametro.GetProperty('Type').GetString()
        }
        $marca = [System.Text.Json.JsonElement]::new()
        $siguiente = if ($raiz.TryGetProperty('NextToken', [ref] $marca)) { $marca.GetString() } else { $null }
    } while ($siguiente)

    foreach ($grupoActual in $Catalogo.Keys) {
        foreach ($secreto in $Catalogo[$grupoActual]) {
            foreach ($proceso in $secreto.Procesos) {
                $ruta = Get-RutaParametro $proceso $secreto.Nombre
                $estado = if ($existentes.ContainsKey($ruta)) { $existentes[$ruta] } else { 'FALTA' }
                Write-Host ("{0,-14} {1}" -f $estado, $ruta)
            }
        }
    }
}

function Save-GrupoSecreto([string[]] $Seleccion, [bool] $Sobrescribir) {
    # Primero se piden y validan todos los valores; solo después se escribe.
    $pendientes = foreach ($grupoActual in ($Seleccion | Select-Object -Unique)) {
        foreach ($secreto in $Catalogo[$grupoActual]) {
            @{ Nombre = $secreto.Nombre; Procesos = $secreto.Procesos; Valor = Read-ValorSecreto $secreto.Nombre }
        }
    }
    $credencial = Get-CredencialAws
    $fallos = 0
    try {
        foreach ($elemento in $pendientes) {
            foreach ($proceso in $elemento.Procesos) {
                $ruta = Get-RutaParametro $proceso $elemento.Nombre
                $cuerpo = Get-CuerpoPutParameter $ruta $elemento.Valor $Sobrescribir
                try { $resultado = Invoke-OperacionSsm 'PutParameter' $cuerpo $credencial }
                finally { [Array]::Clear($cuerpo, 0, $cuerpo.Length) }
                if ($resultado.Correcto) { Write-Host "Guardado      $ruta" }
                else {
                    $fallos++
                    $ayuda = if ($resultado.Codigo -eq 'ParameterAlreadyExists') { ' (ya existe; usa -Rotar para reemplazarlo)' } else { '' }
                    Write-Host "NO guardado   $ruta : $($resultado.Codigo)$ayuda"
                }
            }
        }
    }
    finally {
        foreach ($elemento in $pendientes) { $elemento.Valor.Dispose() }
        $credencial.Clear()
    }
    if ($fallos -gt 0) { throw "Quedaron $fallos parámetros sin guardar." }
    Write-Host 'Parámetros guardados. Las tareas no los usan hasta registrar nuevas revisiones y redesplegar.'
}

# Al cargarse con punto (pruebas) solo define las funciones.
if ($MyInvocation.InvocationName -eq '.') { return }

Set-PSDebug -Off
if (-not (Get-Command aws -ErrorAction SilentlyContinue)) { throw 'No se encontró AWS CLI.' }
if ($Verificar) { Show-EstadoParametro; return }
if (-not $Grupo) { throw 'Indica -Grupo (MercadoPagoToken, MercadoPagoWebhook, Cloudinary) o -Verificar.' }
Save-GrupoSecreto -Seleccion $Grupo -Sobrescribir $Rotar.IsPresent
