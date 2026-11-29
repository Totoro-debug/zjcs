[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe',
    [ValidateRange(1,180)][int]$TimeoutMinutes = 15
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
}).Count) { throw 'The independent validation project is already running.' }
if (-not (Test-Path -LiteralPath (Join-Path $project 'Assets/Game/Editor/HomeDecoration/HomeDecorationViewValidation.cs'))) {
    throw 'Prepare the committed decoration view validation source first.'
}
$memory = Get-CimInstance Win32_OperatingSystem
if ($memory.FreePhysicalMemory -lt 4MB -or $memory.FreeVirtualMemory -lt 8MB) { throw 'Not enough available memory to start Unity verification.' }
$work = New-ZjcsValidationWorkspace -Name 'home-decoration-view'
$log = Join-Path $work 'runtime.log'
$previous = $env:ZJCS_DECORATION_PROJECT
try {
    $env:ZJCS_DECORATION_PROJECT = $project
    $process = Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
        '-batchmode','-nographics','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','HomeDecorationViewValidation.Run',
        '-logFile',('"'+$log+'"'))
    $process.PriorityClass = 'BelowNormal'
    Write-Output "Decoration view validation PID=$($process.Id): $work"
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while (-not $process.WaitForExit(10000)) {
        if ($timer.Elapsed.TotalMinutes -gt $TimeoutMinutes -or ((Test-Path -LiteralPath $log) -and
            (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet))) {
            Stop-Process -Id $process.Id
            throw "Decoration view validation timed out or could not compile: $log"
        }
    }
    $process.Refresh()
    if ($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch 'HOME_DECORATION_VIEW_PASSED' -Quiet)) {
        throw "Decoration view validation failed: $log"
    }
    Write-Output "HOME_DECORATION_VIEW_PASSED: $work"
} finally { $env:ZJCS_DECORATION_PROJECT = $previous }
