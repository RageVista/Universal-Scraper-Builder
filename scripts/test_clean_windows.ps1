[CmdletBinding()]
param([string]$BundlePath, [switch]$BrowserSoftware)
$ErrorActionPreference = "Stop"
if ($env:OS -ne "Windows_NT") { throw "This test requires Windows." }
if (!$BundlePath) {
    $BundlePath = Join-Path (Split-Path -Parent $PSScriptRoot) "dist/UniversalScraperBuilder"
}
$Source = (Resolve-Path -LiteralPath $BundlePath).Path
if (!(Test-Path -LiteralPath (Join-Path $Source "UniversalScraperBuilder.exe") -PathType Leaf)) {
    throw "Build the Windows executable first."
}
$Root = Join-Path ([IO.Path]::GetTempPath()) ("USB Clean Test " + [guid]::NewGuid().ToString("N"))
$Bundle = Join-Path $Root "Application"
$Data = Join-Path $Root "Test Data"
$Work = Join-Path $Root "Working Directory"
New-Item -ItemType Directory -Path $Root,$Work | Out-Null
Copy-Item -LiteralPath $Source -Destination $Bundle -Recurse
$Exe = Join-Path $Bundle "UniversalScraperBuilder.exe"
$Names = @("PATH","PYTHONHOME","PYTHONPATH","VIRTUAL_ENV","QT_PLUGIN_PATH","QT_QPA_PLATFORM_PLUGIN_PATH","QTWEBENGINEPROCESS_PATH","QTWEBENGINE_RESOURCES_PATH","QTWEBENGINE_LOCALES_PATH","QTWEBENGINE_CHROMIUM_FLAGS","QML2_IMPORT_PATH","QML_IMPORT_PATH")
$Saved = @{}
foreach ($Name in $Names) { $Saved[$Name] = [Environment]::GetEnvironmentVariable($Name,"Process") }
function Invoke-VersionCheck {
    $Out = Join-Path $Root "version.stdout.txt"
    $Err = Join-Path $Root "version.stderr.txt"
    $Process = Start-Process -FilePath $Exe -ArgumentList "--version" -WorkingDirectory $Work -PassThru -RedirectStandardOutput $Out -RedirectStandardError $Err
    if (!$Process.WaitForExit(30000)) {
        $Process.Kill()
        throw "Packaged version check timed out."
    }
    $Process.Refresh()
    $Text = (Get-Content -LiteralPath $Out -Raw).Trim()
    if ($Process.ExitCode -ne 0 -or $Text -notmatch "^Universal Scraper Builder \d+\.\d+\.\d+(-[A-Za-z0-9.-]+)? \(P10\.[45]\)$") {
        throw "Version check failed: $Text. See $Err"
    }
    if (Test-Path -LiteralPath $Data) { throw "Version check unexpectedly created test data." }
    Write-Host "Packaged version: $Text"
}
try {
    foreach ($Name in $Names) { [Environment]::SetEnvironmentVariable($Name,$null,"Process") }
    $env:PATH = "$env:SystemRoot\System32;$env:SystemRoot;$env:SystemRoot\System32\Wbem"
    Write-Host "Isolated test root: $Root"
    Write-Host "Executable: $Exe"
    Write-Host "Test data: $Data"
    Invoke-VersionCheck
    $Args = '--data-dir "' + $Data + '"'
    if ($BrowserSoftware) { $Args += " --browser-software" }
    Write-Host "Complete the manual smoke checks and close the application to continue."
    $Process = Start-Process -FilePath $Exe -ArgumentList $Args -WorkingDirectory $Work -PassThru
    $Process.WaitForExit()
    $Process.Refresh()
    if ($Process.ExitCode -ne 0) { throw "Application exited with code $($Process.ExitCode)." }
    foreach ($File in @("sites.sqlite3","history.sqlite3","scraper_builder.log")) {
        if (!(Test-Path -LiteralPath (Join-Path $Data $File) -PathType Leaf)) { throw "Expected isolated file missing: $File" }
    }
    Write-Host "Isolated launch and data checks passed."
    Write-Host "Reopening the same isolated data directory. Verify saved test data, then close."
    $Process = Start-Process -FilePath $Exe -ArgumentList $Args -WorkingDirectory $Work -PassThru
    $Process.WaitForExit()
    $Process.Refresh()
    if ($Process.ExitCode -ne 0) { throw "Reopen exited with code $($Process.ExitCode)." }
    Write-Host "Isolated smoke session completed. Review manual results separately."
} finally {
    foreach ($Name in $Names) { [Environment]::SetEnvironmentVariable($Name,$Saved[$Name],"Process") }
    Write-Host "Test files retained at: $Root"
}
