# Build portable single-file exe, intermediate onedir bundle, and Inno Setup installer for AGY Fix.
param(
    [string]$Python = "D:\Python\python.exe",
    [string]$Version = "1.0.0"
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

Write-Host "[1/3] Building portable onefile exe..."
& $Python -m PyInstaller --noconfirm --clean --workpath "build" --distpath "dist" "build_config\AGY Fix.spec"
if ($LASTEXITCODE -ne 0) { throw "PyInstaller onefile failed ($LASTEXITCODE)" }

Write-Host "[2/3] Building fast-launch onedir bundle (into build\AGYFixApp)..."
& $Python -m PyInstaller --noconfirm --clean --workpath "build" --distpath "build" "build_config\AGY Fix Dir.spec"
if ($LASTEXITCODE -ne 0) { throw "PyInstaller onedir failed ($LASTEXITCODE)" }

$iscc = Join-Path $root ".tools\InnoSetup\ISCC.exe"
if (-not (Test-Path $iscc)) {
    throw "Inno Setup compiler not found at $iscc. Install Inno Setup 7 or set it up under .tools\InnoSetup."
}
Write-Host "[3/3] Building installer with Inno Setup..."
& $iscc "/DMyAppVersion=$Version" (Join-Path $root "installer\AGYFix.iss")
if ($LASTEXITCODE -ne 0) { throw "ISCC failed ($LASTEXITCODE)" }

Write-Host "Done: dist\AGY Fix.exe + dist\AGYFix-Setup-$Version.exe"
