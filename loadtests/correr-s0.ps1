# S0 (prueba de humo de carga), configuracion A. Compatible con Windows PowerShell 5.1.
# Levanta SOLO el entorno de carga (proyecto raiz-andina-carga, base raiz_andina_e2e) y guarda un borrador en
# loadtests/resultados/<fecha>-S0-A. No imprime claves ni las escribe en archivos. Ver loadtests/README.md.
# Codigo de salida: el de Locust (0 sin fallos, 1 con peticiones fallidas, 2 detenido por la barrera o por datos),
# o 1 si falla cualquier otro paso.

$ErrorActionPreference = "Stop"

$HostApi = "http://127.0.0.1:5000"
$ArchivoEnv = "loadtests/.env"
$VersionLocust = "2.44.4"

function Write-Paso([string]$Texto) {
    Write-Host ""
    Write-Host "== $Texto ==" -ForegroundColor Cyan
}

# Ejecuta un programa externo y decide el exito SOLO por su codigo de salida: en PowerShell 5.1, lo que docker o pip
# escriben en stderr no debe detener el script.
function Invoke-Paso {
    param([string]$Nombre, [string]$Programa, [string[]]$Argumentos)
    Write-Paso $Nombre
    $ErrorActionPreference = "Continue"
    & $Programa @Argumentos
    $codigo = $LASTEXITCODE
    if ($codigo -ne 0) { throw "Fallo el paso '$Nombre' (codigo de salida $codigo)." }
}

function Find-Python {
    foreach ($nombre in @("py", "python")) {
        $orden = Get-Command $nombre -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($null -eq $orden) { continue }
        $ErrorActionPreference = "Continue"
        & $orden.Source -c "import sys" 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { return $orden.Source }
    }
    throw "No se encontro un interprete de Python funcional ('py' ni 'python'). Instala Python o agregalo al PATH."
}

# Usa 'locust' del PATH solo si es la version fijada; en otro caso, '<python> -m locust'.
function Find-Locust([string]$Python) {
    $orden = Get-Command locust -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($null -ne $orden) {
        $ErrorActionPreference = "Continue"
        $version = (& $orden.Source --version 2>$null) -join " "
        if ($version -match [regex]::Escape($VersionLocust)) {
            return @{ Programa = $orden.Source; Previos = @() }
        }
    }
    return @{ Programa = $Python; Previos = @("-m", "locust") }
}

function ConvertTo-TextoPlano([System.Security.SecureString]$Seguro) {
    $puntero = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($Seguro)
    try { return [System.Runtime.InteropServices.Marshal]::PtrToStringBSTR($puntero) }
    finally { [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($puntero) }
}

function Read-Clave([string]$Mensaje) {
    $seguro = Read-Host $Mensaje -AsSecureString
    if ($seguro.Length -eq 0) { throw "La clave no puede quedar vacia." }
    return ConvertTo-TextoPlano $seguro
}

function Test-Docker {
    if (-not (Get-Command docker -CommandType Application -ErrorAction SilentlyContinue)) {
        throw "No se encontro 'docker' en el PATH. Instala Docker Desktop."
    }
    $ErrorActionPreference = "Continue"
    $servidor = (& docker info --format "{{.ServerVersion}}" 2>$null) -join ""
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($servidor)) {
        throw "Docker Desktop no esta iniciado ('docker info' no responde). Inicialo y vuelve a ejecutar."
    }
}

function Test-PuertoLibre {
    if (Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue) {
        throw "El puerto 5000 esta ocupado. Cierra el proceso que lo usa (o apaga un entorno de carga anterior: ver 'Al terminar' en loadtests/README.md)."
    }
}

function Test-Corriente {
    try {
        Add-Type -AssemblyName System.Windows.Forms
        if ([System.Windows.Forms.SystemInformation]::PowerStatus.PowerLineStatus -ne "Online") {
            Write-Warning "La laptop no esta conectada a la corriente (o no se pudo confirmar). Los resultados no seran comparables."
        }
    }
    catch {
        Write-Warning "No se pudo comprobar la alimentacion. Verifica que la laptop este conectada a la corriente."
    }
}

# Solo comprueba existencia y marcadores (respuesta si/no): nunca muestra el contenido del archivo.
function Test-ArchivoEnv {
    if (-not (Test-Path -LiteralPath $ArchivoEnv)) {
        Copy-Item -LiteralPath "loadtests/.env.example" -Destination $ArchivoEnv
        throw "Se creo $ArchivoEnv a partir del ejemplo. Editalo, reemplaza los marcadores <...> (contrasena de MySQL solo con letras y numeros) y vuelve a ejecutar."
    }
    if (Select-String -LiteralPath $ArchivoEnv -Pattern '^\s*[A-Za-z_]\w*\s*=.*<[^>]*>' -Quiet) {
        throw "Quedan marcadores <...> sin reemplazar en $ArchivoEnv. Editalo y vuelve a ejecutar."
    }
}

