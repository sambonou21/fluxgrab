# Build FluxGrab: PyInstaller one-dir + Inno Setup installer.
# Usage: .\build.ps1 [-SkipInstaller]
param([switch]$SkipInstaller)
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$venvPy = Join-Path $root '.venv\Scripts\python.exe'
if (Test-Path $venvPy) {
    $python = $venvPy
} elseif (Test-Path '..\disk-cleaner\.venv\Scripts\python.exe') {
    $python = (Resolve-Path '..\disk-cleaner\.venv\Scripts\python.exe').Path
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $python = (Get-Command python).Source
} else {
    throw 'Python introuvable (ni .venv local, ni python dans le PATH)'
}

# ffmpeg binary from imageio-ffmpeg, bundled beside the executable.
$ffmpeg = $null
try {
    $ffmpeg = (& $python -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())" 2>$null | Select-Object -Last 1)
    if ($ffmpeg -and -not (Test-Path $ffmpeg)) { $ffmpeg = $null }
} catch { $ffmpeg = $null }

$pyiArgs = @(
    '--noconfirm', '--clean', '--windowed',
    '--name', 'FluxGrab',
    '--icon', 'assets\icon.ico',
    '--add-data', 'assets;assets',
    '--collect-submodules', 'yt_dlp',
    '--hidden-import', 'yt_dlp',
    '--exclude-module', 'imageio_ffmpeg',
    '--exclude-module', 'PySide6.QtWebEngineCore',
    '--exclude-module', 'PySide6.QtWebEngineWidgets',
    '--exclude-module', 'PySide6.QtPdf'
)
if ($ffmpeg) {
    # Bundle under the fixed name FluxGrab expects: _internal\ffmpeg\ffmpeg.exe
    $stage = Join-Path $env:TEMP 'fluxgrab-ffmpeg'
    New-Item -ItemType Directory -Force -Path $stage | Out-Null
    Copy-Item $ffmpeg (Join-Path $stage 'ffmpeg.exe') -Force
    $pyiArgs += @('--add-binary', "$(Join-Path $stage 'ffmpeg.exe');ffmpeg")
    Write-Host "ffmpeg embarque : $ffmpeg"
} else {
    Write-Warning 'ffmpeg introuvable (pip install imageio-ffmpeg) : build sans ffmpeg.'
}

Remove-Item (Join-Path $root 'FluxGrab.spec') -ErrorAction SilentlyContinue
Remove-Item (Join-Path $root 'dist\FluxGrab') -Recurse -Force -ErrorAction SilentlyContinue

& $python -m PyInstaller @pyiArgs main.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller a echoue (code $LASTEXITCODE)" }

$exe = Join-Path $root 'dist\FluxGrab\FluxGrab.exe'
if ($SkipInstaller) {
    Write-Host "OK -> $exe (installateur Inno ignore)"
    exit 0
}

$iscc = Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 6\ISCC.exe'
& $iscc 'installer.iss'
if ($LASTEXITCODE -ne 0) { throw "ISCC a echoue (code $LASTEXITCODE)" }

$version = (Select-String -Path 'installer.iss' -Pattern '#define MyAppVersion "([^"]+)"').Matches[0].Groups[1].Value
$setup = Join-Path $root "installer\FluxGrab-Setup-$version.exe"
Write-Host "OK -> $setup"
