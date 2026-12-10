# Laboratorio k6 del chatbot

Estos escenarios usan el adaptador HTTP real de Groq con una clave ficticia, un simulador en loopback y dos instancias Flask. El lanzador carga exclusivamente `TestingConfig`, bloquea conexiones externas de Python y crea una SQLite nueva en TEMP. Redis se aísla en un contenedor efímero sin volumen ni persistencia, con marca de ejecución. Las rutas del laboratorio solo se habilitan con esa marca. El backend habitual y sus procesos quedan fuera del ensayo.

La URL alternativa se sustituye únicamente desde el lanzador de pruebas y se fija a `127.0.0.1:6503`. Los clientes HTTP no pueden seleccionarla. Las IP sintéticas se asignan solo dentro de ese lanzador, se restringen al rango 198.18.0.0/15 y pasan por el resolvedor de proxies existente. La aplicación habitual conserva su configuración. El simulador aplica 80 ms en modo normal, 800 ms en modo lento y 8 s en modo timeout. El adaptador del laboratorio tiene un plazo de 2 s. Estos parámetros corresponden al laboratorio; los límites normales de cuota del código quedan vigentes.

## Escenarios y aceptación previa

| Perfil | Tráfico | Criterio propuesto |
|---|---|---|
| normal | Seis consultas por minuto durante dos minutos | Alguna admisión, menos de 1 % de errores inesperados, p95 inferior a 2 s y p99 inferior a 2,5 s. |
| saturacion | Rampas de 200, 500, 1.000 y 2.000 VU, cinco minutos en la meseta | Admisiones y rechazos 429 observables, menos de 1 % inesperados y hasta cuatro cupos Redis en las muestras. La cola HTTP y los timeouts de cliente se cuentan como errores inesperados. |
| referencia | Consultas de carta y sedes y creación de reservas sintéticas, sin tráfico del chatbot | Al menos una reserva 201, menos de 1 % de respuestas inesperadas y p95 de reservas inferior a 1 s. |
| aislamiento | Mismo tráfico de referencia junto con 40 VU de chatbot | Mismos criterios transaccionales. Comparar además el p95 con la referencia y revisar un aumento superior al 10 %. El 409 por falta de mesas se distingue del fallo técnico. |
| fallo | Ejecutar por separado `lento`, `timeout`, `429`, `500`, `503`, `malformado` y `segunda_invalida` | Código público compatible por modo, conservación de hechos en la segunda herramienta inválida y recuperación HTTP 200. Para timeout y 5xx se espera que cuatro turnos produzcan solo tres llamadas antes de la apertura. |
| replicas | Dos VU alternan 6501 y 6502 manteniendo su conversación | Continuidad de conversación en otra instancia y token nuevo si otra IP presenta ese identificador en modo distribuido. Hasta cuatro cupos compartidos observados y p95/p99 del perfil normal. |

En `fija`, todas las VU comparten IP para reproducir abuso. En `distribuida`, cada VU recibe una IP diferente. Ejecutar ambos modos en saturación con laboratorios nuevos para comparar sin heredar cuotas ni reservas. La saturación exige una segunda marca explícita de autorización en el script. No confundir VU, RPS, solicitudes admitidas y concurrencia observada. Los 429 esperados se cuentan aparte. Los 503 solo se aceptan en el perfil de fallo con el código explícito del chatbot.

Las muestras registran ocupación Redis, llamadas activas del simulador y CPU acumulada por instancia. Guardar también la salida de k6 y, en otra terminal, observar memoria y CPU de las instancias y del Redis aislado. Los percentiles y RPS se obtienen de k6. Los valores anteriores son objetivos de ensayo, no resultados. El laboratorio Windows limita el servidor de prueba a ocho hilos, pero usa el servidor WSGI de la biblioteca estándar y SQLite. Para extrapolar a ECS, repetir con Gunicorn y el motor de datos aislado representativo cuando se autorice.

## Ejecución posterior

Requiere k6 disponible en PATH, Docker activo con la imagen local `redis:7-alpine` y el entorno Python que ya usa el proyecto. Usar una PowerShell privada. Ejecutar desde la raíz del repositorio con el entorno virtual instalado en backend/venv. El ejemplo prepara `normal`; seleccionar otro perfil en la variable según la sesión autorizada. Para los 2.000 VU, establecer `RAIZ_K6_AUTORIZAR_2000=SI` solo después de recibir autorización. Se deshabilita la telemetría de k6. El código usa únicamente los destinos loopback declarados.