function Wait-ApiDeCarga {
    Write-Paso "Esperar /api/health (database=raiz_andina_e2e)"
    $salud = $null
    foreach ($intento in 1..60) {
        try {
            $salud = Invoke-RestMethod -Uri "$HostApi/api/health" -TimeoutSec 5
            break
        }
        catch { Start-Sleep -Seconds 2 }
    }
    if ($null -eq $salud) { throw "La API no respondio a tiempo. Revisa los contenedores con 'docker ps -a'." }
    if ($salud.database -ne "raiz_andina_e2e") { throw "La API no informa database=raiz_andina_e2e: no se escribe ni se prueba nada." }
    Write-Host "API de carga lista."
}

# Espera conexiones TCP reales: durante la inicializacion de un volumen nuevo el healthcheck pasa con un servidor
# temporal que no escucha en TCP. La contrasena se usa dentro del contenedor: no se imprime ni sale de el.
function Wait-MySqlTcp([string[]]$Compose, [int]$Segundos = 120) {
    Write-Paso "Esperar conexiones TCP de MySQL (hasta $Segundos s)"
    $consulta = 'MYSQL_PWD=$MYSQL_PASSWORD; export MYSQL_PWD; echo ''SELECT 1'' | mysql --protocol=TCP --host=127.0.0.1 --user=$MYSQL_USER raiz_andina_e2e'
    $argumentos = $Compose + @("exec", "-T", "mysql", "sh", "-c", $consulta)
    $limite = (Get-Date).AddSeconds($Segundos)
    $ErrorActionPreference = "Continue"
    while ((Get-Date) -lt $limite) {
        & docker @argumentos 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) {
            Write-Host "MySQL acepta conexiones TCP."
            return
        }
        Start-Sleep -Seconds 3
    }
    throw "MySQL no acepto conexiones TCP en $Segundos s. Revisa el contenedor; si el volumen se creo con otra contrasena que la actual de loadtests/.env, ver 'docker compose down -v' en loadtests/README.md."
}

# Codigo de salida del contenedor migrate, o $null si no existe.
function Get-CodigoMigrate([string[]]$Compose) {
    $ErrorActionPreference = "Continue"
    $id = ((& docker @Compose ps -a -q migrate 2>$null) -join "").Trim()
    if (-not $id) { return $null }
    $codigo = ((& docker inspect --format "{{.State.ExitCode}}" $id 2>$null) -join "").Trim()
    if ($LASTEXITCODE -ne 0 -or -not $codigo) { return $null }
    return [int]$codigo
}

# Ultimos renglones del log de migrate, ocultando cadenas de conexion y valores que parezcan claves.
function Show-LogMigrate([string[]]$Compose) {
    $ErrorActionPreference = "Continue"
    Write-Host "---- Ultimos 30 renglones del log de migrate ----"
    & docker @Compose logs --no-log-prefix --tail 30 migrate 2>&1 | ForEach-Object {
        $linea = "$_" -replace '://[^/\s]*@', '://***@'
        $linea = $linea -replace '(?i)((password|passwd|pwd|secret|token)\w*[''"]?\s*[=:]\s*)\S+', '$1***'
        $linea -replace '(?i)(identified by\s+)\S+', '$1***'
    } | Out-Host
}

# 'up' del backend y el worker (ejecuta antes migrate). Si falla por migrate, reintenta hasta 3 veces.
function Start-BackendConReintentos([string[]]$Compose, [string]$Nombre) {
    $reintentos = 3
    $ErrorActionPreference = "Continue"
    foreach ($intento in 0..$reintentos) {
        Write-Paso $Nombre
        & docker @Compose up -d backend worker
        $codigo = $LASTEXITCODE
        if ($codigo -eq 0) { return }
        $codigoMigrate = Get-CodigoMigrate $Compose
        if ($null -eq $codigoMigrate -or $codigoMigrate -eq 0) {
            throw "Fallo el paso '$Nombre' (codigo de salida $codigo) y no se debe a migrate."
        }
        if ($intento -lt $reintentos) {
            Write-Warning "migrate fallo (codigo $codigoMigrate). Reintento $($intento + 1) de $reintentos en 10 s."
            Start-Sleep -Seconds 10
        }
    }
    Show-LogMigrate $Compose
    throw "Fallo el paso '$Nombre': migrate sigue fallando tras $reintentos reintentos."
}

