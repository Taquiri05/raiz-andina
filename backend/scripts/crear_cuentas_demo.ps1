#Requires -Version 7.0
<#
.SYNOPSIS
    Crea las cinco cuentas de demostración de la exposición mediante la API pública y guarda sus claves en SSM.

.DESCRIPTION
    Usa el SUPER_ADMIN de demostración ya guardado en SSM para llamar a POST /api/usuarios. Las contraseñas se
    generan en memoria, se guardan como SecureString ANTES de crear las cuentas y nunca se imprimen ni pasan por
    argumentos o archivos. Si una cuenta ya existe no se modifica. Al repetirlo reutiliza las contraseñas guardadas y
    solo crea lo que falte. Termina verificando los cinco inicios de sesión. Consultar: ver_cuentas_demo.ps1.
#>
[CmdletBinding()]
param(
    [string] $ParametroNuevo = '/raiz-andina/pc4/demo-accounts/20261130',
    [string] $ParametroAnterior = '/raiz-andina/pc4/demo-accounts/20261129',
    [string[]] $Bases = @('https://api.raiz-andina.com', 'https://dl9cymohxfjxq.cloudfront.net'),
    # Desactiva (no elimina) la cuenta de Cocina de demostración anterior si ocupa el cupo de la sede.
    [switch] $ReemplazarCocina,
    [string] $Perfil = 'raiz-andina',
    [string] $Region = 'us-east-2'
)

$opciones = @{ Nuevo = $ParametroNuevo; Anterior = $ParametroAnterior; Bases = $Bases; ReemplazarCocina = $ReemplazarCocina.IsPresent }
. (Join-Path $PSScriptRoot 'ver_cuentas_demo.ps1') -Perfil $Perfil -Region $Region
. (Join-Path $PSScriptRoot 'guardar_secretos_ssm.ps1') -Perfil $Perfil -Region $Region
$ErrorActionPreference = 'Stop'

$Definicion = @(
    @{ rol = 'SUPER_ADMIN'; email = 'superadmin@raiz-andina.com'; nombre = 'Demo Super Admin'; conSede = $false }
    @{ rol = 'ADMIN_SEDE'; email = 'admin@raiz-andina.com'; nombre = 'Demo Admin de Sede'; conSede = $true }
    @{ rol = 'MOZO'; email = 'mozo@raiz-andina.com'; nombre = 'Demo Mozo'; conSede = $true }
    @{ rol = 'COCINA'; email = 'cocina@raiz-andina.com'; nombre = 'Demo Cocina'; conSede = $true }
    @{ rol = 'CLIENTE'; email = 'cliente@raiz-andina.com'; nombre = 'Demo Cliente'; conSede = $false }
)

# Palabras cortas, sin tildes ni eñes, para poder escribirlas a mano.
$Palabras = @(('alba alga amor anca arco arena aroma asado aula ave azul balsa banco barro beso bola bosque brasa brisa bruma ' +
    'cabra cacao cafe caja cala calle campo canela canto capa carta casa cedro cena cerro cesta cielo cima cinta ciudad ' +
    'clave clima cobre coco cola comida copa coral corte costa crema cruz cuadro cubo cuenca cueva danza dato dedo delta ' +
    'disco dulce duna eco faro feria fiesta fila flauta flor foca foto fresa fruta fuego fuente gallo ganso gato gema ' +
    'globo gota grano grillo grupo guante harina haz hielo hierba higo hilo hoja horno hueso huevo humo isla jardin ' +
    'jarra joya juego jugo junco lago lana lanza lata laurel leche lente letra libro lima limon lino lirio llama llave ' +
    'lluvia lobo loma loro luna lupa luz madera maiz mango mano manta mapa mar marco masa mate melon menta mesa metal ' +
    'miel mimbre molino monte mora mosca motor mundo muro museo musgo nave nido niebla nieve noche nogal nota nube nudo ' +
    'nuez ola olivo olla onda oro oso oveja pala palma pampa pan panal papa parque paso pasto pato pavo paz pecan pera ' +
    'perla pez piano piedra pino pintura piso pista plato playa plaza pluma polen polvo pomelo portal poste pozo prado ' +
    'puente puerta puerto pulpo puma punto queso quinua radio rama rana rayo red reja reloj remo reno rio risa roble ' +
    'roca rocio rojo rosa rueda ruta sabor saco sal salsa sapo seda selva sello semilla senda sierra signo silla sol ' +
    'sombra sopa suelo surco tabla taller tambo tapa tarde taza techo tela tema templo tierra tigre tinta toldo toro ' +
    'torre torta trazo tren trigo trineo trino trono trucha tuna turno uva vaca vaina valle vapor vara vaso vega vela ' +
    'veleta vena venta verano verde vereda viento vino viola vista volcan yema yeso yuca zafiro zorro zumo') -split ' ' |
    Sort-Object -Unique)

