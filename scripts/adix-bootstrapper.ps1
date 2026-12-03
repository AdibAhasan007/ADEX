[CmdletBinding()]
param(
    [switch]$CheckOnly,
    [switch]$Install,
    [switch]$LocalAI,
    [switch]$InstallModel,
    [switch]$NonInteractive,
    [string]$DataRoot
)

$ErrorActionPreference = 'Stop'
$scriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$packageRoot = Split-Path -Parent $scriptRoot
$manifestPath = Join-Path $packageRoot 'adix-installer-manifest.json'

if (-not $DataRoot) {
    if ($env:ADIX_DATA_DIR) {
        $DataRoot = $env:ADIX_DATA_DIR
    } elseif ($env:LOCALAPPDATA) {
        $DataRoot = Join-Path $env:LOCALAPPDATA 'ADIX'
    } else {
        throw 'LOCALAPPDATA is unavailable; choose an explicit ADIX data directory.'
    }
}
$DataRoot = [IO.Path]::GetFullPath($DataRoot)

if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) {
    throw "ADIX installer manifest is missing: $manifestPath"
}
$manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
if ($manifest.schema_version -ne 1 -or $manifest.platform -ne 'windows-x64') {
    throw 'Unsupported or invalid ADIX installer manifest.'
}

function Write-Step([string]$Message) {
    Write-Host "[ADIX SETUP] $Message" -ForegroundColor Cyan
}