$codigoFinal = 1
$muestreo = $null
Push-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
try {
    # Variables heredadas de otra corrida podrian cambiar el comportamiento de la prueba.
    Remove-Item -Path Env:\LOADTEST_* -ErrorAction SilentlyContinue

    Write-Paso "Comprobaciones previas"
    Test-Docker
    Test-PuertoLibre
    Test-Corriente
    Test-ArchivoEnv
    $python = Find-Python
    Write-Host "Python: $python"

    Invoke-Paso "Instalar dependencias de carga" $python @("-m", "pip", "install", "-r", "loadtests/requirements.txt")
    $locust = Find-Locust $python

    $dc = @("compose", "-p", "raiz-andina-carga", "--env-file", $ArchivoEnv, "-f", "docker-compose.yml", "-f", "loadtests/docker-compose.carga.yml")
    Invoke-Paso "Construir la imagen" "docker" ($dc + @("build", "backend"))
    Invoke-Paso "Levantar MySQL" "docker" ($dc + @("up", "-d", "mysql"))
    Wait-MySqlTcp $dc
    Start-BackendConReintentos $dc "Levantar backend y worker"
    Wait-ApiDeCarga
    Invoke-Paso "Semilla base" "docker" ($dc + @("--profile", "seed", "run", "--rm", "seed"))
    Invoke-Paso "Datos de carga" "docker" ($dc + @("--profile", "datos", "run", "--rm", "datos-carga"))

    Write-Paso "Claves de las cuentas de la semilla (backend/seed.py)"
    $env:LOADTEST_KDS_EMAILS = "cocina.sede1@raizandina.pe,cocina.sede2@raizandina.pe,cocina.sede3@raizandina.pe"
    $env:LOADTEST_KDS_PASSWORD = Read-Clave "Clave de cocina"
    $env:LOADTEST_ADMIN_EMAIL = "superadmin@raizandina.pe"
    $env:LOADTEST_ADMIN_PASSWORD = Read-Clave "Clave de superadministrador"
    $env:LOADTEST_PROCESOS = "1"

    $corrida = "$(Get-Date -Format 'yyyyMMdd-HHmm')-S0-A"
    $carpeta = "loadtests/resultados/$corrida"
    New-Item -ItemType Directory -Force -Path $carpeta | Out-Null
    $env:LOADTEST_CORRIDA = $corrida
    $env:LOADTEST_SALIDA = (Resolve-Path -LiteralPath $carpeta).Path

    Invoke-Paso "Metricas de cache antes" $python @("loadtests/verificar_corrida.py", "cache", "--salida", "$carpeta/cache_antes.json")

    Write-Paso "Muestreo de recursos en segundo plano"
    $muestreo = Start-Job -ScriptBlock {
        param($raiz, $interprete, $destino)
        Set-Location -LiteralPath $raiz
        & $interprete loadtests/muestrear_recursos.py --salida "$destino/recursos.csv" --duracion 150
        if ($LASTEXITCODE -ne 0) { throw "El muestreo termino con codigo $LASTEXITCODE." }
    } -ArgumentList (Get-Location).Path, $python, $carpeta

    Write-Paso "S0: 20 usuarios durante 2 minutos"
    $argumentosLocust = $locust.Previos + @(
        "-f", "loadtests/locustfile.py", "--host", $HostApi, "--headless", "-u", "20", "-r", "5", "-t", "2m",
        "--csv", "$carpeta/locust", "--csv-full-history", "--html", "$carpeta/reporte.html",
        "--logfile", "$carpeta/consola.txt"
    )
    $programaLocust = $locust.Programa
    $ErrorActionPreference = "Continue"
    & $programaLocust @argumentosLocust
    $codigoLocust = $LASTEXITCODE
    $ErrorActionPreference = "Stop"
    Write-Host "Codigo de salida de Locust: $codigoLocust"

    # Desde aqui se intenta guardar toda la evidencia aunque algun paso falle.
    $fallosPosteriores = 0
    if (-not (Wait-Job -Job $muestreo -Timeout 200)) {
        Write-Warning "El muestreo de recursos no termino a tiempo."
        $fallosPosteriores++
    }
    try { Receive-Job -Job $muestreo -ErrorAction Stop }
    catch {
        Write-Warning "Muestreo de recursos: $($_.Exception.Message)"
        $fallosPosteriores++
    }
    try { Invoke-Paso "Metricas de cache despues" $python @("loadtests/verificar_corrida.py", "cache", "--salida", "$carpeta/cache_despues.json") }
    catch {
        Write-Warning $_.Exception.Message
        $fallosPosteriores++
    }
    try { Invoke-Paso "Resumen de la corrida" $python @("loadtests/verificar_corrida.py", "resumen", "--carpeta", $carpeta, "--corrida", $corrida) }
    catch {
        Write-Warning $_.Exception.Message
        $fallosPosteriores++
    }

    Write-Host ""
    Write-Host "Resultados (borrador, sin versionar): $carpeta"
    Write-Host "El entorno de carga sigue levantado; para apagarlo ver 'Al terminar' en loadtests/README.md."
    $codigoFinal = $codigoLocust
    if ($codigoFinal -eq 0 -and $fallosPosteriores -gt 0) { $codigoFinal = 1 }
}
catch {
    Write-Host ""
    Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
    $codigoFinal = 1
}
finally {
    if ($null -ne $muestreo) { Remove-Job -Job $muestreo -Force -ErrorAction SilentlyContinue }
    Remove-Item -Path Env:\LOADTEST_* -ErrorAction SilentlyContinue
    Pop-Location
}
exit $codigoFinal