function New-ContrasenaDemo {
    $partes = foreach ($i in 1..4) { $Palabras[[System.Security.Cryptography.RandomNumberGenerator]::GetInt32($Palabras.Count)] }
    $partes = @($partes)
    $partes[0] = $partes[0].Substring(0, 1).ToUpperInvariant() + $partes[0].Substring(1)
    ($partes -join '-') + '-' + [System.Security.Cryptography.RandomNumberGenerator]::GetInt32(10, 100)
}

# Solicitud JSON a la API. Los secretos viajan solo en el cuerpo o la cabecera HTTPS.
function Send-SolicitudApi([string] $Metodo, [string] $Url, [string] $Cuerpo, [string] $Token) {
    $manejador = [System.Net.Http.HttpClientHandler]::new()
    $manejador.AllowAutoRedirect = $false
    $cliente = [System.Net.Http.HttpClient]::new($manejador)
    $cliente.Timeout = [TimeSpan]::FromSeconds(40)
    try {
        $mensaje = [System.Net.Http.HttpRequestMessage]::new([System.Net.Http.HttpMethod]::new($Metodo), $Url)
        if ($Cuerpo) { $mensaje.Content = [System.Net.Http.StringContent]::new($Cuerpo, [System.Text.Encoding]::UTF8, 'application/json') }
        if ($Token) { $mensaje.Headers.Authorization = [System.Net.Http.Headers.AuthenticationHeaderValue]::new('Bearer', $Token) }
        $respuesta = $cliente.SendAsync($mensaje).GetAwaiter().GetResult()
        $texto = $respuesta.Content.ReadAsStringAsync().GetAwaiter().GetResult()
        $datos = $null
        try { $datos = $texto | ConvertFrom-Json -AsHashtable -Depth 10 -NoEnumerate } catch { Write-Verbose 'Respuesta sin JSON.' }
        @{ Estado = [int] $respuesta.StatusCode; Datos = $datos }
    }
    finally { $cliente.Dispose() }
}

function Select-BaseApi([string[]] $Candidatas) {
    foreach ($base in $Candidatas) {
        try { if ((Send-SolicitudApi 'GET' "$base/api/health/ready" '' '').Estado -eq 200) { return $base } }
        catch { Write-Verbose "$base no responde." }
    }
    throw 'La API pública no responde.'
}

function Connect-Cuenta([string] $Base, [string] $Correo, [string] $Clave) {
    $r = Send-SolicitudApi 'POST' "$Base/api/auth/login" (@{ email = $Correo; password = $Clave } | ConvertTo-Json -Compress) ''
    if ($r.Estado -ne 200) { return @{ Estado = $r.Estado } }
    @{ Estado = 200; Token = $r.Datos['access_token']; Refresco = $r.Datos['refresh_token']; Usuario = $r.Datos['usuario'] }
}

function Disconnect-Cuenta([string] $Base, $Sesion) {
    $null = Send-SolicitudApi 'POST' "$Base/api/auth/logout" (@{ refresh_token = $Sesion.Refresco } | ConvertTo-Json -Compress) $Sesion.Token
}

