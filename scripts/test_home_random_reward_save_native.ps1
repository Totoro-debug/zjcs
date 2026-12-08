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
$files=@(
    'unity/Assets/Game/Runtime/Offline/Home/OfflineHomeIncomeSession.cs',
    'unity/Assets/Game/Runtime/Offline/Home/OfflineHomeRandomRewardCycles.cs',
    'unity/Assets/Game/Runtime/Offline/Home/OfflineHomeRandomRewardCycles.cs.meta',
    'unity/Assets/Game/Runtime/Offline/Home/OfflineHomeFastForwardOperations.cs',
    'unity/Assets/Game/Runtime/Offline/Home/OfflineHomeProgression.cs',
    'unity/Assets/Game/Runtime/Offline/Home/Zjcs.Offline.Home.asmdef',
    'unity/Assets/Game/Runtime/Official/HomeActorSchedule/HomeSchedulePorts.cs',
    'unity/Assets/Game/Runtime/Offline/HomeRandomRewards.meta'
)
$files+=@(Get-ChildItem -LiteralPath (Join-Path $repository 'unity/Assets/Game/Runtime/Offline/HomeRandomRewards') -File|ForEach-Object{$_.FullName.Substring($repository.Length+1).Replace('\','/')})
$hashes=@{}
foreach($relative in $files){
    $source=Join-Path $repository $relative
    $target=Join-Path $project $relative.Substring(6)
    $hashes[$relative]=(Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    Copy-Item -LiteralPath $source -Destination $target -Force
}
$proof=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-ground-native-source-manifest.json') -Raw|ConvertFrom-Json
foreach($entry in $proof.outputs.PSObject.Properties){
    if(-not $entry.Name.StartsWith('unity/')){throw 'Unexpected ground dependency output.'}
    $target=Join-Path $project $entry.Name.Substring(6)
    if(-not (Test-Path -LiteralPath $target) -or (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value){
        $source=Join-Path $repository $entry.Name
        if((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value){throw ('Changed original ground dependency: '+$entry.Name)}
        [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force);Copy-Item -LiteralPath $source -Destination $target -Force
    }
}
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
. (Join-Path $PSScriptRoot 'assert_unity_shader_log.ps1')
$work=New-ZjcsValidationWorkspace -Name 'home-random-reward-save-native'
$fixture=Join-Path $project 'Assets/Editor/HomeRandomRewardSaveNativeValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_random_reward_save_native_validation.cs') -Destination (Join-Path $fixture 'HomeRandomRewardSaveNativeValidation.cs') -Force
@{output=$work;ground='Assets/Official/Home/Ground/Current/Ground.prefab'}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $fixture 'source.json') -Encoding utf8
@{name='HomeRandomRewardSaveNativeValidation';includePlatforms=@('Editor');references=@(
    'Zjcs.Offline.Home','Zjcs.Offline.State','Zjcs.Offline.HomeRandomRewards','Zjcs.Offline.HomeNativeAssets',
    'Zjcs.Offline.HomeNativeTime','Zjcs.Official.HomeNativeTime','Zjcs.Official.HomeEntityBindings',
    'Zjcs.Official.HomeEntityCreation','Zjcs.Official.HomeFurniture','Zjcs.Official.HomeMainUiControls',
    'Zjcs.Official.HomeRandomRewardItems','Zjcs.Official.HomeSceneInput','Zjcs.Official.HomeSkinConfiguration',
    'Zjcs.Official.HomeUI','Zjcs.Official.ProfessionUI','spine-csharp','spine-unity')}|ConvertTo-Json|
    Set-Content -LiteralPath (Join-Path $fixture 'HomeRandomRewardSaveNativeValidation.asmdef') -Encoding utf8
$log=Join-Path $work 'unity.log'
$launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @(
    '-batchmode','-muteAudio','-job-worker-count','2','-gc-helper-count','2','-force-d3d11',
    '-screen-width','608','-screen-height','1080','-projectPath',('"'+$project+'"'),
    '-executeMethod','HomeRandomRewardSaveNativeValidation.Run','-logFile',('"'+$log+'"'))
Write-Output ('Native saved reward log: '+$log)
$state=Wait-UnityOnIsolatedDesktop $launch $log -TimeoutMinutes $TimeoutMinutes
Assert-UnityShaderLog -Path $log
foreach($relative in $files){
    if((Get-FileHash -LiteralPath (Join-Path $project $relative.Substring(6)) -Algorithm SHA256).Hash -ne $hashes[$relative]){
        throw ('Validated source changed during execution: '+$relative)
    }
}
foreach($entry in $proof.outputs.PSObject.Properties){
    if((Get-FileHash -LiteralPath (Join-Path $project $entry.Name.Substring(6)) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value){
        throw ('Validated native ground dependency changed during execution: '+$entry.Name)
    }
}
if($state.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -Pattern '^HOME_RANDOM_REWARD_SAVE_NATIVE_PASSED:' -Quiet)){throw ('Native saved reward flow failed: '+$log)}
Write-Output 'HOME_RANDOM_REWARD_SAVE_NATIVE_PASSED'
