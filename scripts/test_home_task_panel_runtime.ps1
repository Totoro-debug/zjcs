[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe',
    [ValidateRange(1,30)][int]$TimeoutMinutes = 10
)
$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
$project = [IO.Path]::GetFullPath($ProjectPath)
Assert-HomeValidationProject -Repository $repository -Project $project
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'The isolated project is already running.' }
$memory = Get-CimInstance Win32_OperatingSystem
if ($memory.FreePhysicalMemory -lt 4MB -or $memory.FreeVirtualMemory -lt 8MB) { throw 'Not enough available memory for Unity validation.' }
$work = New-ZjcsValidationWorkspace -Name 'task-panel-controllers'
$names = @('ZJCS_TASK_PANEL_PROJECT','ZJCS_VALIDATION_DIR')
$previous = @{}
foreach ($name in $names) { $previous[$name] = [Environment]::GetEnvironmentVariable($name) }
$process = $null
try {
    $env:ZJCS_TASK_PANEL_PROJECT = $project
    $env:ZJCS_VALIDATION_DIR = $work
    $log = Join-Path $work 'runtime.log'
    $process = Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
        '-batchmode','-nographics','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','HomeTaskPanelRuntimeValidation.Run',
        '-logFile',('"'+$log+'"'))
    $process.PriorityClass = 'BelowNormal'
    Write-Output "Task panel controllers PID=$($process.Id): $work"
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while (-not $process.WaitForExit(10000)) {
        if ((Get-CimInstance Win32_OperatingSystem).FreeVirtualMemory -lt 2MB) { throw "Validation stopped to preserve host memory: $log" }
        if ($timer.Elapsed.TotalMinutes -gt $TimeoutMinutes) { throw "Task panel validation timed out: $log" }
        if ((Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet)) {
            throw "Task panel compilation failed: $log"
        }
    }
    $process.Refresh()
    $resultPath = Join-Path $work 'task-panel-result.json'
    if (-not (Test-Path -LiteralPath $resultPath)) { throw "Task panel validation produced no result: $log" }
    $result = Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
    if ($process.ExitCode -ne 0 -or -not $result.passed -or
        -not (Select-String -LiteralPath $log -SimpleMatch 'HOME_TASK_PANEL_CONTROLLERS_PASSED' -Quiet)) {
        throw "Task panel validation failed: $($result.error) ($work)"
    }
    Write-Output "HOME_TASK_PANEL_CONTROLLERS_PASSED: $($result.checks) checks; $work"
}
finally {
    if ($process -and -not $process.HasExited) { Stop-Process -Id $process.Id }
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $previous[$name]) }
}
