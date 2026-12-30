[CmdletBinding()]
param(
    [string]$Version = '',
    [string]$OutputDir = '',
    [switch]$SkipVenvInstall
)

$ErrorActionPreference = 'Stop'

$root = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$serverFile = Join-Path $root 'backend\server.py'
$sourceText = Get-Content -LiteralPath $serverFile -Raw
if ($sourceText -notmatch 'APP_VERSION = "([^"]+)"') {
    throw 'Could not read APP_VERSION from backend/server.py'
}
$sourceVersion = $Matches[1]
if ([string]::IsNullOrWhiteSpace($Version)) {
    $Version = $sourceVersion
}
if ($Version -ne $sourceVersion) {
    throw "Version mismatch: requested $Version, backend/server.py has $sourceVersion"
}
if ($Version -notmatch '^\d+\.\d+\.\d+([-.+][0-9A-Za-z.-]+)?$') {
    throw "Invalid version: $Version"
}
$packageVersion = (Get-Content -LiteralPath (Join-Path $root 'frontend\package.json') -Raw | ConvertFrom-Json).version
if ($packageVersion -ne $sourceVersion) {
    throw "Version mismatch: backend/server.py has $sourceVersion, frontend/package.json has $packageVersion"
}

$distIndex = Join-Path $root 'frontend\dist\index.html'
if (-not (Test-Path -LiteralPath $distIndex)) {
    throw 'Frontend build not found. Run "pnpm install && pnpm build" in frontend first.'
}
foreach ($required in @('LICENSE', 'THIRD_PARTY_NOTICES.md')) {
    if (-not (Test-Path -LiteralPath (Join-Path $root $required))) {
        throw "$required is missing from the repository root."
    }
}

if ([string]::IsNullOrWhiteSpace($OutputDir)) {
    $OutputDir = Join-Path $root 'release'
} elseif (-not [System.IO.Path]::IsPathRooted($OutputDir)) {
    $OutputDir = Join-Path $root $OutputDir
}
$outputFull = [System.IO.Path]::GetFullPath($OutputDir)
if (-not (Test-Path -LiteralPath $outputFull)) {
    New-Item -ItemType Directory -Path $outputFull -Force | Out-Null
}

