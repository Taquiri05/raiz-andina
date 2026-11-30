param(
    [Parameter(Mandatory=$true)]
    [string]$Archivo,
    [ValidatePattern('^[A-Za-z0-9_]+$')]
    [string]$Usuario = 'raiz_export_demo',
    [string]$Python = 'backend/venv/sprint3-cierre-20261129/Scripts/python.exe'
)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$exportador = Join-Path $PSScriptRoot 'transferir_catalogo_demo.py'
$pythonExe = (Resolve-Path -LiteralPath $Python).Path
$destino = [IO.Path]::GetFullPath($Archivo)
if ($destino -notlike '*.json' -or (Test-Path -LiteralPath $destino)) {
    throw 'Indica un archivo JSON nuevo fuera del repositorio.'
}
if ($destino.StartsWith($repo + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Indica un archivo fuera del repositorio.'
}

$inicio = [Diagnostics.ProcessStartInfo]::new()
$inicio.FileName = $pythonExe
$inicio.WorkingDirectory = $repo
# Solo rutas válidas de Windows y un identificador MySQL validado entran en los argumentos.
$inicio.Arguments = '-B "{0}" exportar "{1}" --host 127.0.0.1 --puerto 3306 --usuario {2} --contrasena-stdin' -f $exportador, $destino, $Usuario
$inicio.UseShellExecute = $false
$inicio.RedirectStandardInput = $true
$inicio.EnvironmentVariables['PYTHONUTF8'] = '1'

$segura = Read-Host 'Contraseña MySQL de la cuenta de solo lectura' -AsSecureString
if ($segura.Length -eq 0) {
    $segura.Dispose()
    throw 'No se ingresó una contraseña.'
}
$puntero = [IntPtr]::Zero
$caracteres = $null
$bytes = $null
$proceso = $null
try {
    $puntero = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($segura)
    $caracteres = [char[]]::new($segura.Length)
    [Runtime.InteropServices.Marshal]::Copy($puntero, $caracteres, 0, $caracteres.Length)
    $bytes = [Text.UTF8Encoding]::new($false, $true).GetBytes($caracteres)
    $proceso = [Diagnostics.Process]::Start($inicio)
    try {
        $flujo = $proceso.StandardInput.BaseStream
        $flujo.Write($bytes, 0, $bytes.Length)
    }
    finally {
        # Cerrar el flujo binario evita que un escritor agregue BOM o salto de línea.
        $proceso.StandardInput.BaseStream.Close()
    }
}
finally {
    if ($null -ne $bytes) { [Array]::Clear($bytes, 0, $bytes.Length) }
    if ($null -ne $caracteres) { [Array]::Clear($caracteres, 0, $caracteres.Length) }
    if ($puntero -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($puntero)
    }
    $segura.Dispose()
}

try {
    $proceso.WaitForExit()
    if ($proceso.ExitCode -ne 0) { throw "La exportación terminó con código $($proceso.ExitCode)." }
}
finally {
    $proceso.Dispose()
}
