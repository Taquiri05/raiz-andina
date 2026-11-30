#Requires -Version 7.0
<#
.SYNOPSIS
    Valida credenciales NUEVAS de prueba de Mercado Pago, las guarda en SSM y compila el frontend con su llave pública.

.DESCRIPTION
    Orden: pide la Public Key y, sin mostrarlo, el Access Token; hace un pago de comprobación de S/ 10 con la tarjeta
    de prueba oficial (no es una tarjeta real y no puede cobrar); exige status=approved y live_mode=false; solo
    entonces escribe MP_ACCESS_TOKEN en SSM para web y worker y compila el frontend en una carpeta fuera del
    repositorio. Si algo falla no escribe nada. No registra tareas, no redespliega ni publica en Pages.

    El token no pasa por argumentos, variables de entorno ni archivos, y no se imprime.
.EXAMPLE
    ./backend/scripts/activar_mp_sandbox.ps1
#>
[CmdletBinding()]
param(
    [switch] $Rotar,
    # Las credenciales anteriores (prefijo TEST-) están comprometidas: solo para un token TEST- recién generado.
    [switch] $PermitirPrefijoTest,
    [string] $Salida = (Join-Path $env:USERPROFILE 'raiz-publico\dist-mp'),
    [string] $Api = 'https://api.raiz-andina.com/api',
    [string] $Perfil = 'raiz-andina',
    [string] $Region = 'us-east-2'
)

$opciones = @{ Rotar = $Rotar; PermitirPrefijoTest = $PermitirPrefijoTest; Salida = $Salida; Api = $Api }
. (Join-Path $PSScriptRoot 'guardar_secretos_ssm.ps1') -Perfil $Perfil -Region $Region
$ErrorActionPreference = 'Stop'

# POST a la API de Mercado Pago. Devuelve el código HTTP y el JSON de respuesta.
function Send-SolicitudMp([string] $Url, [string] $Cuerpo, [securestring] $Token) {
    $cliente = [System.Net.Http.HttpClient]::new()
    $cliente.Timeout = [TimeSpan]::FromSeconds(30)
    try {
        $mensaje = [System.Net.Http.HttpRequestMessage]::new([System.Net.Http.HttpMethod]::Post, $Url)
        $mensaje.Content = [System.Net.Http.StringContent]::new($Cuerpo, [System.Text.Encoding]::UTF8, 'application/json')
        if ($Token) {
            $mensaje.Headers.Authorization = [System.Net.Http.Headers.AuthenticationHeaderValue]::new(
                'Bearer', [System.Net.NetworkCredential]::new('', $Token).Password)
            [void] $mensaje.Headers.TryAddWithoutValidation('X-Idempotency-Key', [guid]::NewGuid().ToString())
        }
        $respuesta = $cliente.SendAsync($mensaje).GetAwaiter().GetResult()
        $texto = $respuesta.Content.ReadAsStringAsync().GetAwaiter().GetResult()
        $datos = $null
        try { $datos = $texto | ConvertFrom-Json } catch { Write-Verbose 'Respuesta sin JSON.' }
        @{ Estado = [int] $respuesta.StatusCode; Datos = $datos }
    }
    finally { $cliente.Dispose() }
}

function Get-Campo($Objeto, [string] $Nombre) {
    if ($null -ne $Objeto -and $Objeto.PSObject.Properties[$Nombre]) { $Objeto.$Nombre } else { $null }
}

# Pago de comprobación con la tarjeta de prueba publicada por Mercado Pago. Lanza si no es sandbox.
function Test-SandboxMercadoPago([string] $LlavePublica, [securestring] $Token) {
    $tarjeta = @{
        card_number = '5031755734530604'; expiration_month = 11; expiration_year = 2030; security_code = '123'
        cardholder = @{ name = 'APRO'; identification = @{ type = 'DNI'; number = '123456789' } }
    } | ConvertTo-Json -Depth 4
    $ficha = Send-SolicitudMp "https://api.mercadopago.com/v1/card_tokens?public_key=$LlavePublica" $tarjeta $null
    $idFicha = Get-Campo $ficha.Datos 'id'
    if ($ficha.Estado -notin 200, 201 -or -not $idFicha) { throw "La Public Key fue rechazada (HTTP $($ficha.Estado))." }
    $pago = @{
        transaction_amount = 10; token = $idFicha; installments = 1; payment_method_id = 'master'
        description = 'Comprobacion sandbox Raiz Andina'; payer = @{ email = 'comprador.prueba@example.com' }
    } | ConvertTo-Json -Depth 4
    $resultado = Send-SolicitudMp 'https://api.mercadopago.com/v1/payments' $pago $Token
    $estado = Get-Campo $resultado.Datos 'status'
    $real = Get-Campo $resultado.Datos 'live_mode'
    Write-Host "Mercado Pago: HTTP $($resultado.Estado) | status=$estado | detalle=$(Get-Campo $resultado.Datos 'status_detail') | live_mode=$real"
    if ($resultado.Estado -notin 200, 201) { throw 'El Access Token fue rechazado o no corresponde a la Public Key.' }
    if ($real -isnot [bool] -or $real) { throw 'live_mode no es false: NO es un entorno de prueba. No se guardó nada.' }
    if ($estado -cne 'approved') { throw 'El pago de comprobación no fue aprobado. No se guardó nada.' }
}