function Invoke-Checked {
    param(
        [Parameter(Mandatory = $true)][string]$FilePath,
        [Parameter(Mandatory = $true)][string[]]$Arguments
    )
    & $FilePath @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed with exit code $LASTEXITCODE`: $FilePath"
    }
}

$basePython = $env:DEVBOARD_BUILD_PYTHON
if ([string]::IsNullOrWhiteSpace($basePython)) {
    $command = Get-Command python -ErrorAction SilentlyContinue
    if (-not $command) {
        $command = Get-Command py -ErrorAction SilentlyContinue
    }
    if (-not $command) {
        throw 'Python 3.10+ is required to build. Set DEVBOARD_BUILD_PYTHON if python is not on PATH.'
    }
    $basePython = $command.Source
}
if (-not (Test-Path -LiteralPath $basePython)) {
    throw "Build Python not found: $basePython"
}

$buildRoot = Join-Path $root '.build'
$venv = Join-Path $buildRoot 'pyinstaller-venv'
$venvPython = Join-Path $venv 'Scripts\python.exe'
if (-not (Test-Path -LiteralPath $venvPython)) {
    Write-Host 'Creating isolated PyInstaller environment ...'
    New-Item -ItemType Directory -Path $buildRoot -Force | Out-Null
    Invoke-Checked -FilePath $basePython -Arguments @('-m', 'venv', $venv)
}
if (-not $SkipVenvInstall) {
    Write-Host 'Installing PyInstaller 6.22.3 ...'
    Invoke-Checked -FilePath $venvPython -Arguments @(
        '-m', 'pip', 'install', '--disable-pip-version-check', '--quiet', 'pyinstaller==6.22.3'
    )
}

$distPath = Join-Path $buildRoot 'dist'
$workPath = Join-Path $buildRoot 'work'
$specPath = Join-Path $PSScriptRoot 'devboard.spec'
$env:DEVBOARD_VERSION = $Version
Write-Host "Building DevBoard $Version ..."
Invoke-Checked -FilePath $venvPython -Arguments @(
    '-m', 'PyInstaller', '--noconfirm', '--clean',
    '--distpath', $distPath,
    '--workpath', $workPath,
    $specPath
)
$builtFolder = Join-Path $distPath 'DevBoard'
$builtExe = Join-Path $builtFolder 'DevBoard.exe'
if (-not (Test-Path -LiteralPath $builtExe)) {
    throw "PyInstaller did not produce $builtExe"
}

$baseName = "DevBoard-$Version-windows-x64"
$stage = Join-Path $outputFull $baseName
$zipPath = Join-Path $outputFull "$baseName.zip"
$sumsPath = Join-Path $outputFull 'SHA256SUMS.txt'
foreach ($existing in @($stage, $zipPath, $sumsPath)) {
    if (Test-Path -LiteralPath $existing) {
        Remove-Item -LiteralPath $existing -Recurse -Force
    }
}
New-Item -ItemType Directory -Path $stage -Force | Out-Null
Copy-Item -LiteralPath $builtExe -Destination (Join-Path $stage 'DevBoard.exe')
Copy-Item -LiteralPath (Join-Path $builtFolder '_internal') -Destination (Join-Path $stage '_internal') -Recurse
Copy-Item -LiteralPath (Join-Path $root 'LICENSE') -Destination (Join-Path $stage 'LICENSE')
Copy-Item -LiteralPath (Join-Path $root 'THIRD_PARTY_NOTICES.md') -Destination (Join-Path $stage 'THIRD_PARTY_NOTICES.md')

$portableReadme = @"
DevBoard $Version - Windows x64
================================

启动
----
1. 建议先解压整个文件夹，再双击 DevBoard.exe（不要直接在压缩包里运行）。
2. 浏览器会自动打开 http://127.0.0.1:8765/。首次启动需要解压运行时，可能稍慢。
3. 如果 8765 端口已经被一个正在运行的 DevBoard 使用，程序会直接打开已有页面。
   如果被其他程序占用，请使用 --port 指定其他端口。

数据
----
- 默认数据文件：%LOCALAPPDATA%\DevBoard\devboard.db
- 默认日志文件：%LOCALAPPDATA%\DevBoard\server.log
- 可用 --db 指定其他数据库文件，例如：
    DevBoard.exe --db D:\DevBoardData\devboard.db
- 备份：页面左下角“导出数据”可下载包含图片的 JSON 备份，也可以直接复制 devboard.db。

退出
----
- 点击页面左下角“退出工具”，或在该页面按提示停止服务。
- 关闭浏览器不会停止后台服务。

命令行选项
----------
  DevBoard.exe --port 8765       指定端口（默认 8765）
  DevBoard.exe --no-open         启动时不自动打开浏览器
  DevBoard.exe --host 127.0.0.1  监听地址（默认仅本机）
  DevBoard.exe --db <path>       指定 SQLite 数据文件

安全提示
--------
- 本程序未进行代码签名。Windows SmartScreen 可能提示“未知发布者”。
  请先核对 SHA256SUMS.txt 中的 SHA256，再决定是否运行。
- 服务默认只监听 127.0.0.1，不要将 --host 设置为 0.0.0.0 暴露到不可信网络；
  当前版本没有登录和权限控制。

运行要求
--------
- Windows 10/11 x64。
- 不需要安装 Python、Node.js、Git 或任何运行时。

许可
----
- 本项目以 MIT License 开源，见 LICENSE。
- 第三方组件许可见 THIRD_PARTY_NOTICES.md。
- 项目主页与问题反馈见 Release 页面或仓库地址。
"@
Set-Content -LiteralPath (Join-Path $stage 'README.txt') -Value $portableReadme -Encoding UTF8

Compress-Archive -LiteralPath $stage -DestinationPath $zipPath -CompressionLevel Optimal

$checksumLines = foreach ($artifact in @($zipPath)) {
    $hash = (Get-FileHash -LiteralPath $artifact -Algorithm SHA256).Hash.ToLowerInvariant()
    "$hash  $([System.IO.Path]::GetFileName($artifact))"
}
Set-Content -LiteralPath $sumsPath -Value $checksumLines -Encoding ascii

Write-Host ''
Write-Host 'Build complete:'
Write-Host "  $zipPath"
Write-Host "  $sumsPath"
Write-Host ''
Get-Content -LiteralPath $sumsPath
