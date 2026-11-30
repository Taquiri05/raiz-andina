#Requires -Version 7.0
<#
.SYNOPSIS
    Consulta en tu terminal las cuentas de demostración guardadas como SecureString en AWS SSM.

.DESCRIPTION
    Solo lectura (ssm:GetParameter). Muestra rol y correo. La contraseña se copia al portapapeles al elegir el
    número de la cuenta, sin escribirla en pantalla; al salir se vacía el portapapeles. Con -Mostrar también se
    imprime (no usar con la pantalla compartida). No inicia sesión, no cambia contraseñas ni escribe archivos.
.EXAMPLE
    ./backend/scripts/ver_cuentas_demo.ps1
#>
[CmdletBinding()]
param(
    [switch] $Mostrar,
    [string] $Parametro = '/raiz-andina/pc4/demo-accounts/20261130',
    [ValidatePattern('^[A-Za-z0-9_.-]+$')]
    [string] $Perfil = 'raiz-andina',
    [ValidatePattern('^[a-z]{2}-[a-z]+-\d$')]
    [string] $Region = 'us-east-2'
)

$ErrorActionPreference = 'Stop'
$RolesDemo = 'SUPER_ADMIN', 'ADMIN_SEDE', 'MOZO', 'COCINA', 'CLIENTE'

function Get-ValorParametro {
    $valor = & aws ssm get-parameter --name $Parametro --with-decryption --query 'Parameter.Value' --output text `
        --profile $Perfil --region $Region --no-cli-pager
    if ($LASTEXITCODE -ne 0) { throw "No se pudo leer el parámetro. Si la sesión venció: aws login --profile $Perfil" }
    $valor -join "`n"
}

# Reconoce cuentas en cualquier nivel del JSON: un objeto con correo y contraseña; el rol sale de su campo o de la clave.
function Find-Cuenta($Nodo, [string] $Etiqueta) {
    if ($Nodo -is [System.Collections.IDictionary]) {
        $correo = $null; $clave = $null; $rol = $null
        foreach ($nombre in @($Nodo.Keys)) {
            $dato = $Nodo[$nombre]
            if ($dato -isnot [string]) { continue }
            if ($nombre -match '^(password|contrase(n|ñ)a|clave|pass)$') { $clave = $dato }
            elseif ($nombre -match '^(email|correo|usuario|user)$') { $correo = $dato }
            elseif ($nombre -match '^(rol|role)$') { $rol = $dato }
        }
        if ($correo -and $clave) {
            return [pscustomobject]@{ Rol = ($rol ? $rol : $Etiqueta).ToUpperInvariant(); Correo = $correo; Clave = $clave }
        }
        foreach ($nombre in @($Nodo.Keys)) { Find-Cuenta $Nodo[$nombre] ([string] $nombre) }
    }
    elseif ($Nodo -is [System.Collections.IEnumerable] -and $Nodo -isnot [string]) {
        foreach ($elemento in $Nodo) { Find-Cuenta $elemento $Etiqueta }
    }
}

function Get-CuentaDemo {
    $texto = Get-ValorParametro
    try { $datos = $texto | ConvertFrom-Json -AsHashtable -Depth 10 }
    catch { throw 'El parámetro no contiene JSON. Revísalo en la consola de AWS (Systems Manager, Parameter Store).' }
    $cuentas = @(Find-Cuenta $datos '')
    if (-not $cuentas) { throw 'No se reconoció el formato. Revísalo en la consola de AWS (Systems Manager, Parameter Store).' }
    $cuentas | Sort-Object { $i = $RolesDemo.IndexOf($_.Rol); $i -lt 0 ? 99 : $i }
}

# Al cargarse con punto (pruebas) solo define las funciones.
if ($MyInvocation.InvocationName -eq '.') { return }

Set-PSDebug -Off
$cuentas = @(Get-CuentaDemo)
$numero = 0
$cuentas | ForEach-Object {
    $numero++
    $fila = [ordered]@{ N = $numero; Rol = $_.Rol; Correo = $_.Correo }
    if ($Mostrar) { $fila.Contrasena = $_.Clave }
    [pscustomobject] $fila
} | Format-Table -AutoSize | Out-Host
$faltan = $RolesDemo | Where-Object { $_ -notin $cuentas.Rol }
if ($faltan) { Write-Warning "No encontré en el parámetro estos roles: $($faltan -join ', ')" }
if ($Mostrar) { return }

try {
    while ($true) {
        $opcion = Read-Host 'Número de la cuenta para copiar su contraseña (Enter para salir)'
        if (-not $opcion) { break }
        $indice = 0
        if (-not [int]::TryParse($opcion, [ref] $indice) -or $indice -lt 1 -or $indice -gt $cuentas.Count) {
            Write-Host 'Número no válido.'; continue
        }
        Set-Clipboard -Value $cuentas[$indice - 1].Clave
        Write-Host "Contraseña de $($cuentas[$indice - 1].Rol) copiada. Pégala en el sitio y vuelve aquí."
    }
}
finally {
    Set-Clipboard -Value ' '
    Write-Host 'Portapapeles sobrescrito. Borra también el historial con Win + V.'
}
