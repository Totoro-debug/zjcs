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
$work=Join-Path $repository ('output/validation/home-live-refresh-'+[Guid]::NewGuid().ToString('N'))
[void](New-Item -ItemType Directory -Path $work)
@{format=1;repository=$repository;ownerPid=$PID}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $work '.zjcs-validation.json') -Encoding utf8
# Reuse the verified native city, portrait closure and exact source-copy staging.
& (Join-Path $PSScriptRoot 'test_treasure_promote_native.ps1') -ProjectPath $project -PreparedWork $work -StageOnly -Python $Python
$fixture=Join-Path $project 'Assets/Editor/HomeLiveRefreshValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_live_refresh_validation.cs') -Destination (Join-Path $fixture 'HomeLiveRefreshValidation.cs') -Force
$assembly=Get-Content -LiteralPath (Join-Path $project 'Assets/Editor/TreasurePromoteNativeValidation/TreasurePromoteNativeValidation.asmdef') -Raw|ConvertFrom-Json
$assembly.name='HomeLiveRefreshValidation'
$assembly|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $fixture 'HomeLiveRefreshValidation.asmdef') -Encoding utf8
$staged=Get-Content -LiteralPath (Join-Path $work 'staged-source.json') -Raw|ConvertFrom-Json -AsHashtable
$staged['scripts/fixtures/home_live_refresh_validation.cs']=(Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_live_refresh_validation.cs') -Algorithm SHA256).Hash.ToLowerInvariant()
$staged|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $work 'staged-source.json') -Encoding utf8
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
$oldProject=$env:ZJCS_HOME_LIVE_REFRESH_PROJECT;$oldOutput=$env:ZJCS_HOME_LIVE_REFRESH_OUTPUT;$oldAutomation=$env:ZJCS_BATTLE_INPUT_AUTOMATION
try{
    $env:ZJCS_HOME_LIVE_REFRESH_PROJECT=$project;$env:ZJCS_HOME_LIVE_REFRESH_OUTPUT=$work;$env:ZJCS_BATTLE_INPUT_AUTOMATION='1'
    $log=Join-Path $work 'unity.log'
    $process=Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @('-noaudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','HomeLiveRefreshValidation.Run','-logFile',('"'+$log+'"'))
}finally{$env:ZJCS_HOME_LIVE_REFRESH_PROJECT=$oldProject;$env:ZJCS_HOME_LIVE_REFRESH_OUTPUT=$oldOutput;$env:ZJCS_BATTLE_INPUT_AUTOMATION=$oldAutomation}
Write-Output ('Live city refresh PID '+$process.Id+', output: '+$work)
$timer=[Diagnostics.Stopwatch]::StartNew()
while(-not $process.WaitForExit(10000)){
    (Get-Item -LiteralPath $work).LastWriteTime=Get-Date;(Get-Item -LiteralPath (Split-Path $project)).LastWriteTime=Get-Date
    if($timer.Elapsed.TotalMinutes -gt 25 -or ((Test-Path -LiteralPath $log) -and
        (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet))){
        Stop-Process -Id $process.Id;throw ('Live city refresh checks stopped: '+$log)
    }
}
$process.Refresh()
if($process.ExitCode -ne 0 -or -not (Test-Path -LiteralPath (Join-Path $work 'result.json')) -or
    -not (Select-String -LiteralPath $log -SimpleMatch 'HOME_LIVE_REFRESH_PASSED:' -Quiet)){
    throw ('Live city refresh checks failed: '+$log)
}
Write-Output ('HOME_LIVE_REFRESH_PASSED: '+$work)