# $null si el parámetro no existe.
function Get-CuentaGuardada([string] $Nombre) {
    $existe = & aws ssm describe-parameters --parameter-filters "Key=Name,Values=$Nombre" --query 'length(Parameters)' `
        --output text --profile $Perfil --region $Region --no-cli-pager
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo consultar SSM.' }
    if ("$existe".Trim() -eq '0') { return $null }
    $script:Parametro = $Nombre
    @(Get-CuentaDemo)
}

function Save-CuentaDemo([string] $Nombre, [object[]] $Cuentas) {
    $json = @{ accounts = @($Cuentas | ForEach-Object { @{ rol = $_.Rol; email = $_.Correo; password = $_.Clave } }) } |
        ConvertTo-Json -Depth 4 -Compress
    $seguro = [securestring]::new()
    foreach ($letra in $json.ToCharArray()) { $seguro.AppendChar($letra) }
    $credencial = Get-CredencialAws
    $cuerpo = Get-CuerpoPutParameter $Nombre $seguro $false
    try {
        $r = Invoke-OperacionSsm 'PutParameter' $cuerpo $credencial
        if (-not $r.Correcto) { throw "No se guardó el parámetro: $($r.Codigo). No se creó ninguna cuenta." }
    }
    finally { [Array]::Clear($cuerpo, 0, $cuerpo.Length); $credencial.Clear(); $seguro.Dispose() }
}

function Invoke-CuentaDemo([hashtable] $Opciones) {
    $base = Select-BaseApi $Opciones.Bases
    Write-Host "API: $base"
    $guardadas = Get-CuentaGuardada $Opciones.Nuevo
    $anteriores = Get-CuentaGuardada $Opciones.Anterior
    $superAnterior = @($anteriores | Where-Object Rol -eq 'SUPER_ADMIN') | Select-Object -First 1
    if (-not $superAnterior) { throw 'No hay un SUPER_ADMIN de demostración anterior para crear usuarios.' }
    $admin = Connect-Cuenta $base $superAnterior.Correo $superAnterior.Clave
    if ($admin.Estado -ne 200) { throw "No se pudo iniciar sesión con el administrador existente (HTTP $($admin.Estado))." }
    try {
        $lista = Send-SolicitudApi 'GET' "$base/api/usuarios" '' $admin.Token
        if ($lista.Estado -ne 200) { throw "No se pudo listar usuarios (HTTP $($lista.Estado))." }
        $usuarios = @($lista.Datos)
        $existentes = @($usuarios | ForEach-Object { "$($_['email'])".ToLowerInvariant() })
        $correoAdminSede = @($anteriores | Where-Object Rol -eq 'ADMIN_SEDE' | ForEach-Object { $_.Correo.ToLowerInvariant() })
        $referencia = @($usuarios | Where-Object { "$($_['email'])".ToLowerInvariant() -in $correoAdminSede }) | Select-Object -First 1
        if (-not $referencia -or -not $referencia['sede_id']) { throw 'No pude determinar la sede de demostración.' }
        $sede = $referencia['sede_id']
        Write-Host "Sede para ADMIN_SEDE, MOZO y COCINA: $sede"

        if (-not $guardadas) {
            $ocupados = @($Definicion | Where-Object { $_.email -in $existentes } | ForEach-Object { $_.email })
            if ($ocupados) { throw "Ya existen estas cuentas y no se modifican: $($ocupados -join ', ')" }
            $guardadas = @($Definicion | ForEach-Object { [pscustomobject]@{ Rol = $_.rol; Correo = $_.email; Clave = New-ContrasenaDemo } })
            Save-CuentaDemo $Opciones.Nuevo $guardadas
            Write-Host "Credenciales guardadas en $($Opciones.Nuevo)"
        }
        $rechazadas = @{}
        $desactivada = $null
        if ($Opciones.ReemplazarCocina -and 'cocina@raiz-andina.com' -notin $existentes) {
            $correoCocina = @($anteriores | Where-Object Rol -eq 'COCINA' | ForEach-Object { $_.Correo.ToLowerInvariant() })
            $activas = @($usuarios | Where-Object { $_['rol'] -ceq 'COCINA' -and $_['sede_id'] -eq $sede -and $_['activo'] })
            if ($activas.Count -ne 1 -or "$($activas[0]['email'])".ToLowerInvariant() -notin $correoCocina) {
                throw 'La Cocina activa de la sede no es la cuenta de demostración anterior: no se cambia nada.'
            }
            $desactivada = $activas[0]['id']
            $r = Send-SolicitudApi 'PATCH' "$base/api/usuarios/$desactivada/estado" '{"activo":false}' $admin.Token
            if ($r.Estado -ne 200) { throw "No se pudo desactivar la Cocina anterior (HTTP $($r.Estado))." }
            Write-Host "Desactivada (no eliminada) la Cocina anterior, usuario id $desactivada"
        }
        foreach ($d in $Definicion) {
            if ($d.email -in $existentes) { Write-Host "Ya existe   $($d.email)"; continue }
            $cuenta = $guardadas | Where-Object Correo -eq $d.email | Select-Object -First 1
            if (-not $cuenta) { throw "El parámetro no tiene la clave de $($d.email)." }
            $cuerpo = @{ nombre = $d.nombre; email = $d.email; password = $cuenta.Clave; rol = $d.rol
                sede_id = ($d.conSede ? $sede : $null) } | ConvertTo-Json -Compress
            $r = Send-SolicitudApi 'POST' "$base/api/usuarios" $cuerpo $admin.Token
            if ($r.Estado -ne 201 -and $d.rol -eq 'COCINA' -and $desactivada) {
                # La sede no debe quedarse sin Cocina: se revierte la desactivación.
                $v = Send-SolicitudApi 'PATCH' "$base/api/usuarios/$desactivada/estado" '{"activo":true}' $admin.Token
                Write-Host "No se creó la Cocina nueva; reactivación de la anterior: HTTP $($v.Estado)"
            }
            if ($r.Estado -eq 409) {
                # Regla de negocio (por ejemplo, una sola Cocina activa por sede): no se altera ninguna cuenta.
                $rechazadas[$d.email] = "$($r.Datos['error'])"
                Write-Host "NO creada   $($d.email)  : $($rechazadas[$d.email])"
                continue
            }
            if ($r.Estado -ne 201) {
                $campos = if ($r.Datos -is [System.Collections.IDictionary]) { "$($r.Datos['error']) $($r.Datos['codigo'])" } else { '' }
                throw "No se creó $($d.email): HTTP $($r.Estado) $campos"
            }
            Write-Host "Creada      $($d.email)  ($($d.rol))"
        }
    }
    finally { Disconnect-Cuenta $base $admin }

    $fallos = 0
    foreach ($d in $Definicion) {
        if ($rechazadas.ContainsKey($d.email)) { $fallos++; Write-Host ("PEND.  {0,-12} {1}" -f $d.rol, $d.email); continue }
        $cuenta = $guardadas | Where-Object Correo -eq $d.email | Select-Object -First 1
        $s = Connect-Cuenta $base $cuenta.Correo $cuenta.Clave
        $bien = $s.Estado -eq 200 -and $s.Usuario['rol'] -ceq $d.rol -and
            "$($s.Usuario['sede_id'])" -eq "$($d.conSede ? $sede : $null)"
        if (-not $bien) { $fallos++ }
        Write-Host ("{0,-6} {1,-12} {2,-28} HTTP {3} sede {4}" -f ($bien ? 'OK' : 'FALLO'), $d.rol, $d.email, $s.Estado,
            ($s.Estado -eq 200 ? "$($s.Usuario['sede_id'])" : '-'))
        if ($s.Estado -eq 200) { Disconnect-Cuenta $base $s }
    }
    if ($fallos) { throw "$fallos de las cinco cuentas quedan pendientes o no inician sesión." }
    Write-Host 'RESULTADO: CUMPLE. Los cinco inicios de sesión funcionan.'
}

# Al cargarse con punto (pruebas) solo define las funciones.
if ($MyInvocation.InvocationName -eq '.') { return }
Set-PSDebug -Off
Invoke-CuentaDemo $opciones
