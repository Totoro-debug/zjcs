[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [ValidateSet('View','Content','Native','Catalog','Actors','Session','Icons','Window','Entry')][string]$Scenario = 'View',
    [string]$NativeStagePath,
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
$validationClass = 'HomeDecoration' + $Scenario + 'Validation'
$passedMarker = 'HOME_DECORATION_' + $Scenario.ToUpperInvariant() + '_PASSED'
if (-not (Test-Path -LiteralPath (Join-Path $project ('Assets/Game/Editor/HomeDecoration/' + $validationClass + '.cs')))) {
    throw 'Prepare the committed decoration validation source first.'
}
$memory = Get-CimInstance Win32_OperatingSystem
if ($memory.FreePhysicalMemory -lt 4MB -or $memory.FreeVirtualMemory -lt 8MB) { throw 'Not enough available memory to start Unity verification.' }
$work = New-ZjcsValidationWorkspace -Name ('home-decoration-' + $Scenario.ToLowerInvariant())
$log = Join-Path $work 'runtime.log'
$previous = $env:ZJCS_DECORATION_PROJECT
$previousStage = $env:ZJCS_DECORATION_NATIVE_STAGE
$previousOutput = $env:ZJCS_DECORATION_OUTPUT
$previousAutomation = $env:ZJCS_BATTLE_INPUT_AUTOMATION
$previousValidation = $env:ZJCS_VALIDATION_DIR
$previousRepository = $env:ZJCS_REPOSITORY_ROOT
try {
    $env:ZJCS_DECORATION_PROJECT = $project
    $env:ZJCS_DECORATION_OUTPUT = $work
    $env:ZJCS_BATTLE_INPUT_AUTOMATION = '1'
    $env:ZJCS_VALIDATION_DIR = $work
    $env:ZJCS_REPOSITORY_ROOT = $repository
    if ($Scenario -in @('Native','Icons')) {
        if (-not $NativeStagePath) { throw 'Native validation requires its staged source manifest.' }
        $env:ZJCS_DECORATION_NATIVE_STAGE = [IO.Path]::GetFullPath($NativeStagePath)
    }
    $graphics = if ($Scenario -in @('Icons','Window','Entry')) { '-force-d3d11' } else { '-nographics' }
    $arguments = @($graphics,'-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod',($validationClass + '.Run'),
        '-logFile',('"'+$log+'"'))
    if ($Scenario -notin @('Window','Entry')) { $arguments = @('-batchmode') + $arguments }
    $process = Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList $arguments
    $process.PriorityClass = 'BelowNormal'
    Write-Output "Decoration $Scenario validation PID=$($process.Id): $work"
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while (-not $process.WaitForExit(10000)) {
        if ($timer.Elapsed.TotalMinutes -gt $TimeoutMinutes -or ((Test-Path -LiteralPath $log) -and
            (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet))) {
            Stop-Process -Id $process.Id
            throw "Decoration $Scenario validation timed out or could not compile: $log"
        }
    }
    $process.Refresh()
    if ($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch $passedMarker -Quiet)) {
        throw "Decoration $Scenario validation failed: $log"
    }
    Write-Output ($passedMarker + ': ' + $work)
} finally {
    $env:ZJCS_DECORATION_PROJECT = $previous
    $env:ZJCS_DECORATION_NATIVE_STAGE = $previousStage
    $env:ZJCS_DECORATION_OUTPUT = $previousOutput
    $env:ZJCS_BATTLE_INPUT_AUTOMATION = $previousAutomation
    $env:ZJCS_VALIDATION_DIR = $previousValidation
    $env:ZJCS_REPOSITORY_ROOT = $previousRepository
}
