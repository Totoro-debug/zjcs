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
$work=New-ZjcsValidationWorkspace -Name 'item-filter-list'
& $Python (Join-Path $PSScriptRoot 'prepare_item_filter_list.py') --check
if($LASTEXITCODE -ne 0){throw 'Original layered-list source verification failed.'}
& $Python (Join-Path $PSScriptRoot 'prepare_treasure_panel_controls.py') --check
if($LASTEXITCODE -ne 0){throw 'Original treasure sort controls differ.'}
& $Python (Join-Path $PSScriptRoot 'prepare_item_filter_list_validation.py') --project $project --work $work
if($LASTEXITCODE -ne 0){throw 'Independent layered-list preparation failed.'}
$memory=Get-CimInstance Win32_OperatingSystem
# Native control-only runs in this independent project have a measured peak below 4 GiB.
if($memory.FreePhysicalMemory -lt 4MB -or $memory.FreeVirtualMemory -lt 6MB){throw 'Not enough available memory for independent layered-list verification.'}
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
$names=@('ZJCS_ITEM_FILTER_PROJECT','ZJCS_ITEM_FILTER_OUTPUT','ZJCS_VALIDATION_DIR','ZJCS_REPOSITORY_ROOT','ZJCS_BATTLE_INPUT_AUTOMATION')
$previous=@{};foreach($name in $names){$previous[$name]=[Environment]::GetEnvironmentVariable($name)}
try{
    $env:ZJCS_ITEM_FILTER_PROJECT=$project;$env:ZJCS_ITEM_FILTER_OUTPUT=$work
    $env:ZJCS_VALIDATION_DIR=$work;$env:ZJCS_REPOSITORY_ROOT=$repository;$env:ZJCS_BATTLE_INPUT_AUTOMATION='1'
    $log=Join-Path $work 'unity.log'
    $process=Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @('-noaudio','-force-d3d11','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','ItemFilterListValidation.Run','-logFile',('"'+$log+'"'))
}finally{foreach($name in $names){[Environment]::SetEnvironmentVariable($name,$previous[$name])}}
$process.PriorityClass='BelowNormal'
Write-Output ('Original layered list PID '+$process.Id+', output: '+$work)
$timer=[Diagnostics.Stopwatch]::StartNew()
while(-not $process.WaitForExit(10000)){
    (Get-Item -LiteralPath $work).LastWriteTime=Get-Date
    (Get-Item -LiteralPath (Split-Path $project)).LastWriteTime=Get-Date
    if($timer.Elapsed.TotalMinutes -gt 20 -or ((Test-Path -LiteralPath $log) -and
        (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet))){
        Stop-Process -Id $process.Id;throw ('Layered-list validation stopped: '+$log)
    }
}
$process.Refresh()
if($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch 'ITEM_FILTER_LIST_PASSED:' -Quiet)){
    throw ('Layered-list verification failed: '+$log)
}
Write-Output ('ITEM_FILTER_LIST_PASSED: '+$work)
