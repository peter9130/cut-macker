# Build the Windows bundle, the portable zip and the Inno Setup installer.
#
#   powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1 0.13.2
#
# Expects PyQt6 + PyInstaller + Pillow in the active Python, and Inno Setup 6
# (ISCC.exe) on the machine — GitHub's windows-latest image ships it.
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

# --- icon ---------------------------------------------------------------
python packaging/make_icon.py --png "$Build/icon_1024.png" --ico "$Build/Cut-Macker.ico"
if ($LASTEXITCODE -ne 0) { throw "icon generation failed" }

# --- exe version resource (Explorer > Properties shows the real version) --
$Parts = @($Version.Split(".") | ForEach-Object { [int]$_ })
while ($Parts.Count -lt 4) { $Parts += 0 }
$Nums = ($Parts[0..3] -join ", ")
$VersionInfo = @"
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=($Nums),
    prodvers=($Nums),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable('040904B0', [
        StringStruct('FileVersion', '$Version'),
        StringStruct('ProductVersion', '$Version'),
        StringStruct('ProductName', 'Cut-Macker'),
        StringStruct('FileDescription', 'Cut-Macker 3D Design Studio'),
        StringStruct('InternalName', 'Cut-Macker'),
        StringStruct('OriginalFilename', 'Cut-Macker.exe')
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"@
$VersionFile = Join-Path $Build "version_info.txt"
# ASCII keeps the file BOM-free: PyInstaller parses it as a Python literal.
Set-Content -Path $VersionFile -Value $VersionInfo -Encoding ascii

# --- PyInstaller bundle -------------------------------------------------
python -m PyInstaller `
    --noconfirm --clean --windowed `
    --name Cut-Macker `
    --icon "$Build/Cut-Macker.ico" `
    --version-file "$VersionFile" `
    --distpath "$Build/dist" `
    --workpath "$Build/work" `
    "$Root/run.py"
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

$Exe = Join-Path $Build "dist/Cut-Macker/Cut-Macker.exe"
if (-not (Test-Path $Exe)) { throw "expected executable missing: $Exe" }

# --- portable zip -------------------------------------------------------
$Zip = Join-Path $Dist "$Name.zip"
if (Test-Path $Zip) { Remove-Item -Force $Zip }
Compress-Archive -Path (Join-Path $Build "dist/Cut-Macker") -DestinationPath $Zip -Force
Write-Host "built $Zip"

# --- installer ----------------------------------------------------------
$Iscc = Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"
if (-not (Test-Path $Iscc)) {
    $Cmd = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($Cmd) { $Iscc = $Cmd.Source }
}
if (-not (Test-Path $Iscc)) { throw "Inno Setup 6 (ISCC.exe) not found; install it or run choco install innosetup" }

$ZhIsl = Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\Languages\ChineseSimplified.isl"
$IsccArgs = @()
if (Test-Path $ZhIsl) { $IsccArgs += "/DHasChinese" }
$IsccArgs += "/DAppVersion=$Version"
$IsccArgs += "packaging/windows-installer.iss"
& $Iscc @IsccArgs
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed with exit code $LASTEXITCODE" }

$Setup = Join-Path $Dist "$Name-Setup.exe"
if (-not (Test-Path $Setup)) { throw "installer missing: $Setup" }
Write-Host "built $Setup"
