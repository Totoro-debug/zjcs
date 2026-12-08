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
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'Do not stage into a running validation project.' }
$inputs=@(
    'unity/Assets/Game/Runtime/Offline/Home/OfflineHomeIncomeSession.cs',
    'unity/Assets/Game/Runtime/Offline/Home/OfflineHomeRandomRewardCycles.cs',
    'unity/Assets/Game/Runtime/Offline/Home/OfflineHomeRandomRewardCycles.cs.meta',
    'unity/Assets/Game/Runtime/Offline/Home/OfflineHomeFastForwardOperations.cs',
    'unity/Assets/Game/Runtime/Offline/Home/OfflineHomeProgression.cs',
    'unity/Assets/Game/Runtime/Offline/Home/Zjcs.Offline.Home.asmdef',
    'unity/Assets/Game/Runtime/Official/HomeActorSchedule/HomeSchedulePorts.cs'
)
$hashes=@{}
foreach($relative in $inputs){
    $source=Join-Path $repository $relative
    $target=Join-Path $project $relative.Substring(6)
    if(-not (Test-Path -LiteralPath (Split-Path $target))){throw ('Restore the actual source assembly first: '+$relative)}
    Copy-Item -LiteralPath $source -Destination $target -Force
    $hashes[$relative]=(Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
}
$fixture=Join-Path $project 'Assets/Editor/HomeRandomRewardCyclesValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_random_reward_cycles_validation.cs') -Destination (Join-Path $fixture 'HomeRandomRewardCyclesValidation.cs') -Force
@{name='HomeRandomRewardCyclesValidation';includePlatforms=@('Editor');references=@('Zjcs.Offline.Home','Zjcs.Offline.State')} |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $fixture 'HomeRandomRewardCyclesValidation.asmdef') -Encoding utf8
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$work=New-ZjcsValidationWorkspace -Name 'home-random-reward-cycles'
@{output=$work;ruleFolder=(Join-Path $repository 'unity/Assets/StreamingAssets/Home')}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $fixture 'source.json') -Encoding utf8
$log=Join-Path $work 'unity.log'
$launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @(
    '-batchmode','-nographics','-quit','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
    '-projectPath',('"'+$project+'"'),'-executeMethod','HomeRandomRewardCyclesValidation.Run','-logFile',('"'+$log+'"'))
Write-Output ('Reward-cycle runtime log: '+$log)
$state=Wait-UnityOnIsolatedDesktop $launch $log -TimeoutMinutes $TimeoutMinutes
foreach($relative in $inputs){
    if((Get-FileHash -LiteralPath (Join-Path $project $relative.Substring(6)) -Algorithm SHA256).Hash -ne $hashes[$relative]){
        throw ('Validated source changed during execution: '+$relative)
    }
}
if($state.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -Pattern '^HOME_RANDOM_REWARD_CYCLES_PASSED:' -Quiet)){
    throw ('Original type-clock and local transaction checks failed: '+$log)
}
Write-Output 'HOME_RANDOM_REWARD_CYCLES_PASSED'
