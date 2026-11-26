# Ejecuta UNA etapa del plan de carga (E1, E2, E3, E4, R1 o L1) en la configuracion A o B.
# Compatible con Windows PowerShell 5.1. Requiere el entorno de carga ya levantado (loadtests/README.md o correr-s0.ps1).
#
# ATENCION: en E1, E2, E3, E4 y R1 BORRA el volumen del proyecto Compose raiz-andina-carga (solo ese) para empezar de
# una base limpia, y vuelve a sembrarla. L1 recrea los contenedores sin borrar la base.
#
# No imprime claves ni las escribe en archivos. Resultados (borrador, sin versionar):
#   loadtests/resultados/<fecha>-<etapa>-<config>[-r<n>]
# Codigo de salida: el de Locust (0 sin fallos, 1 con peticiones fallidas, 2 detenido por la barrera o por datos);
# 1 si falla cualquier otro paso.

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("E1", "E2", "E3", "E4", "R1", "L1")]
    [string]$Etapa,

    [ValidateSet("A", "B")]
    [string]$Config = "A",

    [ValidateRange(0, 99)]
    [int]$Repeticion = 0,

    # Procesos --worker para las etapas de 1000 usuarios o mas (E3 y E4).
    [ValidateRange(2, 4)]
    [int]$Workers = 4
)

$ErrorActionPreference = "Stop"
$Etapa = $Etapa.ToUpperInvariant()
$Config = $Config.ToUpperInvariant()

$HostApi = "http://127.0.0.1:5000"
$ArchivoEnv = "loadtests/.env"
$Proyecto = "raiz-andina-carga"
$VersionLocust = "2.44.4"
$UmbralCpu = 85.0          # % de un nucleo por proceso de Locust
$MuestrasSeguidas = 3      # muestras consecutivas (cada 5 s) por encima del umbral

# Duracion = tiempo total de la corrida en segundos (rampa incluida).
$Etapas = @{
    E1 = @{ Archivos = "loadtests/locustfile.py"; Opciones = @("-u", "100", "-r", "5", "-t", "620s"); Duracion = 620; Distribuida = $false; Siembra = $true
            Descripcion = "100 usuarios, rampa 5/s (20 s) y 10 min sostenidos" }
    E2 = @{ Archivos = "loadtests/locustfile.py"; Opciones = @("-u", "500", "-r", "5", "-t", "700s"); Duracion = 700; Distribuida = $false; Siembra = $true
            Descripcion = "500 usuarios, rampa 5/s (100 s) y 10 min sostenidos" }
    E3 = @{ Archivos = "loadtests/locustfile.py,loadtests/forma_e3.py"; Opciones = @(); Duracion = 1540; Distribuida = $true; Siembra = $true
            Descripcion = "200 estables (5 min), rampa 200 a 1000 en 10 min y 10 min sostenidos (forma_e3.py)" }
    E4 = @{ Archivos = "loadtests/locustfile.py,loadtests/forma_e4.py"; Opciones = @(); Duracion = 1700; Distribuida = $true; Siembra = $true
            Descripcion = "Escalones de 250 de 1000 a 2000, 5 min cada uno; corte si error > 10 % durante 1 min (forma_e4.py)" }
    R1 = @{ Archivos = "loadtests/locustfile.py"; Opciones = @("-u", "100", "-r", "5", "-t", "680s"); Duracion = 680; Distribuida = $false; Siembra = $true
            Descripcion = "ESC-07: 100 usuarios; 3 min normal, 5 min sin Redis y 3 min de recuperacion" }
    L1 = @{ Archivos = "loadtests/locustfile_login.py"; Opciones = @("-u", "1", "-r", "1", "-t", "120s"); Duracion = 120; Distribuida = $false; Siembra = $false
            Descripcion = "ESC-10: 100 intentos de login por minuto desde una IP durante 2 min" }
}
$Plan = $Etapas[$Etapa]
$NumeroWorkers = 0
if ($Plan.Distribuida) { $NumeroWorkers = $Workers }

function Write-Paso([string]$Texto) {
    Write-Host ""
    Write-Host "== $Texto ==" -ForegroundColor Cyan
}

# El exito se decide SOLO por el codigo de salida: lo que docker o pip escriben en stderr no detiene el script.
function Invoke-Paso {
    param([string]$Nombre, [string]$Programa, [string[]]$Argumentos)
    Write-Paso $Nombre
    $ErrorActionPreference = "Continue"
    & $Programa @Argumentos
    $codigo = $LASTEXITCODE
    if ($codigo -ne 0) { throw "Fallo el paso '$Nombre' (codigo de salida $codigo)." }
}

