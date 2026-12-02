param(
    [Parameter(Mandatory)][string]$SourceWork,
    [Parameter(Mandatory)][string]$ProjectPath,
    [switch]$Counters,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe'
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$work=[IO.Path]::GetFullPath($SourceWork)
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if (-not $project.StartsWith($work+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase) -or
    -not (Test-Path -LiteralPath (Join-Path $work '.zjcs-validation.json'))) { throw 'Use an owned independent validation project.' }
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'Do not stage into a running source project.' }
python (Join-Path $PSScriptRoot 'prepare_treasure_task_queries.py') --check
if ($LASTEXITCODE -ne 0) { throw 'Original task query source verification failed.' }
if($Counters) {
    python (Join-Path $PSScriptRoot 'record_treasure_task_progress.py') --check
    if($LASTEXITCODE -ne 0){throw 'Task transaction source verification failed.'}
}
python (Join-Path $PSScriptRoot 'prepare_treasure_task_reference.py') --work $work
if ($LASTEXITCODE -ne 0) { throw 'Original task reference preparation failed.' }
$inputs=@{}
$receipt=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/treasure-task-queries-source-manifest.json') -Raw | ConvertFrom-Json
foreach($entry in $receipt.outputs.PSObject.Properties) {
    $source=Join-Path $repository $entry.Name
    if ((Get-FileHash -LiteralPath $source).Hash.ToLowerInvariant() -ne $entry.Value) { throw 'Source changed during staging.' }
    $target=Join-Path $project $entry.Name.Substring(6)
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    Copy-Item -LiteralPath $source -Destination $target -Force
    $inputs[$entry.Name]=$entry.Value
}
$adapter='unity/Assets/Game/Runtime/Offline/Progression/OfflineTreasureTaskCatalog.cs'
Copy-Item -LiteralPath (Join-Path $repository $adapter) -Destination (Join-Path $project $adapter.Substring(6)) -Force
$inputs[$adapter]=(Get-FileHash -LiteralPath (Join-Path $repository $adapter)).Hash.ToLowerInvariant()
$fixture=Join-Path $project 'Assets/Editor/TreasureTasksValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $work 'OriginalTreasureTaskQueries.cs') -Destination $fixture -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/treasure_tasks_validation.cs') -Destination (Join-Path $fixture 'TreasureTasksValidation.cs') -Force
$references=@('Zjcs.Official.TreasureCultivation','Zjcs.Offline.Progression','Unity.Newtonsoft.Json')
if($Counters) {
    foreach($name in @('OfflineCumulativeCounters','OfflineTreasureTaskProgress','OfflineCharacterPropertyProgress','OfflineMainlineProgressSession','OfflineInventoryOperations')) {
        $relative='unity/Assets/Game/Runtime/Offline/Progression/'+$name+'.cs'
        Copy-Item -LiteralPath (Join-Path $repository $relative) -Destination (Join-Path $project $relative.Substring(6)) -Force
        $inputs[$relative]=(Get-FileHash -LiteralPath (Join-Path $repository $relative)).Hash.ToLowerInvariant()
    }
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/treasure_task_counters_validation.cs') -Destination (Join-Path $fixture 'TreasureTaskCountersValidation.cs') -Force
    $references+=@('Zjcs.Offline.CharacterCreation','Zjcs.Offline.State')
} elseif(Test-Path -LiteralPath (Join-Path $fixture 'TreasureTaskCountersValidation.cs')) {
    Remove-Item -LiteralPath (Join-Path $fixture 'TreasureTaskCountersValidation.cs')
}
@{name='Zjcs.Validation.TreasureTasks';includePlatforms=@('Editor');references=$references} |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $fixture 'TreasureTasksValidation.asmdef') -Encoding utf8
$inputs | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $work 'task-query-staged-source.json') -Encoding utf8
$previous=$env:ZJCS_TREASURE_TASKS_OUTPUT
try {
    $env:ZJCS_TREASURE_TASKS_OUTPUT=$work
    $log=Join-Path $work ('treasure-tasks-'+[guid]::NewGuid().ToString('N')+'.log')
    $entry=if($Counters){'Zjcs.Validation.TreasureTasks.TreasureTaskCountersValidation.Run'}else{'Zjcs.Validation.TreasureTasks.TreasureTasksValidation.Run'}
    $process=Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
        '-batchmode','-nographics','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod',$entry,'-logFile',('"'+$log+'"'))
    $process.PriorityClass='BelowNormal'
    Write-Output "Treasure tasks PID=$($process.Id): $log"
    $deadline=[DateTime]::UtcNow.AddMinutes(15)
    while(-not $process.WaitForExit(10000)) {
        if((Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -Pattern 'error CS[0-9]+:|Assembly has duplicate references:' -Quiet)) {
            Stop-Process -Id $process.Id -Force
            Get-Content -LiteralPath $log -Tail 30
            throw "Treasure tasks compilation failed: $log"
        }
        if([DateTime]::UtcNow -ge $deadline){Stop-Process -Id $process.Id -Force;throw "Treasure tasks timed out: $log"}
    }
    if($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch 'TREASURE_TASKS_RUNTIME_PASSED:' -Quiet)) {
        Get-Content -LiteralPath $log -Tail 35
        throw "Treasure tasks failed: $log"
    }
    Select-String -LiteralPath $log -SimpleMatch 'TREASURE_TASKS_RUNTIME_PASSED:' | ForEach-Object {$_.Line}
} finally { $env:ZJCS_TREASURE_TASKS_OUTPUT=$previous }