function Get-HardwareProfile {
    $os = Get-CimInstance -ClassName Win32_OperatingSystem
    $computer = Get-CimInstance -ClassName Win32_ComputerSystem
    $processor = Get-CimInstance -ClassName Win32_Processor | Select-Object -First 1
    $videos = @(Get-CimInstance -ClassName Win32_VideoController -ErrorAction SilentlyContinue)
    $ramGb = [math]::Round(([double]$computer.TotalPhysicalMemory / 1GB), 1)
    $freeGb = [math]::Round(([double](Get-PSDrive -Name ([IO.Path]::GetPathRoot($DataRoot).TrimEnd('\')[0])).Free / 1GB), 1)
    $gpu = $videos | Where-Object {
        $_.Name -and $_.Name -notmatch 'Microsoft Basic Display|Remote Display'
    } | Sort-Object -Property AdapterRAM -Descending | Select-Object -First 1
    $vramGb = if ($gpu -and $gpu.AdapterRAM) {
        [math]::Round(([double]$gpu.AdapterRAM / 1GB), 1)
    } else {
        0
    }
    $dedicatedGpu = [bool]($gpu -and $gpu.Name -notmatch 'Intel|Microsoft Basic')
    [pscustomobject]@{
        windows = [string]$os.Caption
        architecture = [string]$computer.SystemType
        ram_gb = $ramGb
        cpu = [string]$processor.Name
        cpu_cores = [int]$processor.NumberOfLogicalProcessors
        gpu = if ($gpu) { [string]$gpu.Name } else { 'Not detected' }
        vram_gb = $vramGb
        dedicated_gpu = $dedicatedGpu
        free_storage_gb = $freeGb
    }
}

function Get-AiRecommendation($Hardware) {
    $model = $manifest.local_ai.models | Select-Object -First 1
    $reasons = @()
    if ($Hardware.ram_gb -lt $model.minimum_ram_gb) {
        $reasons += "System RAM is below the safe minimum of $($model.minimum_ram_gb) GB."
    }
    if ($Hardware.free_storage_gb -lt $model.minimum_free_storage_gb) {
        $reasons += "Free storage is below the estimated requirement of $($model.minimum_free_storage_gb) GB."
    }
    if ($reasons.Count -gt 0) {
        return [pscustomobject]@{
            profile = 'core-only'
            model = $null
            can_install_model = $false
            reason = ($reasons -join ' ')
            cloud_fallback = $false
        }
    }
    $profile = if ($Hardware.dedicated_gpu -and $Hardware.vram_gb -ge 6) {
        'balanced-gpu'
    } else {
        'balanced-cpu'
    }
    [pscustomobject]@{
        profile = $profile
        model = [string]$model.id
        can_install_model = $true
        reason = "Verified local profile selected from RAM, GPU/VRAM, CPU and free storage."
        cloud_fallback = [bool]$model.cloud_fallback
        estimated_download_gb = [double]$model.estimated_download_gb
    }
}

function Get-FileSha256([string]$Path) {
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Ensure-PrivatePythonRuntime {
    $runtime = $manifest.python
    if (-not $runtime -or -not $runtime.url -or -not $runtime.sha256) {
        throw 'ADIX installer manifest does not contain a pinned Python runtime.'
    }
    $runtimeRoot = Join-Path $packageRoot 'runtime\python'
    $python = Join-Path $runtimeRoot 'python.exe'
    if (Test-Path -LiteralPath $python -PathType Leaf) {
        $version = & $python --version 2>&1
        if ($LASTEXITCODE -eq 0 -and $version -match [regex]::Escape($runtime.version)) {
            return $python
        }
        throw "The installed private Python runtime is not the pinned version $($runtime.version)."
    }
    $installer = Join-Path $DataRoot "downloads\python-$($runtime.version)-amd64.exe"
    if (-not (Test-Path -LiteralPath $installer -PathType Leaf) -or (Get-FileSha256 $installer) -ne $runtime.sha256.ToLowerInvariant()) {
        if (Test-Path -LiteralPath $installer) {
            Remove-Item -LiteralPath $installer -Force
        }
        Write-Step "Downloading the pinned private Python runtime $($runtime.version)."
        Save-ResumableDownload -Uri $runtime.url -Target $installer
    }
    if ((Get-FileSha256 $installer) -ne $runtime.sha256.ToLowerInvariant()) {
        throw 'Python installer SHA-256 mismatch; installation was refused.'
    }
    New-Item -ItemType Directory -Force -Path $runtimeRoot | Out-Null
    Write-Step 'Installing the private Python runtime and pip without modifying PATH.'
    $arguments = @(
        '/quiet',
        'InstallAllUsers=0',
        'PrependPath=0',
        'Include_launcher=0',
        'Include_pip=1',
        'SimpleInstall=1',
        "TargetDir=`"$runtimeRoot`""
    )
    $process = Start-Process -FilePath $installer -ArgumentList $arguments -Wait -PassThru -WindowStyle Hidden
    if ($process.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $python -PathType Leaf)) {
        throw "Private Python installation failed with exit code $($process.ExitCode)."
    }
    $version = & $python --version 2>&1
    if ($LASTEXITCODE -ne 0 -or $version -notmatch [regex]::Escape($runtime.version)) {
        throw "Private Python installed but did not report version $($runtime.version)."
    }
    return $python
}

function Install-BackendDependencies([string]$Python) {
    $requirements = Join-Path $packageRoot 'backend\requirements-lock.txt'
    $backend = Join-Path $packageRoot 'backend'
    if (-not (Test-Path -LiteralPath $requirements -PathType Leaf) -or -not (Test-Path -LiteralPath $backend -PathType Container)) {
        throw 'ADIX backend payload is incomplete; dependency installation was refused.'
    }
    Write-Step 'Restoring pinned ADIX backend dependencies.'
    & $Python -m pip install --disable-pip-version-check --no-input -r $requirements
    if ($LASTEXITCODE -ne 0) {
        throw 'Pinned backend dependency installation failed.'
    }
    & $Python -m pip install --disable-pip-version-check --no-input --no-deps $backend
    if ($LASTEXITCODE -ne 0) {
        throw 'ADIX backend installation failed.'
    }
    & $Python -m pip check
    if ($LASTEXITCODE -ne 0) {
        throw 'Installed backend dependencies failed pip check.'
    }
}

function Save-ResumableDownload([string]$Uri, [string]$Target) {
    $parent = Split-Path -Parent $Target
    New-Item -ItemType Directory -Force -Path $parent | Out-Null
    $partial = "$Target.part"
    $attempt = 1
    while ($attempt -le 3) {
        $offset = if (Test-Path -LiteralPath $partial) {
            (Get-Item -LiteralPath $partial).Length
        } else {
            0
        }
        $request = [Net.HttpWebRequest]::Create($Uri)
        $request.UserAgent = 'ADIX-Installer/0.3.0'
        if ($offset -gt 0) {
            $request.AddRange([int64]$offset)
        }
        try {
            $response = $request.GetResponse()
            $status = [int]$response.StatusCode
            if ($offset -gt 0 -and $status -ne 206) {
                $response.Close()
                Remove-Item -LiteralPath $partial -Force
                $attemptedResume = $false
                continue
            }
            if ($offset -eq 0 -and $status -ne 200) {
                throw "Download returned HTTP $status."
            }
            $total = [int64]$response.ContentLength
            if ($total -gt 0 -and $offset -gt 0) {
                $total += $offset
            }
            $input = $response.GetResponseStream()
            $mode = if ($offset -gt 0) { [IO.FileMode]::Append } else { [IO.FileMode]::Create }
            $output = [IO.File]::Open($partial, $mode, [IO.FileAccess]::Write, [IO.FileShare]::None)
            try {
                $buffer = New-Object byte[] (1024 * 1024)
                $received = $offset
                do {
                    $read = $input.Read($buffer, 0, $buffer.Length)
                    if ($read -le 0) { break }
                    $output.Write($buffer, 0, $read)
                    $received += $read
                    if ($total -gt 0) {
                        $percent = [math]::Min(100, [math]::Round(($received / $total) * 100))
                        Write-Progress -Activity 'Downloading ADIX prerequisite' -Status "$percent% ($([math]::Round($received / 1MB, 1)) MB)" -PercentComplete $percent
                    }
                } while ($true)
            } finally {
                $output.Dispose()
                $input.Dispose()
                $response.Close()
            }
            Move-Item -LiteralPath $partial -Destination $Target -Force
            Write-Progress -Activity 'Downloading ADIX prerequisite' -Completed
            return
        } catch {
            if (Test-Path -LiteralPath $partial) {
                Write-Host "Download interrupted; the partial file will be resumed on retry." -ForegroundColor Yellow
            }
            if ($attempt -ge 3) {
                throw
            }
            $attempt++
            Write-Step "Retrying prerequisite download ($attempt of 3)."
            Start-Sleep -Seconds 2
        }
    }
    throw "Unable to download prerequisite after 3 attempts: $Uri"
}

function Expand-SafeZip([string]$Archive, [string]$Destination) {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $root = [IO.Path]::GetFullPath($Destination).TrimEnd('\') + '\'
    New-Item -ItemType Directory -Force -Path $Destination | Out-Null
    $zip = [IO.Compression.ZipFile]::OpenRead($Archive)
    try {
        foreach ($entry in $zip.Entries) {
            if ([string]::IsNullOrWhiteSpace($entry.FullName) -or $entry.FullName.EndsWith('/')) {
                continue
            }
            $destination = [IO.Path]::GetFullPath((Join-Path $Destination $entry.FullName))
            if (-not $destination.StartsWith($root, [StringComparison]::OrdinalIgnoreCase)) {
                throw "Unsafe path in prerequisite archive: $($entry.FullName)"
            }
            $parent = Split-Path -Parent $destination
            New-Item -ItemType Directory -Force -Path $parent | Out-Null
            [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $destination, $true)
        }
    } finally {
        $zip.Dispose()
    }
}

function Ensure-OllamaRuntime {
    $runtime = $manifest.local_ai.runtime
    $runtimeRoot = Join-Path $DataRoot "runtime\ollama-$($runtime.version)"
    $binary = Join-Path $runtimeRoot 'ollama.exe'
    if (Test-Path -LiteralPath $binary -PathType Leaf) {
        return $binary
    }
    $archive = Join-Path $DataRoot "downloads\ollama-windows-amd64-v$($runtime.version).zip"
    if (-not (Test-Path -LiteralPath $archive -PathType Leaf) -or (Get-FileSha256 $archive) -ne $runtime.sha256.ToLowerInvariant()) {
        if (Test-Path -LiteralPath $archive) {
            Remove-Item -LiteralPath $archive -Force
        }
        Write-Step "Downloading Ollama $($runtime.version) from the pinned release URL."
        Save-ResumableDownload -Uri $runtime.url -Target $archive
    }
    if ((Get-FileSha256 $archive) -ne $runtime.sha256.ToLowerInvariant()) {
        throw 'Ollama archive SHA-256 mismatch; installation was refused.'
    }
    $stage = Join-Path $DataRoot "runtime\.ollama-install-$([guid]::NewGuid().ToString('N'))"
    try {
        Write-Step 'Extracting the verified Ollama runtime.'
        Expand-SafeZip -Archive $archive -Destination $stage
        if (-not (Test-Path -LiteralPath (Join-Path $stage 'ollama.exe') -PathType Leaf)) {
            throw 'The verified Ollama archive did not contain ollama.exe.'
        }
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $binary) | Out-Null
        Move-Item -LiteralPath $stage -Destination $runtimeRoot
        $release = [ordered]@{
            version = $runtime.version
            url = $runtime.url
            sha256 = $runtime.sha256
            installed_at = (Get-Date).ToUniversalTime().ToString('o')
        }
        $release | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $runtimeRoot 'adix-release.json') -Encoding UTF8
    } finally {
        if (Test-Path -LiteralPath $stage) {
            Remove-Item -LiteralPath $stage -Recurse -Force
        }
    }
    return $binary
}

function Test-OllamaReachable {
    try {
        $response = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/version' -Method Get -TimeoutSec 2
        return [bool]($response.version -is [string] -and $response.version.Length -gt 0)
    } catch {
        return $false
    }
}

function Invoke-LocalModelPull([string]$Binary, [string]$Model, [bool]$OwnedRuntime) {
    $previousHost = $env:OLLAMA_HOST
    $previousModels = $env:OLLAMA_MODELS
    $env:OLLAMA_HOST = '127.0.0.1:11434'
    if ($OwnedRuntime) {
        $env:OLLAMA_MODELS = Join-Path $DataRoot 'models'
    }
    try {
        Write-Step "Downloading verified local model $Model."
        if ($Binary) {
            & $Binary pull $Model 2>&1 | ForEach-Object { Write-Host $_ }
            if ($LASTEXITCODE -ne 0) {
                throw "Ollama model download failed with exit code $LASTEXITCODE."
            }
        } else {
            $pull = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/pull' -Method Post `
                -ContentType 'application/json' -Body (@{model = $Model; stream = $false} | ConvertTo-Json) `
                -TimeoutSec 3600
            if (-not $pull) {
                throw 'Ollama returned an empty model download response.'
            }
        }
        $show = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/show' -Method Post `
            -ContentType 'application/json' -Body (@{model = $Model} | ConvertTo-Json) -TimeoutSec 30
        if (-not $show.model_info -or -not $show.model_info.'general.architecture') {
            throw 'Model was downloaded but Ollama did not report local model weights.'
        }
    } finally {
        if ($null -eq $previousHost) { Remove-Item Env:OLLAMA_HOST -ErrorAction SilentlyContinue } else { $env:OLLAMA_HOST = $previousHost }
        if ($null -eq $previousModels) { Remove-Item Env:OLLAMA_MODELS -ErrorAction SilentlyContinue } else { $env:OLLAMA_MODELS = $previousModels }
    }
}

function Start-OwnedOllama([string]$Binary) {
    $runtimeDir = Split-Path -Parent $Binary
    $logs = Join-Path $DataRoot 'logs'
    New-Item -ItemType Directory -Force -Path $logs | Out-Null
    $previousHost = $env:OLLAMA_HOST
    $previousModels = $env:OLLAMA_MODELS
    $env:OLLAMA_HOST = '127.0.0.1:11434'
    $env:OLLAMA_MODELS = Join-Path $DataRoot 'models'
    try {
        $process = Start-Process -FilePath $Binary -ArgumentList @('serve') -WorkingDirectory $runtimeDir `
            -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logs 'ollama-installer.log') `
            -RedirectStandardError (Join-Path $logs 'ollama-installer-error.log') -PassThru
    } finally {
        if ($null -eq $previousHost) { Remove-Item Env:OLLAMA_HOST -ErrorAction SilentlyContinue } else { $env:OLLAMA_HOST = $previousHost }
        if ($null -eq $previousModels) { Remove-Item Env:OLLAMA_MODELS -ErrorAction SilentlyContinue } else { $env:OLLAMA_MODELS = $previousModels }
    }
    for ($attempt = 0; $attempt -lt 60; $attempt++) {
        if ($process.HasExited) {
            throw "Ollama exited before becoming ready. See $logs."
        }
        if (Test-OllamaReachable) {
            return $process
        }
        Start-Sleep -Milliseconds 500
    }
    Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
    throw 'Ollama did not become ready within 30 seconds.'
}

$hardware = Get-HardwareProfile
$recommendation = Get-AiRecommendation -Hardware $hardware
$summary = [pscustomobject]@{
    product = [string]$manifest.product
    version = [string]$manifest.version
    data_root = $DataRoot
    python = [pscustomobject]@{
        version = [string]$manifest.python.version
        sha256 = [string]$manifest.python.sha256
        private_path = (Join-Path $packageRoot 'runtime\python\python.exe')
        installed = (Test-Path -LiteralPath (Join-Path $packageRoot 'runtime\python\python.exe') -PathType Leaf)
    }
    hardware = $hardware
    recommendation = $recommendation
    ollama_present = (Test-OllamaReachable)
}

if ($CheckOnly) {
    $summary | ConvertTo-Json -Depth 8
    exit 0
}
if (-not $Install) {
    throw 'Specify -CheckOnly for a read-only scan or -Install to apply the selected setup.'
}

if ($env:PROCESSOR_ARCHITECTURE -notmatch 'AMD64|IA64' -and $env:PROCESSOR_ARCHITEW6432 -notmatch 'AMD64') {
    throw 'ADIX production installer requires a 64-bit Windows process.'
}

if (-not $LocalAI -and $InstallModel) {
    $LocalAI = $true
}
Write-Step 'Preparing the private ADIX runtime.'
$python = Ensure-PrivatePythonRuntime
Install-BackendDependencies -Python $python
if (-not $LocalAI) {
    Write-Step 'Core ADIX runtime is ready. Local AI components were not selected.'
    exit 0
}

Write-Step "Detected $($hardware.ram_gb) GB RAM, $($hardware.cpu_cores) logical CPU cores, GPU '$($hardware.gpu)'."
Write-Step "AI recommendation: $($recommendation.profile). Cloud fallback is explicitly OFF."
if (-not $recommendation.can_install_model) {
    if ($InstallModel) {
        throw "The selected PC is not safe for $($manifest.local_ai.models[0].id): $($recommendation.reason)"
    }
    Write-Step "Core ADIX can continue without a local model. $($recommendation.reason)" 
    exit 0
}

$binary = if ($summary.ollama_present) {
    $path = Get-Command ollama.exe -ErrorAction SilentlyContinue
    if ($path) { $path.Source } else { $null }
} else {
    Ensure-OllamaRuntime
}
$owned = $false
$server = $null
try {
    if (-not (Test-OllamaReachable)) {
        $server = Start-OwnedOllama -Binary $binary
        $owned = $true
    }
    if ($InstallModel) {
        Invoke-LocalModelPull -Binary $binary -Model $recommendation.model -OwnedRuntime $owned
        Write-Step "Local model $($recommendation.model) is ready."
    } else {
        Write-Step "Ollama runtime is ready. Model download was not selected."
    }
} finally {
    if ($owned -and $server -and -not $server.HasExited) {
        Stop-Process -Id $server.Id -Force -ErrorAction SilentlyContinue
    }
}
Write-Step 'Adaptive setup completed. ADIX will re-check local AI when it starts.'
