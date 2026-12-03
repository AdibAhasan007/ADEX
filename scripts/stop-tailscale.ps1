$ErrorActionPreference = 'Stop'
$tailscale = Get-Command tailscale.exe -ErrorAction SilentlyContinue
if (-not $tailscale) {
    throw 'Tailscale is not installed or tailscale.exe is not on PATH.'
}
& $tailscale.Source serve off
if ($LASTEXITCODE -ne 0) {
    throw 'Tailscale Serve could not be disabled.'
}
Write-Host 'Tailscale Serve is disabled. Tailscale itself remains connected.'
