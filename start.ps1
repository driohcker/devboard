param(
    [switch]$NoOpen,
    [switch]$Foreground,
    [int]$Port = 8765
)

$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $root

function Test-Python3 {
    param([string]$Executable, [string[]]$Prefix)
    if ([string]::IsNullOrWhiteSpace($Executable)) { return $false }
    $command = Get-Command $Executable -ErrorAction SilentlyContinue
    if (-not $command) { return $false }
    try {
        $arguments = @($Prefix) + @('-c', 'import sys; print(sys.version_info[0])')
        $version = & $command.Source @arguments 2>$null
        return ($LASTEXITCODE -eq 0 -and "$version".Trim() -eq '3')
    } catch {
        return $false
    }
}

# Search order: explicit override, Python launcher, PATH, then per-user installs.
$candidates = @()
if ($env:DEVBOARD_PYTHON) {
    $candidates += @{ Exe = $env:DEVBOARD_PYTHON; Prefix = @() }
}
$candidates += @{ Exe = 'py'; Prefix = @('-3') }
$candidates += @{ Exe = 'python'; Prefix = @() }
$localPythons = Get-ChildItem -Path (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python3*\python.exe') -ErrorAction SilentlyContinue |
    Sort-Object FullName -Descending
foreach ($item in $localPythons) {
    $candidates += @{ Exe = $item.FullName; Prefix = @() }
}

$python = $null
foreach ($candidate in $candidates) {
    if (Test-Python3 -Executable $candidate.Exe -Prefix $candidate.Prefix) {
        $python = $candidate
        break
    }
}

if (-not $python) {
    Write-Host '未找到 Python 3。请安装 Python 3.10 或更高版本，'
    Write-Host '或者设置环境变量 DEVBOARD_PYTHON 指向 python.exe。'
    Read-Host '按回车退出'
    exit 1
}

$dist = Join-Path $root 'frontend\dist\index.html'
if (-not (Test-Path -LiteralPath $dist)) {
    Write-Host '前端尚未构建。请先在 frontend 目录执行：'
    Write-Host '  pnpm install'
    Write-Host '  pnpm build'
    Read-Host '按回车退出'
    exit 1
}

Write-Host "使用 Python：$($python.Exe)"
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'

$server = Join-Path $root 'backend\server.py'
$serverArguments = @('"' + $server + '"', '--port', "$Port")
if (-not $NoOpen) {
    $serverArguments += '--open'
}

# Start in the background by default so the browser remains the only window.
# Use -Foreground when you want the server log in this console.
if (-not $Foreground) {
    $startArguments = @($python.Prefix) + $serverArguments
    Start-Process -FilePath $python.Exe -ArgumentList $startArguments -WindowStyle Hidden
    Write-Host "DevBoard 已在后台启动：http://127.0.0.1:$Port/"
    Write-Host '要停止服务，请点击页面左下角“退出工具”，或运行 stop.cmd。'
    exit 0
}

try {
    $Host.UI.RawUI.WindowTitle = 'DevBoard - 按 Ctrl+C 停止服务'
} catch {
}
$arguments = @($python.Prefix) + $serverArguments
& $python.Exe @arguments
if ($LASTEXITCODE -ne 0) {
    Write-Host 'DevBoard 启动失败，请查看上面的错误信息。'
    Read-Host '按回车退出'
    exit $LASTEXITCODE
}
