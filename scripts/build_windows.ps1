[CmdletBinding()]
param([string]$Python = "python")
$ErrorActionPreference = "Stop"
if ($env:OS -ne "Windows_NT") { throw "Build must run on Windows." }
$Root = Split-Path -Parent $PSScriptRoot
Push-Location $Root
try {
    & $Python -c "import sys,struct; assert sys.version_info >= (3,12); assert struct.calcsize('P') == 8; import PyInstaller, PySide6.QtWebEngineWidgets, selenium, requests, bs4; print(sys.version)"
    if ($LASTEXITCODE -ne 0) { throw "Use 64-bit Python 3.12+ and install requirements-build.txt." }
    & $Python scripts/generate_app_icon.py
    if ($LASTEXITCODE -ne 0) { throw "Application icon generation failed." }
    & $Python -m PyInstaller --noconfirm --clean --distpath "$Root/dist" --workpath "$Root/build" "$Root/packaging/UniversalScraperBuilder.spec"
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed." }
    $Bundle = Join-Path $Root "dist/UniversalScraperBuilder"
    $Exe = Join-Path $Bundle "UniversalScraperBuilder.exe"
    if (!(Test-Path -LiteralPath $Exe -PathType Leaf)) { throw "Executable missing." }
    foreach ($File in @("QtWebEngineProcess.exe", "selenium-manager.exe", "qwindows.dll", "qtwebengine_resources.pak", "icudtl.dat")) {
        if (!(Get-ChildItem -LiteralPath $Bundle -Recurse -File -Filter $File | Select-Object -First 1)) {
            throw "Required bundled component missing: $File"
        }
    }
    $Expected = & $Python main.py --version
    if ($LASTEXITCODE -ne 0) { throw "Source version check failed." }
    $Actual = & $Exe --version
    if ($LASTEXITCODE -ne 0 -or ($Actual -join "`n") -ne ($Expected -join "`n")) { throw "Packaged version check failed." }
    Write-Host "Build and component checks passed: $Exe"
    Write-Host $Actual
    Write-Host "Keep the entire bundle directory together. Manual GUI validation remains required."
} finally {
    Pop-Location
}
