param(
    [Parameter(Mandatory)][string]$SourceWork,
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Python='D:/miniconda3/envs/comm/python.exe',
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe'
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$work=[IO.Path]::GetFullPath($SourceWork)
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if(-not $work.StartsWith((Join-Path $repository 'output/validation')+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase) -or
    -not (Test-Path -LiteralPath (Join-Path $work '.zjcs-validation.json'))){throw 'Use the owned item-data reference directory.'}
if(@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count){throw 'Do not stage into a running source project.'}
& $Python (Join-Path $PSScriptRoot 'prepare_workbench_item_details.py') --check --reference-work $work
if($LASTEXITCODE -ne 0){throw 'Original workbench item data differs.'}
& $Python (Join-Path $PSScriptRoot 'prepare_workbench_item_source_reference.py') --work $work
if($LASTEXITCODE -ne 0){throw 'Original source reference preparation failed.'}
$receipt=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/workbench-item-details-source-manifest.json') -Raw | ConvertFrom-Json
$inputs=@{}
foreach($entry in $receipt.outputs.PSObject.Properties){
    $source=Join-Path $repository $entry.Name
    if((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value){throw 'Original item data changed during staging.'}
    $target=Join-Path $project $entry.Name.Substring(6)
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    Copy-Item -LiteralPath $source -Destination $target -Force
    $inputs[$entry.Name]=$entry.Value
}
$fixture=Join-Path $project 'Assets/Editor/WorkbenchItemDetailsValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $work 'OriginalWorkbenchItemSources.cs') -Destination $fixture -Force
$test=Join-Path $PSScriptRoot 'fixtures/workbench_item_details_validation.cs'
Copy-Item -LiteralPath $test -Destination (Join-Path $fixture 'WorkbenchItemDetailsValidation.cs') -Force
$inputs['scripts/fixtures/workbench_item_details_validation.cs']=(Get-FileHash -LiteralPath $test -Algorithm SHA256).Hash.ToLowerInvariant()
@{name='Zjcs.Validation.WorkbenchItemDetails';includePlatforms=@('Editor');references=@('Unity.Newtonsoft.Json')} |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $fixture 'WorkbenchItemDetailsValidation.asmdef') -Encoding utf8
$inputs|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $work 'staged-source.json') -Encoding utf8
$previous=$env:ZJCS_WORKBENCH_ITEM_DATA_OUTPUT
try{
    $env:ZJCS_WORKBENCH_ITEM_DATA_OUTPUT=$work
    $log=Join-Path $work ('unity-'+[guid]::NewGuid().ToString('N')+'.log')
    $log|Set-Content -LiteralPath (Join-Path $work 'current-unity-log.txt') -Encoding utf8
    $result=Join-Path $work 'workbench-item-data-result.json'
    if(Test-Path -LiteralPath $result){Remove-Item -LiteralPath $result}
    $process=Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
        '-batchmode','-nographics','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','Zjcs.Validation.WorkbenchItems.WorkbenchItemDetailsValidation.Run','-logFile',('"'+$log+'"'))
    $process.PriorityClass='BelowNormal'
}finally{$env:ZJCS_WORKBENCH_ITEM_DATA_OUTPUT=$previous}
Write-Output ('Workbench item data PID '+$process.Id)
$deadline=[DateTime]::UtcNow.AddMinutes(15)
while(-not $process.WaitForExit(10000)){
    (Get-Item -LiteralPath $work).LastWriteTime=Get-Date
    if([DateTime]::UtcNow -gt $deadline -or ((Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -Pattern 'error CS[0-9]+:|Assembly has duplicate references:' -Quiet))){
        Stop-Process -Id $process.Id
        throw ('Workbench item data compile failed: '+$log)
    }
}
$process.Refresh()
if($process.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $result) -or -not (Select-String -LiteralPath $log -SimpleMatch 'WORKBENCH_ITEM_DATA_RUNTIME_PASSED:' -Quiet)){
    throw ('Workbench item data verification failed: '+$log)
}
Write-Output 'WORKBENCH_ITEM_DATA_RUNTIME_PASSED'
