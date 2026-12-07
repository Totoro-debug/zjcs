param(
    [Parameter(Mandatory)][string]$ProjectPath,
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
$work=New-ZjcsValidationWorkspace -Name 'home-player-graph'
Write-Output ('Player graph workspace: '+$work)
$fixture=Join-Path $project 'Assets/Editor/HomePlayerGraphValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_player_graph_validation.cs') -Destination (Join-Path $fixture 'HomePlayerGraphValidation.cs') -Force
@{name='HomePlayerGraphValidation';includePlatforms=@('Editor');references=@(
    'Zjcs.Presentation.Home','Zjcs.Offline.HomeNativeAssets','Zjcs.Offline.HomeNativeTime','Zjcs.Offline.ProfessionUI',
    'Zjcs.Offline.Progression','Zjcs.Offline.State','Zjcs.Official.HomeNativeTime','Zjcs.Official.HomeEntityRuntime',
    'Zjcs.Official.HomeEntityCreation','Zjcs.Official.HomeEntityBindings','Zjcs.Official.HomeUI','Zjcs.Official.HomeActorGraphs',
    'Zjcs.Official.HomeActorSchedule','Zjcs.Official.HomeNavigation','Zjcs.Official.HomeEnvironmentTime',
    'Zjcs.Official.HomeFurniture','Zjcs.Official.HomeModelEnvironment','Zjcs.Official.ProfessionUI',
    'Unity.RenderPipelines.Universal.Runtime','Unity.RenderPipelines.Core.Runtime','Unity.Newtonsoft.Json')}
    |ConvertTo-Json|Set-Content -LiteralPath (Join-Path $fixture 'HomePlayerGraphValidation.asmdef') -Encoding utf8
python (Join-Path $PSScriptRoot 'prepare_home_player_graph_validation.py') --project $project --workspace $work
if($LASTEXITCODE -ne 0){throw 'Player graph preparation failed.'}
$log=Join-Path $work 'unity.log'
$launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @('-batchmode','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
    '-force-d3d11','-screen-width','608','-screen-height','1080','-projectPath',('"'+$project+'"'),'-executeMethod','HomePlayerGraphValidation.Run','-logFile',('"'+$log+'"'))
Write-Output ('Original player graph log: '+$log)
$state=Wait-UnityOnIsolatedDesktop $launch $log -TimeoutMinutes $TimeoutMinutes
$hashes=Get-Content -LiteralPath (Join-Path $work 'player-graph-inputs.json') -Raw|ConvertFrom-Json
foreach($entry in $hashes.PSObject.Properties){
    $path=Join-Path $project $entry.Name.Substring(6)
    if(-not (Test-Path -LiteralPath $path) -or (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value){throw ('Validated player graph input changed: '+$entry.Name)}
}
if($state.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -Pattern '^HOME_PLAYER_GRAPH_PASSED:' -Quiet)){throw ('Original player graph validation failed: '+$log)}
Write-Output 'HOME_PLAYER_GRAPH_PASSED'