```powershell
Set-Location -LiteralPath (Join-Path (Get-Location).Path 'backend')
$RaizK6Python = (Resolve-Path -LiteralPath './venv/Scripts/python.exe').Path
$env:PYTHONPATH = (Get-Location).Path
$env:RAIZ_K6_MARCA = [guid]::NewGuid().ToString('N')
$env:RAIZ_K6_ESCENARIO = 'normal'
$env:RAIZ_K6_IP = 'distribuida'
$env:RAIZ_K6_FALLO = '503'
$env:K6_NO_USAGE_REPORT = 'true'
$env:NO_PROXY = '127.0.0.1,localhost'
$RaizK6Nombre = 'raiz-k6-' + $env:RAIZ_K6_MARCA
$RaizK6Procesos = @()
$RaizK6Contenedor = docker run --detach --rm --pull never --name $RaizK6Nombre -p 127.0.0.1:16579:6379 redis:7-alpine redis-server --save "" --appendonly no
if ($LASTEXITCODE -ne 0) { throw 'No arrancó Redis aislado' }
try {
    $RaizK6RedisListo = $false
    for ($RaizK6Intento = 0; $RaizK6Intento -lt 12; $RaizK6Intento++) {
        if ((docker exec $RaizK6Contenedor redis-cli ping) -eq 'PONG') {
            $RaizK6RedisListo = $true
            break
        }
        Start-Sleep -Milliseconds 400
    }
    if (-not $RaizK6RedisListo) { throw 'Redis aislado no respondió' }
    & $RaizK6Python -X utf8 -B tests/carga_chatbot/laboratorio.py init
    if ($LASTEXITCODE -ne 0) { throw 'No se inicializó el laboratorio' }
    foreach ($RaizK6Modo in @('groq', 'api --puerto 6501', 'api --puerto 6502')) {
        $RaizK6Procesos += Start-Process -FilePath $RaizK6Python -ArgumentList "-X utf8 -B tests/carga_chatbot/laboratorio.py $RaizK6Modo" -WorkingDirectory (Get-Location).Path -PassThru -WindowStyle Hidden
    }
    $RaizK6Cabeceras = @{'X-K6-Lab' = $env:RAIZ_K6_MARCA}
    foreach ($RaizK6Puerto in @(6501,6502,6503)) {
        $RaizK6Ruta = if ($RaizK6Puerto -eq 6503) { '/stats' } else { '/__k6/ready' }
        $RaizK6Listo = $false
        for ($RaizK6Intento = 0; $RaizK6Intento -lt 12; $RaizK6Intento++) {
            try {
                $null = Invoke-RestMethod "http://127.0.0.1:$RaizK6Puerto$RaizK6Ruta" -Headers $RaizK6Cabeceras -TimeoutSec 2 -ErrorAction Stop
                $RaizK6Listo = $true
                break
            } catch { Start-Sleep -Milliseconds 400 }
        }
        if (-not $RaizK6Listo) { throw 'El laboratorio no pasó la comprobación previa' }
    }
    k6 run --no-usage-report tests/carga_chatbot/escenarios.js
    if ($LASTEXITCODE -ne 0) { throw "k6 terminó con código $LASTEXITCODE" }
} finally {
    foreach ($RaizK6Proceso in $RaizK6Procesos) {
        if (-not $RaizK6Proceso.HasExited) { Stop-Process -Id $RaizK6Proceso.Id -ErrorAction SilentlyContinue }
    }
    docker stop $RaizK6Contenedor | Out-Null
}
```

Referencias: [escenarios de k6](https://grafana.com/docs/k6/latest/using-k6/scenarios/) y [umbrales de k6](https://grafana.com/docs/k6/latest/using-k6/thresholds/).

## Ejecución controlada con evidencia

`ejecutar.ps1` conserva la configuración, el resultado original comprimido, el resumen de k6 y las muestras de recursos. Cada invocación crea un Redis y una base SQLite nuevos. Verifica que los cuatro procesos habituales tengan los mismos PID al finalizar. Para una progresión, ejecutar los niveles de forma sucesiva y detenerla en el primer error de umbral o de capacidad.

El perfil `continuidad` usa tres fases en la misma instancia y mide carta, disponibilidad, creación de reserva, Takeaway y pago con la pasarela de pruebas existente. El perfil `nivel` con IP fija añade una consulta desde un origen de control. En modo distribuido alterna instancias y comparte Redis.

`reportar.py` genera CSV y gráficos SVG desde las mediciones originales. Requiere Matplotlib solamente para dibujar. Los informes incluyen los códigos de salida de todas las corridas, también las fallidas.
