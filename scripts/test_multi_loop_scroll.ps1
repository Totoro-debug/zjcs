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
$work=New-ZjcsValidationWorkspace -Name 'multi-loop-scroll'
& $Python (Join-Path $PSScriptRoot 'prepare_multi_loop_scroll.py') --check
if($LASTEXITCODE -ne 0){throw 'Original mixed-scroll source verification failed.'}
& $Python (Join-Path $PSScriptRoot 'prepare_multi_loop_scroll_validation.py') --project $project --work $work
if($LASTEXITCODE -ne 0){throw 'Independent mixed-scroll preparation failed.'}
$memory=Get-CimInstance Win32_OperatingSystem
if($memory.FreePhysicalMemory -lt 4MB -or $memory.FreeVirtualMemory -lt 8MB){throw 'Not enough available memory for independent scroll verification.'}
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
$names=@('ZJCS_MULTI_SCROLL_PROJECT','ZJCS_MULTI_SCROLL_OUTPUT','ZJCS_VALIDATION_DIR','ZJCS_REPOSITORY_ROOT','ZJCS_BATTLE_INPUT_AUTOMATION')
$previous=@{};foreach($name in $names){$previous[$name]=[Environment]::GetEnvironmentVariable($name)}
try{
    $env:ZJCS_MULTI_SCROLL_PROJECT=$project;$env:ZJCS_MULTI_SCROLL_OUTPUT=$work
    $env:ZJCS_VALIDATION_DIR=$work;$env:ZJCS_REPOSITORY_ROOT=$repository;$env:ZJCS_BATTLE_INPUT_AUTOMATION='1'
    $log=Join-Path $work 'unity.log'
    $process=Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @('-noaudio','-force-d3d11','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','MultiLoopScrollValidation.Run','-logFile',('"'+$log+'"'))
}finally{foreach($name in $names){[Environment]::SetEnvironmentVariable($name,$previous[$name])}}
$process.PriorityClass='BelowNormal'
Write-Output ('Mixed original scroll PID '+$process.Id+', output: '+$work)
$timer=[Diagnostics.Stopwatch]::StartNew()
while(-not $process.WaitForExit(10000)){
    (Get-Item -LiteralPath $work).LastWriteTime=Get-Date
    (Get-Item -LiteralPath (Split-Path $project)).LastWriteTime=Get-Date
    if($timer.Elapsed.TotalMinutes -gt 20 -or ((Test-Path -LiteralPath $log) -and
        (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet))){
        Stop-Process -Id $process.Id;throw ('Mixed-scroll validation stopped: '+$log)
    }
}
$process.Refresh()
if($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch 'MULTI_LOOP_SCROLL_PASSED:' -Quiet)){
    throw ('Mixed-scroll verification failed: '+$log)
}
Write-Output ('MULTI_LOOP_SCROLL_PASSED: '+$work)
