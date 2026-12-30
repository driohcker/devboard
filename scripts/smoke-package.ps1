[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$ExecutablePath,
    [int]$Port = 8790,
    [string]$DataDir = '',
    [switch]$KeepData
)

$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSVersion.Major -lt 7) {
    throw 'smoke-package.ps1 requires PowerShell 7 (pwsh).'
}

$exe = [System.IO.Path]::GetFullPath($ExecutablePath)
if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) {
    throw "Executable not found: $exe"
}
if (Get-Command Get-NetTCPConnection -ErrorAction SilentlyContinue) {
    $busy = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if ($busy) {
        throw "Port $Port is already in use."
    }
}

$temporaryData = [string]::IsNullOrWhiteSpace($DataDir)
if ($temporaryData) {
    $DataDir = Join-Path ([System.IO.Path]::GetTempPath()) ("devboard-smoke-" + [guid]::NewGuid().ToString('N'))
}
$dataFull = [System.IO.Path]::GetFullPath($DataDir)
New-Item -ItemType Directory -Path $dataFull -Force | Out-Null

$oldDataDir = $env:DEVBOARD_DATA_DIR
$oldActor = $env:DEVBOARD_ACTOR
$oldNoDialog = $env:DEVBOARD_NO_DIALOG
$oldPythonUtf8 = $env:PYTHONUTF8
$oldPythonIoEncoding = $env:PYTHONIOENCODING
$env:DEVBOARD_DATA_DIR = $dataFull
$env:DEVBOARD_ACTOR = 'Smoke Test'
$env:DEVBOARD_NO_DIALOG = '1'
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$base = "http://127.0.0.1:$Port"
$stdoutLog = Join-Path $dataFull 'smoke-stdout.log'
$stderrLog = Join-Path $dataFull 'smoke-stderr.log'
$process = $null
$success = $false

try {
    Write-Host "Starting $exe ..."
    # Redirecting stdio keeps windowed builds testable in non-interactive CI
    # sessions and captures PyInstaller/bootstrap errors if startup fails.
    $process = Start-Process -FilePath $exe -ArgumentList @('--port', "$Port", '--no-open') `
        -PassThru -RedirectStandardOutput $stdoutLog -RedirectStandardError $stderrLog
    $health = $null
    $deadline = (Get-Date).AddSeconds(35)
    while ((Get-Date) -lt $deadline) {
        if ($process.HasExited) {
            throw "DevBoard exited before becoming ready (exit code $($process.ExitCode))."
        }
        try {
            $health = Invoke-RestMethod -Uri "$base/api/health" -NoProxy -TimeoutSec 2
            if ($health.ok) { break }
        } catch {
            Start-Sleep -Milliseconds 400
        }
    }
    if (-not $health -or -not $health.ok) {
        throw 'DevBoard did not answer /api/health within 35 seconds.'
    }
    if ($health.app -ne 'DevBoard') {
        throw "Unexpected application identity: $($health.app)"
    }
    Write-Host "Health: $($health.app) $($health.version) (process $($process.Id))"

    $html = (Invoke-WebRequest -Uri "$base/" -NoProxy -TimeoutSec 5).Content
    $assets = [regex]::Matches($html, '/assets/index-[A-Za-z0-9_-]+\.(js|css)') | ForEach-Object { $_.Value }
    if (-not $assets) {
        throw 'The built frontend is missing from the package.'
    }
    foreach ($asset in $assets) {
        $response = Invoke-WebRequest -Uri "$base$asset" -NoProxy -TimeoutSec 5
        if ($response.StatusCode -ne 200 -or $response.RawContentLength -le 0) {
            throw "Static asset failed: $asset"
        }
    }
    Write-Host "Static assets OK: $($assets.Count)"

    $system = Invoke-RestMethod -Uri "$base/api/systems" -Method Post -NoProxy -TimeoutSec 10 `
        -ContentType 'application/json' -Body (@{
            name = 'Smoke system'
            description = 'Packaged application verification'
        } | ConvertTo-Json)
    $requirement = Invoke-RestMethod -Uri "$base/api/requirements" -Method Post -NoProxy -TimeoutSec 10 `
        -ContentType 'application/json' -Body (@{
            system_id = $system.id
            title = 'Smoke requirement'
            description = '**Packaged** application check'
            type = 'testing'
            priority = 'P1'
            status = 'planned'
        } | ConvertTo-Json)
    $png = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='
    $image = Invoke-RestMethod -Uri "$base/api/images" -Method Post -NoProxy -TimeoutSec 10 `
        -ContentType 'application/json' -Body (@{
            requirement_id = $requirement.id
            filename = 'smoke.png'
            data_url = "data:image/png;base64,$png"
        } | ConvertTo-Json)
    $completed = Invoke-RestMethod -Uri "$base/api/requirements/$($requirement.id)/complete" -Method Post -NoProxy -TimeoutSec 10 `
        -ContentType 'application/json' -Body (@{
            note = "Completed by the packaging smoke test.`n`n![smoke]($($image.url))"
        } | ConvertTo-Json)
    if ($completed.status -ne 'done' -or -not $completed.completed_at) {
        throw 'Completion state was not persisted.'
    }
    $imageResponse = Invoke-WebRequest -Uri "$base$($image.url)" -NoProxy -TimeoutSec 10
    if ($imageResponse.StatusCode -ne 200 -or $imageResponse.RawContentLength -ne $image.byte_size) {
        throw 'Uploaded image could not be read back.'
    }
    $export = Invoke-RestMethod -Uri "$base/api/export" -NoProxy -TimeoutSec 10
    if ($export.version -ne $health.version -or @($export.images).Count -lt 1) {
        throw 'Export response is missing expected data.'
    }
    Write-Host "API checks OK: system #$($system.id), requirement #$($requirement.id), version $($export.version)"
    $success = $true
}
finally {
    if ($process) {
        if (-not $process.HasExited) {
            try {
                Invoke-RestMethod -Uri "$base/api/shutdown" -Method Post -NoProxy -TimeoutSec 3 | Out-Null
            } catch {
            }
            if (-not $process.WaitForExit(5000)) {
                Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
            }
            Write-Host "Process stopped (exit code $($process.ExitCode))."
        }
    }
    if (-not $success) {
        foreach ($logPath in @($stdoutLog, $stderrLog, (Join-Path $dataFull 'server.log'))) {
            if (Test-Path -LiteralPath $logPath) {
                Write-Host "--- $([System.IO.Path]::GetFileName($logPath)) ---"
                Get-Content -LiteralPath $logPath -Tail 30 -ErrorAction SilentlyContinue
            }
        }
    }
    $env:DEVBOARD_DATA_DIR = $oldDataDir
    $env:DEVBOARD_ACTOR = $oldActor
    $env:DEVBOARD_NO_DIALOG = $oldNoDialog
    $env:PYTHONUTF8 = $oldPythonUtf8
    $env:PYTHONIOENCODING = $oldPythonIoEncoding
    if ($temporaryData -and -not $KeepData -and (Test-Path -LiteralPath $dataFull)) {
        Remove-Item -LiteralPath $dataFull -Recurse -Force
    }
}

if (-not $success) {
    throw 'Packaging smoke test failed.'
}
Write-Host 'Packaging smoke test passed.'
