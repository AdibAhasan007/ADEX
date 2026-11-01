param([switch]$NoBrowser)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
if (-not (Test-Path -LiteralPath 'frontend/dist/index.html')) { throw 'UI build is missing. Run scripts/setup.ps1 first.' }
$env:PYTHONUTF8 = '1'
$pythonCandidates = @(
    (Join-Path $projectRoot 'runtime\python\python.exe'),
    (Join-Path $projectRoot '.venv\Scripts\python.exe')
)
$python = $pythonCandidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
if (-not $python) {
    $systemPython = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($systemPython) {
        $python = $systemPython.Source
    }
}
if (-not $python) { throw 'ADIX private runtime is missing. Run the installer repair or scripts/setup.ps1.' }
$runArgs = @('scripts/run.py')
if ($NoBrowser) { $runArgs += '--no-browser' }
& $python @runArgs
exit $LASTEXITCODE
