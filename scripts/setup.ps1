param([switch]$CheckOnly, [switch]$BrowserPackages)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw 'Python 3.12 or newer is required.' }
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { throw 'Node.js 22.12 or newer is required.' }
if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) { throw 'Node.js 22.12 or newer is required.' }
$pythonInfo = & python -c 'import json,sys; print(json.dumps(dict(version=list(sys.version_info[:3]), bits=64 if sys.maxsize > 2**32 else 32)))'
if ($LASTEXITCODE -ne 0) { throw 'Python could not run. Install 64-bit Python 3.12 or newer and retry.' }
try { $pythonInfo = $pythonInfo | ConvertFrom-Json } catch { throw 'Python did not return usable version information.' }
if ($pythonInfo.version[0] -lt 3 -or ($pythonInfo.version[0] -eq 3 -and $pythonInfo.version[1] -lt 12) -or $pythonInfo.bits -ne 64) {
    throw 'The pinned ADIX dependencies require 64-bit Python 3.12 or newer.'
}
$nodeVersion = & node --version
if ($LASTEXITCODE -ne 0 -or $nodeVersion -notmatch '^v(\d+)\.(\d+)\.(\d+)$') { throw 'Node.js could not return its version.' }
if ([int]$Matches[1] -lt 22 -or ([int]$Matches[1] -eq 22 -and [int]$Matches[2] -lt 12)) {
    throw 'Node.js 22.12 or newer is required by the frontend build.'
}
if ($CheckOnly) {
    Write-Host 'Python and Node.js prerequisites passed. No environment or packages were changed.'
    return
}
if (-not (Test-Path -LiteralPath '.venv/Scripts/python.exe')) {
    & python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the Python environment.' }
}
& .venv/Scripts/python.exe -c 'import sys; sys.exit(0 if sys.version_info >= (3,12) and sys.maxsize > 2**32 else 1)'
if ($LASTEXITCODE -ne 0) { throw 'The existing .venv is unusable or uses an unsupported Python version. Restore it with 64-bit Python 3.12+ before retrying; setup did not delete it.' }
& .venv/Scripts/python.exe -m pip install -r backend/requirements-lock.txt
if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed.' }
& .venv/Scripts/python.exe -m pip install --no-deps -e ./backend
if ($LASTEXITCODE -ne 0) { throw 'Backend installation failed.' }
if ($BrowserPackages) {
    & .venv/Scripts/python.exe -m pip install -r backend/requirements-browser-lock.txt
    if ($LASTEXITCODE -ne 0) { throw 'Optional browser package installation failed.' }
}
& .venv/Scripts/python.exe -m pip check
if ($LASTEXITCODE -ne 0) {
    throw 'Python dependencies conflict. Setup did not remove extra packages. Preserve the current .venv and restore into a clean environment before retrying; no ready status was granted.'
}
Push-Location -LiteralPath frontend
try {
    & npm.cmd ci
    if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed.' }
    & npm.cmd run build
    if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
} finally { Pop-Location }
Write-Host 'ADIX source dependencies and UI build are ready. Run Start-ADIX.cmd. AI models and selected voices require their separate explicit setup; no model or voice profile was downloaded.'
if ($BrowserPackages) {
    Write-Host 'Optional browser packages restored. Chromium is not downloaded or verified. To explicitly download it, run: .venv/Scripts/python.exe -m playwright install chromium'
}