function Read-CredencialMp([bool] $PermitirTest) {
    $publica = (Read-Host -Prompt 'Public Key de PRUEBA (es pública, se verá)').Trim()
    if ($publica -notmatch '^(APP_USR|TEST)-[A-Za-z0-9-]{20,}$') { throw 'La Public Key no tiene el formato esperado.' }
    $token = Read-Host -Prompt 'Access Token de PRUEBA (no se mostrará)' -AsSecureString
    $motivo = Test-ValorSecreto 'MP_ACCESS_TOKEN' $token
    if ($motivo) { throw "El Access Token $motivo." }
    if (-not $PermitirTest -and ((Test-PrefijoDePrueba $token) -or $publica.StartsWith('TEST-'))) {
        throw 'Prefijo TEST-: las credenciales anteriores están comprometidas. Usa -PermitirPrefijoTest solo si son nuevas.'
    }
    if ((Read-Host -Prompt 'Escribe NUEVAS para confirmar que son de PRUEBA y nunca se compartieron') -cne 'NUEVAS') {
        throw 'Sin confirmación. No se hizo nada.'
    }
    @{ Publica = $publica; Token = $token }
}

function Save-TokenMp([securestring] $Token, [bool] $Sobrescribir) {
    $credencial = Get-CredencialAws
    try {
        foreach ($proceso in 'web', 'worker') {
            $ruta = Get-RutaParametro $proceso 'MP_ACCESS_TOKEN'
            $cuerpo = Get-CuerpoPutParameter $ruta $Token $Sobrescribir
            try { $respuesta = Invoke-OperacionSsm 'PutParameter' $cuerpo $credencial }
            finally { [Array]::Clear($cuerpo, 0, $cuerpo.Length) }
            if (-not $respuesta.Correcto) { throw "No se guardó $ruta : $($respuesta.Codigo)" }
            Write-Host "Guardado  $ruta"
        }
    }
    finally { $credencial.Clear() }
}

# Las variables del proceso tienen prioridad sobre frontend/.env, que conserva la llave anterior.
function Build-FrontendMp([string] $LlavePublica, [string] $Destino, [string] $BaseApi) {
    $raiz = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
    $variables = @{ VITE_API_URL = $BaseApi; VITE_MP_PUBLIC_KEY = $LlavePublica; VITE_MP_MODO_PRUEBA = 'true'; VITE_NOMINATIM_EMAIL = '' }
    $anteriores = @{}
    foreach ($n in $variables.Keys) { $anteriores[$n] = [Environment]::GetEnvironmentVariable($n); [Environment]::SetEnvironmentVariable($n, $variables[$n]) }
    Push-Location -LiteralPath (Join-Path $raiz 'frontend')
    try {
        npx --no-install vite build --mode public --outDir $Destino --emptyOutDir | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'La compilación del frontend falló.' }
    }
    finally {
        Pop-Location
        foreach ($n in $anteriores.Keys) { [Environment]::SetEnvironmentVariable($n, $anteriores[$n]) }
    }
    $paquete = (Get-ChildItem -LiteralPath (Join-Path $Destino 'assets') -Filter '*.js' | Get-Content -Raw) -join ''
    $claves = @([regex]::Matches($paquete, '(?:APP_USR|TEST)-[0-9a-f]{8}-[0-9a-f-]{20,}') | ForEach-Object Value | Sort-Object -Unique)
    if (-not $paquete.Contains($LlavePublica) -or @($claves | Where-Object { $_ -cne $LlavePublica }).Count) {
        throw 'El paquete compilado no contiene exactamente la llave pública nueva.'
    }
    Write-Host "Frontend compilado en $Destino"
}

function Invoke-ActivacionSandbox([hashtable] $Opciones) {
    $credencial = Read-CredencialMp $Opciones.PermitirPrefijoTest.IsPresent
    try {
        Test-SandboxMercadoPago $credencial.Publica $credencial.Token
        Save-TokenMp $credencial.Token $Opciones.Rotar.IsPresent
        Build-FrontendMp $credencial.Publica $Opciones.Salida $Opciones.Api
    }
    finally { $credencial.Token.Dispose() }
    Write-Host 'LISTO: sandbox comprobado, token en SSM y frontend compilado. Falta desplegar web y worker y publicar el frontend.'
}

# Al cargarse con punto (pruebas) solo define las funciones.
if ($MyInvocation.InvocationName -eq '.') { return }
Set-PSDebug -Off
Invoke-ActivacionSandbox $opciones
