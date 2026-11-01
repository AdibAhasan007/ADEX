param(
    [switch]$KeepServe
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot

$tailscale = Get-Command tailscale.exe -ErrorAction SilentlyContinue
if (-not $tailscale) {
    $installedTailscale = Join-Path ${env:ProgramFiles} 'Tailscale\tailscale.exe'
    if (Test-Path -LiteralPath $installedTailscale -PathType Leaf) {
        $tailscale = Get-Item -LiteralPath $installedTailscale
    }
}
if (-not $tailscale) {
    throw 'Tailscale is not installed or tailscale.exe is not on PATH. Install Tailscale, sign in, and retry.'
}

$statusJson = & $tailscale.FullName status --json 2>&1
if ($LASTEXITCODE -ne 0) {
    throw "Tailscale is not connected. Run 'tailscale up' and retry. Details: $statusJson"
}
$status = $statusJson | ConvertFrom-Json
if ([string]$status.BackendState -eq 'NeedsLogin') {
    $authUrl = [string]$status.AuthURL
    throw "Tailscale needs sign-in before ADEX can be served privately. Open: $authUrl"
}
$dnsName = ([string]$status.Self.DNSName).Trim().TrimEnd('.').ToLowerInvariant()
if ([string]::IsNullOrWhiteSpace($dnsName) -or $dnsName -match '[,\s/]') {
    throw 'Tailscale did not report a safe MagicDNS hostname; Serve was not started.'
}

$env:ADIX_TRUSTED_HOSTS = "127.0.0.1,localhost,$dnsName"
$env:ADIX_REMOTE_ORIGINS = "https://$dnsName"
$env:ADIX_TAILSCALE_MODE = '1'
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
if (-not $python) {
    throw 'ADIX private runtime is missing. Run the installer repair or scripts/setup.ps1.'
}
if (-not (Test-Path -LiteralPath 'frontend\dist\index.html')) {
    throw 'UI build is missing. Run scripts/setup.ps1 first.'
}

$adix = $null
$serveStarted = $false
try {
    $existingListener = Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue
    if ($existingListener) {
        $owners = ($existingListener | Select-Object -ExpandProperty OwningProcess -Unique) -join ', '
        throw "Port 8765 is already occupied by process $owners. Stop the existing ADEX instance before starting Tailscale mode."
    }
    $adix = Start-Process -FilePath $python -ArgumentList @('scripts\run.py', '--no-browser') `
        -WorkingDirectory $projectRoot -PassThru
    $ready = $false
    for ($attempt = 0; $attempt -lt 60; $attempt++) {
        if ($adix.HasExited) {
            throw "ADEX stopped before readiness (exit code $($adix.ExitCode))."
        }
        try {
            $response = Invoke-WebRequest -Uri 'http://127.0.0.1:8765/api/snapshot' -UseBasicParsing -TimeoutSec 1
            if ($response.StatusCode -eq 200) {
                $ready = $true
                break
            }
        } catch {
            Start-Sleep -Milliseconds 500
        }
    }
    if (-not $ready) {
        throw 'ADEX did not become ready on 127.0.0.1:8765 within 30 seconds.'
    }
    $adix.Refresh()
    if ($adix.HasExited) {
        throw "ADEX exited while another process answered on port 8765 (exit code $($adix.ExitCode))."
    }

    & $tailscale.FullName serve --bg --https=443 http://127.0.0.1:8765
    if ($LASTEXITCODE -ne 0) {
        throw 'Tailscale Serve could not be configured. No public exposure command was used.'
    }
    $serveStarted = $true
    Write-Host "ADEX is available privately at https://$dnsName/remote"
    Write-Host 'Only devices allowed by the Tailscale ACL can reach this URL.'
    Write-Host 'Press Ctrl+C to stop ADEX and disable Serve, or use -KeepServe to keep Serve configured.'

    Wait-Process -Id $adix.Id
} finally {
    if ($serveStarted -and -not $KeepServe) {
        & $tailscale.FullName serve off | Out-Null
    }
    if ($adix -and -not $adix.HasExited) {
        Stop-Process -Id $adix.Id
        $adix.WaitForExit()
    }
}
