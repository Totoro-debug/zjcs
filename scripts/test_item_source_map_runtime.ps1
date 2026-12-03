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
    -not (Test-Path -LiteralPath (Join-Path $work '.zjcs-validation.json'))){throw 'Use an owned validation directory.'}
if(@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count){throw 'Do not stage into a running source project.'}
& $Python (Join-Path $PSScriptRoot 'prepare_workbench_map_sources.py') --check --reference-work $work
if($LASTEXITCODE -ne 0){throw 'Original source map rules differ.'}
& $Python (Join-Path $PSScriptRoot 'prepare_item_source_map_reference.py') --work $work
if($LASTEXITCODE -ne 0){throw 'Original source map reference preparation failed.'}
$inputs=@{}
$folder=Join-Path $repository 'unity/Assets/Game/Runtime/Official/ItemSources'
foreach($file in Get-ChildItem -LiteralPath $folder -File){
    $relative=$file.FullName.Substring($repository.Length+1).Replace('\','/')
    $hash=(Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    $target=Join-Path $project $relative.Substring(6)
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    Copy-Item -LiteralPath $file.FullName -Destination $target -Force
    if((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $hash){throw 'Source changed while staging.'}
    $inputs[$relative]=$hash
}
foreach($relative in @(
    'unity/Assets/Game/Runtime/Offline/Progression/OfflineItemSourceMapTables.cs',
    'unity/Assets/Game/Runtime/Offline/Progression/OfflineItemSourceMapTables.cs.meta',
    'unity/Assets/Game/Resources/Treasure/workbench-map-sources.json',
    'unity/Assets/Game/Resources/Treasure/workbench-map-sources.json.meta')){
    $file=Join-Path $repository $relative
    $hash=(Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLowerInvariant()
    $target=Join-Path $project $relative.Substring(6)
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    Copy-Item -LiteralPath $file -Destination $target -Force
    if((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $hash){throw 'Map source changed while staging.'}
    $inputs[$relative]=$hash
}
$fixture=Join-Path $project 'Assets/Editor/SourceMapRuntimeValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $work 'OriginalItemSourceMapRuntime.cs') -Destination $fixture -Force
$test=Join-Path $PSScriptRoot 'fixtures/item_source_map_runtime_validation.cs'
Copy-Item -LiteralPath $test -Destination (Join-Path $fixture 'ItemSourceMapRuntimeValidation.cs') -Force
$inputs['scripts/fixtures/item_source_map_runtime_validation.cs']=(Get-FileHash -LiteralPath $test -Algorithm SHA256).Hash.ToLowerInvariant()
@{name='Zjcs.Validation.SourceMapRuntime';includePlatforms=@('Editor');references=@('Zjcs.Official.ItemSources','Zjcs.Offline.Progression','Zjcs.Offline.State','Unity.Newtonsoft.Json')} |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $fixture 'SourceMapRuntimeValidation.asmdef') -Encoding utf8
$inputs|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $work 'staged-source.json') -Encoding utf8
$previous=$env:ZJCS_SOURCE_MAP_OUTPUT
try{
    $env:ZJCS_SOURCE_MAP_OUTPUT=$work
    $log=Join-Path $work ('unity-'+[guid]::NewGuid().ToString('N')+'.log')
    $log|Set-Content -LiteralPath (Join-Path $work 'current-unity-log.txt') -Encoding utf8
    $result=Join-Path $work 'map-runtime-result.json'
    if(Test-Path -LiteralPath $result){Remove-Item -LiteralPath $result}
    $process=Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
        '-batchmode','-nographics','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','Zjcs.Validation.SourceMaps.ItemSourceMapRuntimeValidation.Run','-logFile',('"'+$log+'"'))
    $process.PriorityClass='BelowNormal'
}finally{$env:ZJCS_SOURCE_MAP_OUTPUT=$previous}
Write-Output ('Source map runtime PID '+$process.Id)
$deadline=[DateTime]::UtcNow.AddMinutes(15)
while(-not $process.WaitForExit(10000)){
    (Get-Item -LiteralPath $work).LastWriteTime=Get-Date
    if([DateTime]::UtcNow -gt $deadline -or ((Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -Pattern 'error CS[0-9]+:|Assembly has duplicate references:' -Quiet))){
        Stop-Process -Id $process.Id
        throw ('Source map runtime compile failed: '+$log)
    }
}
$process.Refresh()
if($process.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $result) -or -not (Select-String -LiteralPath $log -SimpleMatch 'SOURCE_MAP_RUNTIME_PASSED:' -Quiet)){
    throw ('Source map runtime verification failed: '+$log)
}
Write-Output 'SOURCE_MAP_RUNTIME_PASSED'
