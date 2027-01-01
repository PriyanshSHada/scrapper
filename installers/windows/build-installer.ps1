$ErrorActionPreference = "Stop"

$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$OutputDir = Join-Path $ProjectRoot "dist\windows"

Set-Location $ProjectRoot
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

python -m pip install --upgrade pip
python -m pip install pyinstaller
python -m pip install -e .

python -m PyInstaller `
  --clean `
  --noconfirm `
  --windowed `
  --name ScrapeForge `
  --add-data "config.yaml;." `
  --add-data "scrapeforge/plugins;scrapeforge/plugins" `
  scrapeforge/gui.py

$InstallerScript = Join-Path $PSScriptRoot "scrapeforge-installer.nsi"
$Makensis = Get-Command makensis -ErrorAction SilentlyContinue
if (-not $Makensis) {
    throw "NSIS (makensis) is required to create ScrapeForge-Setup.exe."
}

& $Makensis.Source "/DPROJECT_ROOT=$ProjectRoot" "/DINSTALLER_OUTPUT=$OutputDir" $InstallerScript
Write-Host "Windows installer created in $OutputDir"
