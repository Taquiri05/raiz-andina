param(
    [Parameter(Mandatory)] [string] $K6,
    [Parameter(Mandatory)] [string] $Python,
    [Parameter(Mandatory)] [string] $Evidencia,
    [string] $PythonInforme = "python",
    [switch] $Autorizado2000
)
$ErrorActionPreference = "Stop"
$raiz = (Resolve-Path (Join-Path $PSScriptRoot "../../..")).Path
$env:PYTHONPATH = (Join-Path $raiz "backend")
$guion = Join-Path $raiz "backend/tests/carga_chatbot/ejecutar.ps1"
function Correr($nombre,$perfil,$vus,$segundos,$modo="distribuida",$fallo="503") {
    & $guion -K6 $K6 -Python $Python -Evidencia (Join-Path $Evidencia $nombre) -Perfil $perfil -VUs $vus -Segundos $segundos -ModoIP $modo -Fallo $fallo -Autorizado2000:$Autorizado2000
}
Correr humo humo 1 12
if ($LASTEXITCODE -ne 0) { throw "El humo debe pasar antes de avanzar." }
$niveles = @(10,50,100,250,500,1000)
if ($Autorizado2000) { $niveles += 2000 }
foreach ($modo in @("fija","distribuida")) {
    foreach ($nivel in $niveles) {
        Correr "nivel-$modo-$nivel" nivel $nivel 25 $modo
        if ($LASTEXITCODE -ne 0) { break }
    }
}
Correr continuidad-10 continuidad 10 25
Correr normal normal 1 25
Correr replicas replicas 1 25
foreach ($fallo in @("lento","timeout","429","500","503","malformado","segunda_invalida")) {
    Correr "fallo-$fallo" fallo 1 25 distribuida $fallo
}
& $PythonInforme -X utf8 -B (Join-Path $raiz "backend/tests/carga_chatbot/reportar.py") $Evidencia
