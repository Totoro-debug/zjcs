param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe',
    [string]$Python='D:/miniconda3/envs/comm/python.exe'
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if(@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'"|Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count){throw 'Do not stage into a running source project.'}
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
$work=New-ZjcsValidationWorkspace -Name 'achievement-rewards'
& $Python (Join-Path $PSScriptRoot 'prepare_achievement_segments.py') --check
if($LASTEXITCODE -ne 0){throw 'Original achievement index inputs differ.'}
& $Python (Join-Path $PSScriptRoot 'prepare_achievement_rewards.py') --check
if($LASTEXITCODE -ne 0){throw 'Original achievement reward inputs differ.'}
$wanted=@{}
foreach($name in @('achievement-segments','achievement-rewards')){
    $receipt=Get-Content -LiteralPath (Join-Path $repository ('assets/reference/'+$name+'-source-manifest.json')) -Raw|ConvertFrom-Json
    foreach($entry in $receipt.outputs.PSObject.Properties){if($entry.Name.StartsWith('unity/')){$wanted[$entry.Name]=$entry.Value}}
}
foreach($entry in $wanted.GetEnumerator()){
    $source=Join-Path $repository $entry.Key;$target=[IO.Path]::GetFullPath((Join-Path $project $entry.Key.Substring(6)))
    if(-not $target.StartsWith($project+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)){throw 'Achievement source escapes its project.'}
    if((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value){throw 'Achievement source changed before copying.'}
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force);Copy-Item -LiteralPath $source -Destination $target -Force
    if((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value){throw 'Achievement source changed during copying.'}
}
$wanted|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $work 'source-inputs.json') -Encoding utf8
$fixture=Join-Path $project 'Assets/Editor/AchievementRewardsValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
& $Python (Join-Path $PSScriptRoot 'prepare_achievement_rewards.py') --oracle (Join-Path $work 'OriginalAchievementRewards.cs')
if($LASTEXITCODE -ne 0){throw 'Original achievement reward extraction failed.'}
foreach($name in @('OriginalAchievementRewards.cs','OriginalAchievementSegments.cs')){
    Copy-Item -LiteralPath (Join-Path $work $name) -Destination $fixture -Force
}
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/achievement_rewards_validation.cs') -Destination (Join-Path $fixture 'AchievementRewardsValidation.cs') -Force
@{name='AchievementRewardsValidation';includePlatforms=@('Editor');references=@('Zjcs.Official.AchievementRules','Unity.Newtonsoft.Json')}|
    ConvertTo-Json|Set-Content -LiteralPath (Join-Path $fixture 'AchievementRewardsValidation.asmdef') -Encoding utf8
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
$previous=$env:ZJCS_ACHIEVEMENT_REWARDS_OUTPUT
try{
    $env:ZJCS_ACHIEVEMENT_REWARDS_OUTPUT=$work
    $log=Join-Path $work 'unity.log'
    $process=Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @('-batchmode','-nographics','-muteAudio',
        '-job-worker-count','2','-gc-helper-count','2','-projectPath',('"'+$project+'"'),
        '-executeMethod','AchievementRewardsValidation.Run','-logFile',('"'+$log+'"'))
}finally{$env:ZJCS_ACHIEVEMENT_REWARDS_OUTPUT=$previous}
Write-Output ('Achievement rewards PID '+$process.Id+', output: '+$work)
$timer=[Diagnostics.Stopwatch]::StartNew()
while(-not $process.WaitForExit(10000)){
    (Get-Item -LiteralPath $work).LastWriteTime=Get-Date
    if($timer.Elapsed.TotalMinutes -gt 20 -or ((Test-Path -LiteralPath $log) -and
        (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet))){
        Stop-Process -Id $process.Id;throw ('Achievement reward validation stopped: '+$log)
    }
}
$process.Refresh()
if($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch 'ACHIEVEMENT_REWARDS_PASSED:' -Quiet)){
    throw ('Achievement reward validation failed: '+$log)
}
Write-Output ('ACHIEVEMENT_REWARDS_PASSED: '+$work)
