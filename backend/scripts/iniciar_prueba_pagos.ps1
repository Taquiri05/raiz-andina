#Requires -Version 7.0
<#
.SYNOPSIS
    Levanta backend y frontend locales contra raiz_andina_e2e para probar pagos en el sandbox de Mercado Pago.

.DESCRIPTION
    Inicia dos trabajos de PowerShell (prueba-api y prueba-web) que viven mientras la terminal siga abierta.
    No continúa si GET /api/health no confirma exactamente la base raiz_andina_e2e. No reinicia ni siembra bases.
    La API escucha solo en 127.0.0.1. Con -Detener termina los trabajos.
#>
[CmdletBinding()]
param([switch] $Detener)

$ErrorActionPreference = 'Stop'
$raiz = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)

function Stop-PruebaPagos {
    Get-Job -Name 'prueba-api', 'prueba-web' -ErrorAction SilentlyContinue | Remove-Job -Force
}

if ($Detener) {
    Stop-PruebaPagos
    'Entorno de prueba detenido.'
    return
}

Stop-PruebaPagos
if (Get-NetTCPConnection -LocalPort 5000, 5173 -State Listen -ErrorAction SilentlyContinue) {
    throw 'Los puertos 5000 o 5173 están ocupados. Cierra el backend o frontend que ya esté corriendo.'
}

$null = Start-Job -Name 'prueba-api' -ArgumentList $raiz -ScriptBlock {
    param($raiz)
    Set-Location -LiteralPath (Join-Path $raiz 'backend')
    $codigo = "import os; os.environ.update(DB_NAME_OVERRIDE='raiz_andina_e2e', USE_FAKE_REDIS='1', SOCKETIO_MESSAGE_QUEUE=''); from app import create_app; from app.extensions import socketio; socketio.run(create_app('development'), host='127.0.0.1', port=5000, allow_unsafe_werkzeug=True, use_reloader=False)"
    & '.\venv\Scripts\python.exe' -c $codigo
}

$salud = $null
foreach ($intento in 1..40) {
    Start-Sleep -Seconds 1
    try { $salud = Invoke-RestMethod -Uri 'http://127.0.0.1:5000/api/health' -TimeoutSec 3; break }
    catch { Write-Verbose "La API aún no responde ($intento)." }
}
if ($null -eq $salud -or $salud.database -cne 'raiz_andina_e2e') {
    Get-Job -Name 'prueba-api' | Stop-Job
    throw 'La API no confirma raiz_andina_e2e. Revisa Receive-Job -Name prueba-api -Keep (sin compartir datos sensibles).'
}

$null = Start-Job -Name 'prueba-web' -ArgumentList $raiz -ScriptBlock {
    param($raiz)
    Set-Location -LiteralPath (Join-Path $raiz 'frontend')
    $env:VITE_API_URL = 'http://localhost:5000/api'
    $env:VITE_MP_MODO_PRUEBA = 'true'
    npm run dev -- --port 5173 --strictPort
}

$web = $false
foreach ($intento in 1..40) {
    Start-Sleep -Seconds 1
    try { $null = Invoke-WebRequest -Uri 'http://localhost:5173' -TimeoutSec 3; $web = $true; break }
    catch { Write-Verbose "El frontend aún no responde ($intento)." }
}
if (-not $web) { throw 'El frontend no respondió. Revisa Receive-Job -Name prueba-web -Keep.' }

'API conectada a raiz_andina_e2e y frontend listo en http://localhost:5173'
'Para terminar, ejecuta este mismo script con -Detener.'