# Igual que Invoke-Paso, pero devuelve la salida estandar como lineas.
function Get-Salida {
    param([string]$Nombre, [string]$Programa, [string[]]$Argumentos)
    $ErrorActionPreference = "Continue"
    $salida = & $Programa @Argumentos 2>$null
    $codigo = $LASTEXITCODE
    if ($codigo -ne 0) { throw "Fallo el paso '$Nombre' (codigo de salida $codigo)." }
    return @($salida)
}

# Dato informativo para entorno.md: nunca detiene la corrida.
function Get-Dato([string]$Programa, [string[]]$Argumentos) {
    try { return ((Get-Salida "consulta" $Programa $Argumentos) -join " ").Trim() }
    catch { return "no disponible" }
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

function Get-Marca {
    return (Get-Date).ToString("yyyy-MM-dd hh:mm:ss tt zzz", [System.Globalization.CultureInfo]::InvariantCulture)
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

function Test-Corriente {
    try {
        Add-Type -AssemblyName System.Windows.Forms
        $estado = [string][System.Windows.Forms.SystemInformation]::PowerStatus.PowerLineStatus
    }
    catch { $estado = "Unknown" }
    if ($estado -ne "Online") {
        Write-Warning "La laptop no esta conectada a la corriente (o no se pudo confirmar). Los resultados no seran comparables."
    }
    return $estado
}

# Solo comprueba existencia y marcadores (respuesta si/no): nunca muestra el contenido del archivo.
function Test-ArchivoEnv {
    if (-not (Test-Path -LiteralPath $ArchivoEnv)) {
        throw "Falta $ArchivoEnv. Crealo desde loadtests/.env.example y levanta el entorno de carga (loadtests/README.md)."
    }
    if (Select-String -LiteralPath $ArchivoEnv -Pattern '^\s*[A-Za-z_]\w*\s*=.*<[^>]*>' -Quiet) {
        throw "Quedan marcadores <...> sin reemplazar en $ArchivoEnv. Editalo y vuelve a ejecutar."
    }
}

function Wait-ApiDeCarga([int]$Intentos = 60) {
    $salud = $null
    foreach ($intento in 1..$Intentos) {
        try {
            $salud = Invoke-RestMethod -Uri "$HostApi/api/health" -TimeoutSec 5
            break
        }
        catch { Start-Sleep -Seconds 2 }
    }
    if ($null -eq $salud) { throw "La API no respondio a tiempo. Revisa los contenedores con 'docker ps -a'." }
    if ($salud.database -ne "raiz_andina_e2e") { throw "La API no informa database=raiz_andina_e2e: no se escribe ni se prueba nada." }
    Write-Host "API de carga lista (raiz_andina_e2e)."
}

# El puerto 5000 debe estar ocupado POR el entorno de carga; cualquier otra situacion detiene el script.
function Test-EntornoLevantado([string[]]$Compose) {
    $ayuda = "Levantalo con loadtests/correr-s0.ps1 o con la seccion 1 de loadtests/README.md."
    $activos = Get-Salida "consultar contenedores" "docker" ($Compose + @("ps", "--status", "running", "--services"))
    foreach ($servicio in @("mysql", "redis", "backend")) {
        if ($activos -notcontains $servicio) {
            if (Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue) {
                throw "El puerto 5000 esta ocupado por un proceso ajeno al entorno de carga. Cierralo. $ayuda"
            }
            throw "El entorno de carga no esta levantado (falta '$servicio'). $ayuda"
        }
    }
    $publicado = (Get-Salida "consultar puerto" "docker" ($Compose + @("port", "backend", "5000"))) -join ""
    if ($publicado.Trim() -ne "127.0.0.1:5000") { throw "El backend de carga no publica 127.0.0.1:5000. Revisa CARGA_BACKEND_PORT." }
    Wait-ApiDeCarga 5
}

# 'down -v' solo puede borrar volumenes del proyecto de carga.
function Test-VolumenesDelProyecto {
    $volumenes = Get-Salida "listar volumenes" "docker" @("volume", "ls", "--format", "{{.Name}}", "--filter", "label=com.docker.compose.project=$Proyecto")
    foreach ($volumen in $volumenes) {
        if ($volumen -notlike "${Proyecto}_*") { throw "Volumen inesperado en el proyecto de carga: $volumen. No se borra nada." }
    }
    if ($volumenes.Count -gt 0) { Write-Host "Se borraran solo estos volumenes: $($volumenes -join ', ')" }
}

function Get-ComandoBackend([string[]]$Compose) {
    $id = ((Get-Salida "identificar backend" "docker" ($Compose + @("ps", "-q", "backend"))) -join "").Trim()
    return ((Get-Salida "inspeccionar backend" "docker" @("inspect", "--format", "{{json .Config.Cmd}}", $id)) -join "")
}

# Comprueba una clave iniciando sesion (cuenta contra el limite de 5 logins por minuto) y devuelve la clave valida.
# Con 401 permite volver a escribirla (3 intentos); con 429 espera a que venza el limite.
function Confirm-Clave([string]$Email, [string]$Clave, [string]$Etiqueta) {
    $fallidos = 0
    $limitados = 0
    while ($true) {
        $cuerpo = @{ email = $Email; password = $Clave } | ConvertTo-Json
        try {
            Invoke-RestMethod -Uri "$HostApi/api/auth/login" -Method Post -ContentType "application/json" -Body $cuerpo -TimeoutSec 15 | Out-Null
            Write-Host "Clave de $Etiqueta correcta."
            return $Clave
        }
        catch {
            $estado = 0
            if ($null -ne $_.Exception.Response) { $estado = [int]$_.Exception.Response.StatusCode }
            if ($estado -eq 429 -and $limitados -lt 2) {
                $limitados++
                $script:HuboReintentos = $true
                Write-Warning "Limite de inicios de sesion alcanzado (429). Esperando 65 s."
                Start-Sleep -Seconds 65
            }
            elseif ($estado -eq 401 -and $fallidos -lt 2) {
                $fallidos++
                $script:HuboReintentos = $true
                Write-Warning "La clave de $Etiqueta no es correcta (401). Escribela de nuevo; si la pegas, usa clic derecho."
                $Clave = Read-Clave "Clave de $Etiqueta"
            }
            else {
                $detalle = "sin respuesta HTTP: $($_.Exception.Message)"
                if ($estado -ne 0) { $detalle = "HTTP $estado" }
                throw "No se pudo iniciar sesion con la cuenta de $Etiqueta ($detalle)."
            }
        }
    }
}

# Avisos de recursos: no detienen la corrida.
function Test-Recursos {
    $libre = [Math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB, 1)
    $minimo = 4
    if ($Plan.Distribuida) { $minimo = 6 }
    if ($libre -lt $minimo) { Write-Warning "Solo hay $libre GB de RAM libre (se recomiendan $minimo GB). Cierra aplicaciones antes de continuar." }
    $unidad = (Get-Item -LiteralPath (Get-Location).Path).PSDrive
    $disco = [Math]::Round($unidad.Free / 1GB, 1)
    if ($disco -lt 10) { Write-Warning "Solo quedan $disco GB libres en el disco $($unidad.Name): (se recomiendan 10 GB)." }
}

# Procesos de Locust que quedaron de una corrida interrumpida se conectarian al nuevo maestro.
function Test-SinLocustPrevio {
    $previos = @(Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*locustfile*" -and $_.ProcessId -ne $PID -and $_.Name -match "^(locust|python|py)" })
    if ($previos.Count -gt 0) {
        $ids = ($previos | ForEach-Object { $_.ProcessId }) -join ", "
        throw "Hay procesos de Locust en ejecucion (PID $ids). Cierralos (Stop-Process -Id $ids) y vuelve a ejecutar."
    }
}

function Stop-Arbol($Proceso) {
    if ($null -eq $Proceso -or $Proceso.HasExited) { return }
    $ErrorActionPreference = "Continue"
    & taskkill /PID $Proceso.Id /T /F 2>$null | Out-Null
}

# Espera hasta la fecha indicada; devuelve $false si el proceso termino antes.
function Wait-Hasta($Proceso, [datetime]$Limite) {
    while ((Get-Date) -lt $Limite) {
        if ($Proceso.HasExited) { return $false }
        Start-Sleep -Seconds 1
    }
    return (-not $Proceso.HasExited)
}

function Add-Fase([string]$Archivo, [datetime]$Inicio, [string]$Fase) {
    $segundo = [int]((Get-Date) - $Inicio).TotalSeconds
    Add-Content -LiteralPath $Archivo -Encoding UTF8 -Value "$(Get-Marca),$segundo,$Fase"
    Write-Host "[$segundo s] $Fase"
}

# Saturacion del generador segun recursos.csv y los avisos de Locust.
function Get-EstadoGenerador([string]$Carpeta) {
    $lineas = @()
    $motivos = @()
    $cultura = [System.Globalization.CultureInfo]::InvariantCulture
    $archivo = Join-Path $Carpeta "recursos.csv"
    $muestras = @()
    if (Test-Path -LiteralPath $archivo) { $muestras = @(Import-Csv -LiteralPath $archivo | Where-Object { $_.origen -eq "locust" }) }
    if ($muestras.Count -eq 0) { $motivos += "no hay muestras de CPU del generador (no se puede descartar saturacion)" }
    foreach ($grupo in ($muestras | Group-Object -Property nombre)) {
        $maximo = 0.0
        $seguidas = 0
        $peorRacha = 0
        foreach ($muestra in $grupo.Group) {
            $cpu = 0.0
            if (-not [double]::TryParse($muestra.cpu_pct, [System.Globalization.NumberStyles]::Float, $cultura, [ref]$cpu)) { continue }
            if ($cpu -gt $maximo) { $maximo = $cpu }
            if ($cpu -ge $UmbralCpu) { $seguidas++ } else { $seguidas = 0 }
            if ($seguidas -gt $peorRacha) { $peorRacha = $seguidas }
        }
        $lineas += "- $($grupo.Name): CPU maxima $($maximo.ToString('0.0', $cultura)) %, racha maxima >= $UmbralCpu %: $peorRacha muestras"
        if ($peorRacha -ge $MuestrasSeguidas) { $motivos += "$($grupo.Name) supero $UmbralCpu % de CPU en $peorRacha muestras seguidas" }
    }
    $consolas = @(Get-ChildItem -LiteralPath $Carpeta -Filter "consola*.txt" -ErrorAction SilentlyContinue)
    if ($consolas.Count -gt 0 -and (Select-String -LiteralPath $consolas.FullName -Pattern "CPU usage above|exceeded cpu threshold|CPU usage was too high" -Quiet)) {
        $motivos += "Locust aviso de uso de CPU alto (ver consola)"
    }
    return @{ Lineas = $lineas; Motivos = $motivos }
}

function Get-ResumenLogin([string]$Carpeta) {
    $texto = @("# Verificacion de la corrida L1 (entorno local)", "")
    $archivo = Join-Path $Carpeta "locust_stats.csv"
    if (-not (Test-Path -LiteralPath $archivo)) { return $texto + "- NO CONCLUYENTE: falta locust_stats.csv." }
    $filas = @(Import-Csv -LiteralPath $archivo | Where-Object { $_.Name -like "auth/login*" })
    foreach ($fila in $filas) {
        $texto += "- $($fila.Name): $($fila.'Request Count') peticiones, $($fila.'Failure Count') fallos"
    }
    $texto += "- Limite configurado: 5 por minuto por IP. Las respuestas 401 son intentos NO bloqueados: compararlas con 5 por cada ventana de 1 minuto."
    $texto += "- ESC-10: veredicto pendiente de revision (como maximo PARCIAL: una sola IP). 201 y cache no aplican."
    return $texto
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
$HuboReintentos = $false
$procesos = @()
$muestreo = $null
$redisDetenido = $false
$dc = @()
Push-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
try {
    $raiz = (Get-Location).Path
    Remove-Item -Path Env:\LOADTEST_* -ErrorAction SilentlyContinue

    $dcBase = @("compose", "-p", $Proyecto, "--env-file", $ArchivoEnv, "-f", "docker-compose.yml", "-f", "loadtests/docker-compose.carga.yml")
    $dc = $dcBase
    if ($Config -eq "B") { $dc = $dcBase + @("-f", "loadtests/docker-compose.carga-b.yml") }

    Write-Paso "Comprobaciones previas ($Etapa, configuracion $Config)"
    Test-Docker
    $corriente = Test-Corriente
    Test-ArchivoEnv
    Test-EntornoLevantado $dcBase
    if ($Plan.Distribuida -and (Get-NetTCPConnection -LocalPort 5557 -State Listen -ErrorAction SilentlyContinue)) {
        throw "El puerto 5557 esta ocupado: hay otro maestro de Locust en ejecucion. Cierralo."
    }
    Test-SinLocustPrevio
    Test-Recursos
    $python = Find-Python
    Write-Host "Python: $python"
    Invoke-Paso "Instalar dependencias de carga" $python @("-m", "pip", "install", "-r", "loadtests/requirements.txt")
    $locust = Find-Locust $python

    $claveCocina = $null
    $claveAdmin = $null
    if ($Plan.Siembra) {
        Write-Paso "Claves de las cuentas de la semilla (backend/seed.py)"
        $claveCocina = Read-Clave "Clave de cocina"
        $claveAdmin = Read-Clave "Clave de superadministrador"
    }

    $sufijo = ""
    if ($Repeticion -gt 0) { $sufijo = "-r$Repeticion" }
    $corrida = "$(Get-Date -Format 'yyyyMMdd-HHmm')-$Etapa-$Config$sufijo"
    $carpeta = "loadtests/resultados/$corrida"
    if (Test-Path -LiteralPath $carpeta) { throw "La carpeta $carpeta ya existe. Espera un minuto o usa otro -Repeticion." }

    # ------------------------------------------------------------------ entorno limpio y configuracion pedida
    Invoke-Paso "Construir la imagen" "docker" ($dc + @("build", "backend"))
    if ($Plan.Siembra) {
        Test-VolumenesDelProyecto
        Invoke-Paso "Apagar y borrar la base de carga (proyecto $Proyecto)" "docker" ($dc + @("down", "-v"))
    }
    else {
        Invoke-Paso "Apagar los contenedores de carga (se conserva la base)" "docker" ($dc + @("down"))
    }
    Invoke-Paso "Levantar MySQL" "docker" ($dc + @("up", "-d", "mysql"))
    Wait-MySqlTcp $dc
    Start-BackendConReintentos $dc "Levantar backend y worker (configuracion $Config)"
    Write-Paso "Esperar /api/health y comprobar la configuracion"
    Wait-ApiDeCarga
    $comando = Get-ComandoBackend $dc
    $workersApi = "1"
    if ($Config -eq "B") { $workersApi = "4" }
    if ($comando -notmatch "`"--workers`",`"$workersApi`"") { throw "El backend no corre con la configuracion $Config (comando: $comando)." }
    Write-Host "Comando del backend: $comando"
    if ($Plan.Siembra) {
        Invoke-Paso "Semilla base" "docker" ($dc + @("--profile", "seed", "run", "--rm", "seed"))
        Invoke-Paso "Datos de carga" "docker" ($dc + @("--profile", "datos", "run", "--rm", "datos-carga"))
    }

    # ------------------------------------------------------------------ carpeta, variables y entorno.md
    New-Item -ItemType Directory -Force -Path $carpeta | Out-Null
    $env:LOADTEST_CORRIDA = $corrida
    $env:LOADTEST_SALIDA = (Resolve-Path -LiteralPath $carpeta).Path
    $env:LOADTEST_PROCESOS = [string][Math]::Max($NumeroWorkers, 1)
    if ($Plan.Siembra) {
        $env:LOADTEST_KDS_EMAILS = "cocina.sede1@raizandina.pe,cocina.sede2@raizandina.pe,cocina.sede3@raizandina.pe"
        $env:LOADTEST_KDS_PASSWORD = $claveCocina
        $env:LOADTEST_ADMIN_EMAIL = "superadmin@raizandina.pe"
        $env:LOADTEST_ADMIN_PASSWORD = $claveAdmin
    }

    $cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
    $equipo = Get-CimInstance Win32_ComputerSystem
    $sistema = Get-CimInstance Win32_OperatingSystem
    $commit = Get-Dato "git" @("rev-parse", "--short", "HEAD")
    $cambios = "no disponible"
    try { $cambios = [string](Get-Salida "git status" "git" @("status", "--porcelain")).Count } catch { }
    $locustVersion = Get-Dato $locust.Programa ($locust.Previos + @("--version"))
    $generador = "un proceso de Locust"
    if ($Plan.Distribuida) { $generador = "1 maestro y $NumeroWorkers workers de Locust en la misma laptop" }
    $servidor = "A: gunicorn gthread, 1 worker x 8 hilos (la del Dockerfile)"
    if ($Config -eq "B") { $servidor = "B: gunicorn gthread, 4 workers x 8 hilos (solo carga HTTP; no es la desplegada)" }

    $entorno = @(
        "# Entorno de la corrida $corrida",
        "",
        "Resultados validos solo en entorno local. Inicio: $(Get-Marca).",
        "",
        "## Hardware y versiones",
        "",
        "- CPU: $($cpu.Name.Trim()) ($($cpu.NumberOfCores) nucleos, $($cpu.NumberOfLogicalProcessors) hilos)",
        "- RAM: $([Math]::Round($equipo.TotalPhysicalMemory / 1GB, 1)) GB",
        "- Sistema: $($sistema.Caption) $($sistema.Version)",
        "- Alimentacion: $corriente",
        "- Docker (servidor): $(Get-Dato 'docker' @('info', '--format', '{{.ServerVersion}}'))",
        "- Recursos de Docker (CPUs | bytes de memoria): $(Get-Dato 'docker' @('info', '--format', '{{.NCPU}} | {{.MemTotal}}'))",
        "- Docker Compose: $(Get-Dato 'docker' @('compose', 'version', '--short'))",
        "- Python: $(Get-Dato $python @('--version'))",
        "- Locust: $locustVersion",
        "- Commit: $commit (entradas sin commit: $cambios)",
        "",
        "## Etapa y configuracion",
        "",
        "- Etapa ${Etapa}: $($Plan.Descripcion)",
        "- Duracion prevista: $($Plan.Duracion) s",
        "- Generador: $generador",
        "- Servidor: $servidor",
        "- Comando del backend: $comando",
        "- Base: $(if ($Plan.Siembra) { 'volumen recreado y sembrado antes de la corrida' } else { 'no recreada (la etapa no crea pedidos)' })",
        "",
        "## Limites",
        "",
        "- RATELIMIT_LOGIN: 5 por minuto por IP; RATELIMIT_RECUPERAR: 3 por minuto",
        "- SQLAlchemy: valores por defecto (pool 5 + 10 de desborde por worker de gunicorn)",
        "- Gunicorn gthread: 1000 conexiones por worker (valor por defecto)",
        "- Tiempo de espera de Locust por peticion: 30 s",
        "",
        "## Mezcla y supuestos",
        ""
    )
    if ($Etapa -eq "L1") {
        $entorno += "- Un solo usuario con una cuenta inexistente, 100 intentos por minuto."
    }
    else {
        $entorno += @(
            "- 10 usuarios de pedidos (incluidos en el total) crean 50 pedidos por minuto entre 3 sedes.",
            "- Visitantes: de cada 50, 45 carta, 4 seguimiento y 1 cocina (tope total 20). La mezcla es un supuesto del proyecto.",
            "- Esperas: carta 2-6 s (2 peticiones por visita), seguimiento 2-5 s, cocina 1-2 s.",
            "- Datos: 50 productos y 24 pedidos en cocina por sede, sin imagenes."
        )
    }
    $entorno += @(
        "- Generador, API, MySQL y Redis comparten la laptop. Sin pagos reales ni Socket.IO.",
        "- Criterio de generador saturado: un proceso de Locust >= $UmbralCpu % de un nucleo en $MuestrasSeguidas muestras seguidas (cada 5 s), o aviso de CPU de Locust."
    )
    $rutaEntorno = "$carpeta/entorno.md"
    Set-Content -LiteralPath $rutaEntorno -Encoding UTF8 -Value $entorno

    if ($Plan.Siembra) {
        Write-Paso "Comprobar las claves"
        Wait-ApiDeCarga
        $claveCocina = Confirm-Clave "cocina.sede1@raizandina.pe" $claveCocina "cocina"
        $claveAdmin = Confirm-Clave "superadmin@raizandina.pe" $claveAdmin "superadministrador"
        $env:LOADTEST_KDS_PASSWORD = $claveCocina
        $env:LOADTEST_ADMIN_PASSWORD = $claveAdmin
        if ($HuboReintentos) {
            Write-Paso "Esperar 65 s por el limite de login"
            Start-Sleep -Seconds 65
        }
        Invoke-Paso "Metricas de cache antes" $python @("loadtests/verificar_corrida.py", "cache", "--salida", "$carpeta/cache_antes.json")
        # Los inicios de sesion anteriores y los de Locust comparten el limite de 5 por minuto.
        Write-Paso "Esperar 65 s por el limite de login"
        Start-Sleep -Seconds 65
    }

    # ------------------------------------------------------------------ generacion de carga
    Write-Paso "Muestreo de recursos en segundo plano"
    $muestreo = Start-Process -FilePath $python -WorkingDirectory $raiz -WindowStyle Hidden -PassThru `
        -ArgumentList @("loadtests/muestrear_recursos.py", "--salida", "$carpeta/recursos.csv", "--intervalo", "5")

    $argumentos = $locust.Previos + @("-f", $Plan.Archivos)
    if ($Plan.Distribuida) {
        Write-Paso "Lanzar $NumeroWorkers workers"
        foreach ($indice in 1..$NumeroWorkers) {
            $argumentosWorker = $argumentos + @("--worker", "--master-host", "127.0.0.1", "--logfile", "$carpeta/consola_worker_$indice.txt")
            $procesos += Start-Process -FilePath $locust.Programa -ArgumentList $argumentosWorker -WorkingDirectory $raiz -WindowStyle Minimized -PassThru
        }
        $argumentos += @("--master", "--master-bind-host", "127.0.0.1", "--expect-workers", "$NumeroWorkers", "--expect-workers-max-wait", "60")
    }
    $argumentos += @("--host", $HostApi, "--headless") + $Plan.Opciones + @(
        "--csv", "$carpeta/locust", "--csv-full-history", "--html", "$carpeta/reporte.html",
        "--logfile", "$carpeta/consola.txt"
    )

    Write-Paso "${Etapa}: $($Plan.Descripcion)"
    $inicio = Get-Date
    $principal = Start-Process -FilePath $locust.Programa -ArgumentList $argumentos -WorkingDirectory $raiz -NoNewWindow -PassThru
    $null = $principal.Handle   # PowerShell 5.1: necesario para leer ExitCode despues
    $procesos += $principal

    if ($Etapa -eq "R1") {
        $fases = "$carpeta/fases.csv"
        Set-Content -LiteralPath $fases -Encoding UTF8 -Value "marca,segundo,fase"
        Add-Fase $fases $inicio "inicio de Locust (rampa)"
        $limiteRampa = (Get-Date).AddSeconds(60)
        while (-not $principal.HasExited -and (Get-Date) -lt $limiteRampa) {
            if ((Test-Path -LiteralPath "$carpeta/consola.txt") -and (Select-String -LiteralPath "$carpeta/consola.txt" -Pattern "All users spawned" -Quiet)) { break }
            Start-Sleep -Seconds 1
        }
        Add-Fase $fases $inicio "normal (100 usuarios)"
        if (Wait-Hasta $principal (Get-Date).AddSeconds(180)) {
            $redisDetenido = $true
            Add-Fase $fases $inicio "orden de detener Redis"
            Invoke-Paso "Detener Redis" "docker" ($dc + @("stop", "redis"))
            Add-Fase $fases $inicio "Redis detenido"
            if (Wait-Hasta $principal (Get-Date).AddSeconds(300)) {
                Add-Fase $fases $inicio "orden de iniciar Redis"
                Invoke-Paso "Iniciar Redis" "docker" ($dc + @("start", "redis"))
                $redisDetenido = $false
                Add-Fase $fases $inicio "recuperacion (Redis iniciado)"
            }
        }
    }

    if (-not (Wait-Hasta $principal $inicio.AddSeconds($Plan.Duracion + 300))) {
        $principal.WaitForExit()
    }
    else {
        throw "Locust supero la duracion prevista en mas de 5 minutos; se detiene."
    }
    $codigoLocust = $principal.ExitCode
    Write-Host "Codigo de salida de Locust: $codigoLocust"
    if ($Etapa -eq "R1") { Add-Fase "$carpeta/fases.csv" $inicio "fin de Locust" }

    # ------------------------------------------------------------------ evidencia (se intenta toda aunque algo falle)
    Start-Sleep -Seconds 6   # una muestra mas y tiempo para que los workers terminen
    Stop-Arbol $muestreo
    foreach ($proceso in $procesos) { Stop-Arbol $proceso }

    $problemas = @()
    if ($redisDetenido) {
        try { Invoke-Paso "Iniciar Redis" "docker" ($dc + @("start", "redis")); $redisDetenido = $false }
        catch { $problemas += $_.Exception.Message }
        $problemas += "R1 no completo sus fases: Locust termino con Redis detenido"
    }
    if ($Etapa -eq "R1" -and -not (Select-String -LiteralPath "$carpeta/fases.csv" -Pattern "recuperacion" -Quiet)) {
        $problemas += "R1 no llego a la fase de recuperacion"
    }
    if ($codigoLocust -ne 0 -and $codigoLocust -ne 1) { $problemas += "Locust termino con codigo $codigoLocust (corrida detenida)" }
    foreach ($nombre in @("locust_stats.csv", "locust_stats_history.csv", "locust_failures.csv", "locust_exceptions.csv", "reporte.html", "consola.txt", "recursos.csv")) {
        if (-not (Test-Path -LiteralPath "$carpeta/$nombre")) { $problemas += "falta $nombre" }
    }

    $rutaVerificacion = "$carpeta/verificacion.md"
    if ($Plan.Siembra) {
        try {
            # Si Locust reintento logins durante la corrida, hay que dejar vencer el limite.
            Write-Paso "Esperar 65 s por el limite de login"
            Start-Sleep -Seconds 65
            Wait-ApiDeCarga
            Invoke-Paso "Metricas de cache despues" $python @("loadtests/verificar_corrida.py", "cache", "--salida", "$carpeta/cache_despues.json")
        }
        catch { $problemas += $_.Exception.Message }
        try { Invoke-Paso "Resumen de la corrida" $python @("loadtests/verificar_corrida.py", "resumen", "--carpeta", $carpeta, "--corrida", $corrida) }
        catch {
            $problemas += $_.Exception.Message
            Set-Content -LiteralPath $rutaVerificacion -Encoding UTF8 -Value @("# Verificacion de la corrida (entorno local)", "", "- NO CONCLUYENTE: no se pudo generar el resumen.")
        }
    }
    else {
        Set-Content -LiteralPath $rutaVerificacion -Encoding UTF8 -Value (Get-ResumenLogin $carpeta)
    }

    $estado = Get-EstadoGenerador $carpeta
    $motivos = @($estado.Motivos) + @($problemas)
    $final = @("", "## Resultado de la ejecucion", "", "- Fin: $(Get-Marca)", "- Codigo de salida de Locust: $codigoLocust")
    $final += @("", "### CPU del generador (100 % = un nucleo)", "") + $estado.Lineas
    if ($Etapa -eq "E4" -and (Test-Path -LiteralPath "$carpeta/consola.txt")) {
        $corte = Select-String -LiteralPath "$carpeta/consola.txt" -Pattern "CORTE E4" | Select-Object -First 1
        if ($null -ne $corte) { $final += @("", "- Corte de E4: $($corte.Line)") }
        else { $final += @("", "- E4 no registro corte por errores.") }
    }
    if ($Etapa -eq "R1") {
        $final += @("", "### Fases de R1 (segundos desde el inicio de Locust)", "")
        $final += @(Import-Csv -LiteralPath "$carpeta/fases.csv" | ForEach-Object { "- $($_.segundo) s ($($_.marca)): $($_.fase)" })
        $final += "- Contenedores en ejecucion al terminar: $(Get-Dato 'docker' ($dc + @('ps', '--status', 'running', '--services')))"
    }
    if ($motivos.Count -gt 0) {
        $final += @("", "**Corrida NO CONCLUYENTE (en entorno local):**", "") + @($motivos | ForEach-Object { "- $_" })
    }
    else {
        $final += @("", "Sin motivos automaticos de invalidez. Los veredictos por escenario quedan pendientes de revision.")
    }
    Add-Content -LiteralPath $rutaEntorno -Encoding UTF8 -Value $final
    Add-Content -LiteralPath $rutaVerificacion -Encoding UTF8 -Value $final

    Write-Host ""
    if ($motivos.Count -gt 0) { Write-Warning "Corrida NO CONCLUYENTE: $($motivos -join '; ')" }
    Write-Host "Resultados (borrador, sin versionar): $carpeta"
    Write-Host "El entorno de carga sigue levantado; para apagarlo ver 'Al terminar' en loadtests/README.md."
    $codigoFinal = $codigoLocust
    if ($codigoFinal -eq 0 -and $problemas.Count -gt 0) { $codigoFinal = 1 }
}
catch {
    Write-Host ""
    Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
    $codigoFinal = 1
}
finally {
    Stop-Arbol $muestreo
    foreach ($proceso in $procesos) { Stop-Arbol $proceso }
    if ($redisDetenido) {
        $ErrorActionPreference = "Continue"
        & docker @dc start redis
        if ($LASTEXITCODE -ne 0) { Write-Warning "Redis quedo detenido: inicialo con 'docker start $Proyecto-redis-1'." }
        $ErrorActionPreference = "Stop"
    }
    Remove-Item -Path Env:\LOADTEST_* -ErrorAction SilentlyContinue
    Pop-Location
}
exit $codigoFinal
