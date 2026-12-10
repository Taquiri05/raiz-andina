param(
    [Parameter(Mandatory)] [string] $K6,
    [Parameter(Mandatory)] [string] $Python,
    [Parameter(Mandatory)] [string] $Evidencia,
    [Parameter(Mandatory)] [ValidateSet("humo","normal","nivel","continuidad","fallo","replicas")] [string] $Perfil,
    [ValidateSet("fija","distribuida")] [string] $ModoIP = "distribuida",
    [ValidateSet(1,10,50,100,250,500,1000,2000)] [int] $VUs = 10,
    [ValidateRange(10,300)] [int] $Segundos = 25,
    [ValidateSet("lento","timeout","429","500","503","malformado","segunda_invalida")] [string] $Fallo = "503",
    [switch] $Autorizado2000
)
$ErrorActionPreference = "Stop"
if ($VUs -eq 2000 -and -not $Autorizado2000) { throw "Falta la autorización explícita para el nivel de 2000 VU." }
$Evidencia = [IO.Path]::GetFullPath($Evidencia)
if (Test-Path -LiteralPath $Evidencia) { throw "La carpeta de esta corrida debe ser nueva." }
New-Item -ItemType Directory -Path $Evidencia | Out-Null
Push-Location (Join-Path $PSScriptRoot "../..")
$procesos = @()
$contenedor = $null
$motor = $null
$muestras = [Collections.Generic.List[object]]::new()
$salida = 1
$razon = ""
try {
    $env:RAIZ_K6_MARCA = [guid]::NewGuid().ToString("N")
    $env:RAIZ_K6_ESCENARIO = $Perfil
    $env:RAIZ_K6_IP = $ModoIP
    $env:RAIZ_K6_VUS = "$VUs"
    $env:RAIZ_K6_SEGUNDOS = "$Segundos"
    $env:RAIZ_K6_FALLO = $Fallo
    $env:RAIZ_K6_AUTORIZAR_2000 = if ($Autorizado2000) { "SI" } else { "NO" }
    $env:K6_NO_USAGE_REPORT = "true"
    $env:NO_PROXY = "127.0.0.1,localhost"
    $env:RAIZ_K6_RESUMEN = Join-Path $Evidencia "resumen.json"
    $nombre = "raiz-k6-" + $env:RAIZ_K6_MARCA
    $puertos = @(6501,6502,6503,16579)
    if (Get-NetTCPConnection -State Listen | Where-Object LocalPort -in $puertos) {
        throw "Hay un puerto del laboratorio ocupado."
    }
    $servicios = @(Get-NetTCPConnection -State Listen | Where-Object LocalPort -in @(5000,5006,5173,5176) |
        Sort-Object LocalPort | Select-Object LocalPort,OwningProcess)
    $version = & $K6 version
    $argumentos = 'run --no-usage-report --out json="' + (Join-Path $Evidencia "metricas.json.gz") + '" tests/carga_chatbot/escenarios.js'
    $configuracion = [ordered]@{
        perfil=$Perfil; modo_ip=$ModoIP; vus_configurados=$VUs; segundos_configurados=$Segundos; fallo=$Fallo
        k6=$version; comando_k6=$argumentos; puertos=$puertos; procesos_originales=$servicios
        laboratorio_sha256=(Get-FileHash tests/carga_chatbot/laboratorio.py).Hash
        escenarios_sha256=(Get-FileHash tests/carga_chatbot/escenarios.js).Hash
        redis="redis:7-alpine"; dato="SQLite temporal y pasarela sin red"
        cpu_tope_pct=90; memoria_min_mb=1536; mediciones_consecutivas=3
    }
    $configuracion | ConvertTo-Json -Depth 5 | Set-Content -Encoding utf8 (Join-Path $Evidencia "configuracion.json")
    $contenedor = docker run --detach --rm --pull never --name $nombre -p 127.0.0.1:16579:6379 redis:7-alpine redis-server --save "" --appendonly no
    if ($LASTEXITCODE -ne 0) { throw "No arrancó el Redis aislado." }
    $c = 0
    while ((docker exec $contenedor redis-cli ping) -ne "PONG") {
        if (++$c -gt 15) { throw "Redis aislado no pasó la comprobación previa." }
        Start-Sleep -Milliseconds 400
    }
    & $Python -X utf8 -B tests/carga_chatbot/laboratorio.py init
    if ($LASTEXITCODE -ne 0) { throw "Falló la inicialización de SQLite." }
    foreach ($modo in @("groq","api --puerto 6501","api --puerto 6502")) {
        $log = ($modo -replace ' ','-').Replace('--','')
        $procesos += Start-Process -FilePath $Python -ArgumentList "-X utf8 -B tests/carga_chatbot/laboratorio.py $modo" -WorkingDirectory (Get-Location).Path -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $Evidencia "$log.out") -RedirectStandardError (Join-Path $Evidencia "$log.err")
    }
    $cabeceras = @{"X-K6-Lab" = $env:RAIZ_K6_MARCA}
    foreach ($puerto in @(6501,6502,6503)) {
        $ruta = if ($puerto -eq 6503) { "/stats" } else { "/__k6/ready" }
        $listo = $false
        for ($i=0; $i -lt 20; $i++) {
            try {
                $r = Invoke-RestMethod "http://127.0.0.1:$puerto$ruta" -Headers $cabeceras -TimeoutSec 2
                if ($puerto -eq 6503 -or $r.marca -eq $env:RAIZ_K6_MARCA) { $listo = $true; break }
            } catch { Start-Sleep -Milliseconds 400 }
        }
        if (!$listo) { throw "El servicio del laboratorio en $puerto no respondió correctamente." }
    }
    $motor = Start-Process -FilePath $K6 -ArgumentList $argumentos -WorkingDirectory (Get-Location).Path -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $Evidencia "k6.out") -RedirectStandardError (Join-Path $Evidencia "k6.err")
    $malas = 0
    while (!$motor.WaitForExit(2000)) {
        $cpu = Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -Filter "Name='_Total'"
        $mem = Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory
        $muestra = [ordered]@{hora=(Get-Date -Format o); cpu_host_pct=$cpu.PercentProcessorTime; memoria_libre_mb=$mem.AvailableMBytes}
        foreach ($proceso in @($motor) + $procesos) {
            $proceso.Refresh()
            if (!$proceso.HasExited) {
                $muestra["pid_" + $proceso.Id] = @{memoria_bytes=$proceso.WorkingSet64; cpu_s=$proceso.TotalProcessorTime.TotalSeconds}
            }
        }
        $muestras.Add($muestra)
        if ($cpu.PercentProcessorTime -ge 90 -or $mem.AvailableMBytes -lt 1536) { $malas++ } else { $malas = 0 }
        if ($malas -ge 3) {
            $razon = "Capacidad del equipo: tres muestras consecutivas sobre el límite de CPU o memoria."
            Stop-Process -Id $motor.Id
            $motor.WaitForExit()
            break
        }
    }
    $salida = $motor.ExitCode
    $stats = Invoke-RestMethod "http://127.0.0.1:6503/stats" -Headers $cabeceras -TimeoutSec 3
    $stats | ConvertTo-Json | Set-Content -Encoding utf8 (Join-Path $Evidencia "simulador-final.json")
} catch {
    $razon = $_.Exception.Message
    $salida = 1
} finally {
    if ($motor -and !$motor.HasExited) { Stop-Process -Id $motor.Id }
    foreach ($proceso in $procesos) {
        if (!$proceso.HasExited) { Stop-Process -Id $proceso.Id }
    }
    if ($contenedor) { docker stop $contenedor | Out-Null }
    ConvertTo-Json -InputObject @($muestras.ToArray()) -Depth 6 | Set-Content -Encoding utf8 (Join-Path $Evidencia "recursos.json")
    $actuales = @(Get-NetTCPConnection -State Listen | Where-Object LocalPort -in @(5000,5006,5173,5176) |
        Sort-Object LocalPort | Select-Object LocalPort,OwningProcess)
    $identicos = (ConvertTo-Json -InputObject $servicios -Compress) -eq (ConvertTo-Json -InputObject $actuales -Compress)
    @{codigo=$salida; motivo=$razon; procesos_habituales_identicos=$identicos; replicas_pids=@($procesos.Id)} |
        ConvertTo-Json | Set-Content -Encoding utf8 (Join-Path $Evidencia "estado.json")
    Pop-Location
}
"Perfil=$Perfil VUs=$VUs resultado=$salida motivo=$razon procesos_intactos=$identicos"
exit $salida
