# Build a self-contained Windows bundle and zip it.
#
#   powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1 0.13.2
#
# Expects PyQt6 + PyInstaller + Pillow to already be installed in the active Python.
param(
    [Parameter(Mandatory = $true)]
    [string]$Version
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Build = Join-Path $Root "build"
$Dist = Join-Path $Root "release"
$Name = "Cut-Macker-$Version-Windows-x64"

if (Test-Path (Join-Path $Build "dist")) { Remove-Item -Recurse -Force (Join-Path $Build "dist") }
if (Test-Path (Join-Path $Build "work")) { Remove-Item -Recurse -Force (Join-Path $Build "work") }
New-Item -ItemType Directory -Force -Path $Build | Out-Null
New-Item -ItemType Directory -Force -Path $Dist | Out-Null

python packaging/make_icon.py --png "$Build/icon_1024.png" --ico "$Build/Cut-Macker.ico"
if ($LASTEXITCODE -ne 0) { throw "icon generation failed" }

python -m PyInstaller `
    --noconfirm --clean --windowed `
    --name Cut-Macker `
    --icon "$Build/Cut-Macker.ico" `
    --distpath "$Build/dist" `
    --workpath "$Build/work" `
    "$Root/run.py"
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

$Exe = Join-Path $Build "dist/Cut-Macker/Cut-Macker.exe"
if (-not (Test-Path $Exe)) { throw "expected executable missing: $Exe" }

$Zip = Join-Path $Dist "$Name.zip"
if (Test-Path $Zip) { Remove-Item -Force $Zip }
Compress-Archive -Path (Join-Path $Build "dist/Cut-Macker") -DestinationPath $Zip -Force
Write-Host "built $Zip"
