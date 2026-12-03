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
function Start-TestProcess([string]$Arguments, [bool]$Capture = $false) {
    $Info = New-Object System.Diagnostics.ProcessStartInfo
    $Info.FileName = $Exe
    $Info.Arguments = $Arguments
    $Info.WorkingDirectory = $Work
    $Info.UseShellExecute = $false
    $Info.RedirectStandardOutput = $Capture
    $Info.RedirectStandardError = $Capture
    return [System.Diagnostics.Process]::Start($Info)
}
function Invoke-VersionCheck {
    $Out = Join-Path $Root "version.stdout.txt"
    $Err = Join-Path $Root "version.stderr.txt"
    $Process = Start-TestProcess "--version" $true
    try {
        $Stdout = $Process.StandardOutput.ReadToEndAsync()
        $Stderr = $Process.StandardError.ReadToEndAsync()
        if (!$Process.WaitForExit(30000)) {
            $Process.Kill()
            throw "Packaged version check timed out."
        }
        $ExitCode = $Process.ExitCode
        $Text = $Stdout.GetAwaiter().GetResult().Trim()
        [IO.File]::WriteAllText($Out, $Text)
        [IO.File]::WriteAllText($Err, $Stderr.GetAwaiter().GetResult())
        if ($ExitCode -ne 0) {
            throw "Version process exited with code $ExitCode. Output: $Text. See $Err"
        }
        if ($Text -cne "Universal Scraper Builder 1.0.0-rc.1 (P10.5)") {
            throw "Unexpected packaged version: $Text. See $Err"
        }
        if (Test-Path -LiteralPath $Data) { throw "Version check unexpectedly created test data." }
        Write-Host "Packaged version: $Text"
    } finally {
        $Process.Dispose()
    }
}
function Invoke-TestGui([string]$Arguments) {
    $Process = Start-TestProcess $Arguments
    try {
        $Process.WaitForExit()
        if ($Process.ExitCode -ne 0) { throw "Application exited with code $($Process.ExitCode)." }
    } finally {
        $Process.Dispose()
    }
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
    Invoke-TestGui $Args
    foreach ($File in @("sites.sqlite3","history.sqlite3","scraper_builder.log")) {
        if (!(Test-Path -LiteralPath (Join-Path $Data $File) -PathType Leaf)) { throw "Expected isolated file missing: $File" }
    }
    Write-Host "Isolated launch and data checks passed."
    Write-Host "Reopening the same isolated data directory. Verify saved test data, then close."
    Invoke-TestGui $Args
    Write-Host "Isolated smoke session completed. Review manual results separately."
} finally {
    foreach ($Name in $Names) { [Environment]::SetEnvironmentVariable($Name,$Saved[$Name],"Process") }
    Write-Host "Test files retained at: $Root"
}
