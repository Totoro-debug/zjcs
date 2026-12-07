param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [Parameter(Mandatory)][string]$SnapshotProject,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe',
    [ValidateRange(1,120)][int]$TimeoutMinutes=30
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if(@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'"|Where-Object{$_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))}).Count){throw 'Stop the validation editor before staging.'}
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$work=New-ZjcsValidationWorkspace -Name 'home-sleep-appearance'
& python (Join-Path $PSScriptRoot 'prepare_home_sleep_appearance_validation.py') --snapshot $SnapshotProject --project $project --workspace $work
if($LASTEXITCODE -ne 0){throw 'Native sleep appearance staging failed.'}
$priorValidationDir=$env:ZJCS_VALIDATION_DIR
$env:ZJCS_VALIDATION_DIR=$work
try {
    $log=Join-Path $work 'unity.log'
    $launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @('-batchmode','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-force-d3d11','-screen-width','608','-screen-height','1080','-projectPath',('"'+$project+'"'),'-executeMethod','HomeStoryPlayerRenderingValidation.Run','-logFile',('"'+$log+'"'))
    Write-Output ('Original sleep appearance log: '+$log)
    $state=Wait-UnityOnIsolatedDesktop $launch $log -TimeoutMinutes $TimeoutMinutes
    $records=Get-Content -LiteralPath (Join-Path $work 'sleep-appearance-inputs.json') -Raw|ConvertFrom-Json
    foreach($entry in $records.PSObject.Properties){
        if((Get-FileHash -LiteralPath (Join-Path $project $entry.Name.Substring(6)) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value){throw ('Validated native input changed: '+$entry.Name)}
    }
    if($state.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -Pattern '^HOME_STORY_PLAYER_RENDERING_PASSED:' -Quiet)){throw ('Original sleep appearance failed: '+$log)}
    Write-Output 'HOME_SLEEP_APPEARANCE_PASSED'
} finally { $env:ZJCS_VALIDATION_DIR=$priorValidationDir }
