param([string]$Workspace, [string]$Project, [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe')
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
if (-not $Workspace) { $Workspace = New-ZjcsValidationWorkspace -Name 'map-tracking-play' }
$Workspace = [IO.Path]::GetFullPath($Workspace)
if ([IO.Path]::GetDirectoryName($Workspace) -ne (Get-ZjcsValidationRoot) -or
    -not (Test-Path -LiteralPath (Join-Path $Workspace '.zjcs-validation.json'))) { throw 'Owned tracking workspace required.' }
if (Test-Path -LiteralPath (Join-Path $Workspace 'unity.log')) { throw 'Use a fresh tracking play workspace.' }
$isolated = [bool]$Project
$project = if($Project) { [IO.Path]::GetFullPath($Project).Replace('\','/') } else { (Join-Path $repository 'unity').Replace('\','/') }
if($isolated -and -not(Test-Path -LiteralPath (Join-Path ([IO.Path]::GetDirectoryName($project)) '.zjcs-validation.json'))) { throw 'Owned isolated project required.' }
$method = if($isolated) { 'MapTrackingValidation.RunMapPlay' } else { 'Zjcs.Editor.MainlineMapModuleValidation.RunLoadedProbe' }
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains('"' + $project + '"')
}).Count) { throw 'The full Unity project is already in use.' }
$previousWork=$env:ZJCS_VALIDATION_DIR; $previousRoot=$env:ZJCS_REPOSITORY_ROOT
$process=$null
try {
    $env:ZJCS_VALIDATION_DIR=$Workspace; $env:ZJCS_REPOSITORY_ROOT=$repository
    $process=Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
        '-batchmode','-muteAudio','-force-d3d11','-job-worker-count','2','-gc-helper-count','2',
        '-screen-width','540','-screen-height','960','-projectPath',('"'+$project+'"'),
        '-executeMethod',$method,
        '-verify-mainline-modules',('"'+$Workspace+'"'),'-verify-map-tracking',
        '-logFile',('"'+(Join-Path $Workspace 'unity.log')+'"'))
    $process.PriorityClass='BelowNormal'
    Write-Output "Tracking map play PID=$($process.Id): $Workspace"
    $deadline=[DateTime]::UtcNow.AddMinutes(30)
    while (-not $process.WaitForExit(10000)) { if ([DateTime]::UtcNow -gt $deadline) { throw 'Tracking map play timed out.' } }
    if ($process.ExitCode -ne 0 -or (Test-Path -LiteralPath (Join-Path $Workspace 'failed.txt')) -or
        -not (Test-Path -LiteralPath (Join-Path $Workspace 'passed.txt'))) {
        if (Test-Path -LiteralPath (Join-Path $Workspace 'failed.txt')) { Get-Content -LiteralPath (Join-Path $Workspace 'failed.txt') }
        throw "Tracking map play failed: $Workspace"
    }
    foreach($name in @('map-10-direction','map-11-direction','map-11-task-direction',
        'map-11-hosting-confirm','map-11-hosting-complete','map-11-hosting-cancel',
        'map-11-monster-hosting-confirm','map-11-monster-hosting-complete')) {
        if(-not(Test-Path -LiteralPath (Join-Path $Workspace ($name+'.png')))) { throw "Missing rendered tracking flow: $name" }
    }
    Write-Output "Tracking map play passed: $Workspace"
}
finally {
    if($process -and -not $process.HasExited) { $process.Kill();$process.WaitForExit() }
    $env:ZJCS_VALIDATION_DIR=$previousWork; $env:ZJCS_REPOSITORY_ROOT=$previousRoot
}
