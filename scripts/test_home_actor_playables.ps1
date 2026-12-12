param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [Parameter(Mandatory)][string]$NativePlayerInputs,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe',
    [ValidateRange(1,120)][int]$TimeoutMinutes=30
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$currentSource=(Get-Content -LiteralPath (Join-Path $repository 'official-source.json') -Raw|ConvertFrom-Json).active
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if(@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'"|Where-Object{$_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))}).Count){throw 'Stop the validation editor before staging.'}
$baseline=Get-Content -LiteralPath $NativePlayerInputs -Raw|ConvertFrom-Json
$hashes=@{}
foreach($entry in $baseline.PSObject.Properties){$hashes[$entry.Name]=$entry.Value}
$native=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-actor-playables-native-source-manifest.json') -Raw|ConvertFrom-Json
if($native.manifest -ne $currentSource){throw 'Use the selected native Home playables.'}
$runtime=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-actor-graph-runtime-source-manifest.json') -Raw|ConvertFrom-Json
$files=@($native.outputs.PSObject.Properties.Name)+@($native.borrowed_outputs.PSObject.Properties.Name)+@($runtime.outputs.PSObject.Properties.Name)
$files+=@('unity/Assets/Game/Runtime/Official/HomeActorGraphs/HomeActorPlayableAssets.cs','unity/Assets/Game/Runtime/Official/HomeActorGraphs/HomeActorPlayableAssets.cs.meta',
    'unity/Assets/Game/Resources/Home/ActorGraphs/catalog.json','unity/Assets/Game/Resources/Home/ActorGraphs/catalog.json.meta')
foreach($folder in @('Offline/BattleNativePlayables','Official/StoryPlayables','Official/StoryPlayableManager','Official/StoryAttachment','Official/StoryFollowBone')){
    $files+=@(Get-ChildItem -LiteralPath (Join-Path $repository ('unity/Assets/Game/Runtime/'+$folder)) -Recurse -File|ForEach-Object{$_.FullName.Substring($repository.Length+1).Replace('\','/')})
}
foreach($relative in @($files|Sort-Object -Unique)){
    if(-not $relative.StartsWith('unity/')){throw 'Unexpected native playable runtime dependency.'}
    $source=Join-Path $repository $relative
    $digest=(Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant()
    $expected=$native.outputs.PSObject.Properties[$relative]
    if(-not $expected){$expected=$native.borrowed_outputs.PSObject.Properties[$relative]}
    if(-not $expected){$expected=$runtime.outputs.PSObject.Properties[$relative]}
    if($expected -and $digest -ne $expected.Value){throw ('Changed native actor dependency: '+$relative)}
    $hashes[$relative]=$digest
    $target=Join-Path $project $relative.Substring(6)
    if(-not (Test-Path -LiteralPath $target) -or (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $digest){
        [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force);Copy-Item -LiteralPath $source -Destination $target -Force
    }
}
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$work=New-ZjcsValidationWorkspace -Name 'home-actor-playables'
$fixture=Join-Path $project 'Assets/Editor/HomeActorPlayablesValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_actor_playables_validation.cs') -Destination (Join-Path $fixture 'HomeActorPlayablesValidation.cs') -Force
@{name='HomeActorPlayablesValidation';includePlatforms=@('Editor');references=@('Zjcs.Offline.BattleNativePlayables','Zjcs.Offline.ProfessionUI','Zjcs.Offline.Progression','Zjcs.Offline.State',
    'Zjcs.Official.HomeActorGraphs','Zjcs.Official.ProfessionUI','Zjcs.Official.StoryPlayables','Zjcs.Official.StoryPlayableManager','Zjcs.Official.NodeGraph',
    'Unity.RenderPipelines.Universal.Runtime','Unity.RenderPipelines.Core.Runtime','Unity.Newtonsoft.Json')}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $fixture 'HomeActorPlayablesValidation.asmdef') -Encoding utf8
foreach($name in @('HomeActorPlayablesValidation.cs','HomeActorPlayablesValidation.asmdef')){
    $target=Join-Path $fixture $name
    $relative='unity/'+$target.Substring($project.Length+1).Replace('\','/')
    $hashes[$relative]=(Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant()
}
$hashes|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $work 'native-inputs.json') -Encoding utf8
$log=Join-Path $work 'unity.log'
$launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @('-batchmode','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
    '-force-d3d11','-screen-width','608','-screen-height','1080','-projectPath',('"'+$project+'"'),'-executeMethod','HomeActorPlayablesValidation.Run','-logFile',('"'+$log+'"'))
Write-Output ('Original Home actor playable log: '+$log)
$state=Wait-UnityOnIsolatedDesktop $launch $log -TimeoutMinutes $TimeoutMinutes
foreach($relative in $hashes.Keys){if((Get-FileHash -LiteralPath (Join-Path $project $relative.Substring(6)) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $hashes[$relative]){throw ('Validated native actor dependency changed: '+$relative)}}
if($state.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -Pattern '^HOME_ACTOR_PLAYABLES_PASSED:' -Quiet)){throw ('Original Home actor playables failed: '+$log)}
Write-Output 'HOME_ACTOR_PLAYABLES_PASSED'
