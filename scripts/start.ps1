param([switch]$NoBrowser)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
if (-not (Test-Path -LiteralPath '.venv/Scripts/python.exe')) { throw 'Run scripts/setup.ps1 first.' }
if (-not (Test-Path -LiteralPath 'frontend/dist/index.html')) { throw 'UI build is missing. Run scripts/setup.ps1 first.' }
$runArgs = @('scripts/run.py')
if ($NoBrowser) { $runArgs += '--no-browser' }
& .venv/Scripts/python.exe @runArgs
exit $LASTEXITCODE
