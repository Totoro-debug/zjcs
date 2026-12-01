[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [Parameter(Mandatory)][string]$FromSave,
    [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe',
    [ValidateRange(1,90)][int]$TimeoutMinutes = 30
)
$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
$project = [IO.Path]::GetFullPath($ProjectPath)
Assert-HomeValidationProject -Repository $repository -Project $project
$validationPrefix = (Join-Path $repository 'output/validation') + [IO.Path]::DirectorySeparatorChar
$fixture = [IO.Path]::GetFullPath($FromSave)
if (-not $fixture.StartsWith($validationPrefix, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Select an existing isolated validation fixture; user saves are not accepted.'
}
if (-not (Test-Path -LiteralPath (Join-Path $fixture 'saves/slot-1/city-save.json'))) { throw 'The fixture has no first character slot.' }
if (@(Get-ChildItem -LiteralPath $fixture -Recurse -Force | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint }).Count -or
    ((Get-Item -LiteralPath $fixture).Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Validation fixtures must not traverse links.' }
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'The isolated project is already running.' }
$memory = Get-CimInstance Win32_OperatingSystem
if ($memory.FreePhysicalMemory -lt 4MB -or $memory.FreeVirtualMemory -lt 8MB) { throw 'Not enough available memory for Unity validation.' }
$work = New-ZjcsValidationWorkspace -Name 'delegate-profile'
Copy-Item -LiteralPath $fixture -Destination (Join-Path $work 'isolated-saves') -Recurse
$names = @('ZJCS_DELEGATE_PROJECT','ZJCS_VALIDATION_DIR')
$previous = @{}
foreach ($name in $names) { $previous[$name] = [Environment]::GetEnvironmentVariable($name) }
$process = $null
try {
    $env:ZJCS_DELEGATE_PROJECT = $project
    $env:ZJCS_VALIDATION_DIR = $work
    $log = Join-Path $work 'runtime.log'
    $process = Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
        '-batchmode','-nographics','-quit','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','HomeDelegateTaskRuntimeValidation.Run',
        '-logFile',('"'+$log+'"'))
    $process.PriorityClass = 'BelowNormal'
    Write-Output "Delegate profile PID=$($process.Id): $work"
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while (-not $process.WaitForExit(10000)) {
        if ((Get-CimInstance Win32_OperatingSystem).FreeVirtualMemory -lt 2MB) { throw "Validation stopped to preserve host memory: $log" }
        if ($timer.Elapsed.TotalMinutes -gt $TimeoutMinutes) { throw "Delegate profile validation timed out: $log" }
        if ((Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet)) {
            throw "Delegate profile compilation failed: $log"
        }
    }
    $process.Refresh()
    $resultPath = Join-Path $work 'delegate-result.json'
    if (-not (Test-Path -LiteralPath $resultPath)) { throw "Delegate profile produced no result: $log" }
    $result = Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
    if ($process.ExitCode -ne 0 -or -not $result.passed -or
        -not (Select-String -LiteralPath $log -SimpleMatch 'HOME_DELEGATE_PROFILE_TRANSACTIONS_PASSED' -Quiet)) {
        throw "Delegate profile failed: $($result.error) ($work)"
    }
    Write-Output "HOME_DELEGATE_PROFILE_TRANSACTIONS_PASSED: $($result.checks) checks; $work"
}
finally {
    if ($process -and -not $process.HasExited) { Stop-Process -Id $process.Id }
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $previous[$name]) }
}
