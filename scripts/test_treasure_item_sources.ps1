param(
    [Parameter(Mandatory)][string]$SourceWork,
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe'
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$work=[IO.Path]::GetFullPath($SourceWork)
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if(-not $project.StartsWith($work+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase) -or
    -not (Test-Path -LiteralPath (Join-Path $work '.zjcs-validation.json'))){throw 'Use an owned isolated validation workspace.'}
if(@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count){throw 'Do not stage into a running source project.'}
python (Join-Path $PSScriptRoot 'prepare_treasure_item_sources.py') --check --reference-work $work
if($LASTEXITCODE -ne 0){throw 'Original item-source generation differs.'}
python (Join-Path $PSScriptRoot 'prepare_treasure_item_source_reference.py') --work $work
if($LASTEXITCODE -ne 0){throw 'Original item-source reference preparation failed.'}
$receipt=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/treasure-item-sources-source-manifest.json') -Raw | ConvertFrom-Json
$inputs=@{}
foreach($entry in $receipt.outputs.PSObject.Properties){
    $source=Join-Path $repository $entry.Name
    if((Get-FileHash -LiteralPath $source).Hash.ToLowerInvariant() -ne $entry.Value){throw 'Original source changed during staging.'}
    $target=Join-Path $project $entry.Name.Substring(6)
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    Copy-Item -LiteralPath $source -Destination $target -Force
    $inputs[$entry.Name]=$entry.Value
}
foreach($name in @('OfflineItemSourceCatalog.cs','OfflineItemSourceCatalog.cs.meta','Zjcs.Offline.Progression.asmdef')){
    $relative='unity/Assets/Game/Runtime/Offline/Progression/'+$name
    Copy-Item -LiteralPath (Join-Path $repository $relative) -Destination (Join-Path $project $relative.Substring(6)) -Force
    $inputs[$relative]=(Get-FileHash -LiteralPath (Join-Path $repository $relative)).Hash.ToLowerInvariant()
}
$nativeEnum='unity/Assets/Game/Runtime/Official/ProfessionUI/ItemSourceType.cs'
Copy-Item -LiteralPath (Join-Path $repository $nativeEnum) -Destination (Join-Path $project $nativeEnum.Substring(6)) -Force
$inputs[$nativeEnum]=(Get-FileHash -LiteralPath (Join-Path $repository $nativeEnum)).Hash.ToLowerInvariant()
$fixture=Join-Path $project 'Assets/Editor/TreasureItemSourceValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $work 'OriginalTreasureItemSources.cs') -Destination $fixture -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/treasure_item_sources_validation.cs') -Destination (Join-Path $fixture 'TreasureItemSourcesValidation.cs') -Force
@{name='Zjcs.Validation.TreasureItemSources';includePlatforms=@('Editor');references=@('Zjcs.Official.ItemSources','Zjcs.Official.ProfessionUI','Zjcs.Offline.Progression','Unity.Newtonsoft.Json')} |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $fixture 'TreasureItemSourcesValidation.asmdef') -Encoding utf8
$inputs | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $work 'treasure-item-source-staged-source.json') -Encoding utf8
$previous=$env:ZJCS_TREASURE_ITEM_SOURCES_OUTPUT
try{
    $env:ZJCS_TREASURE_ITEM_SOURCES_OUTPUT=$work
    $log=Join-Path $work ('treasure-item-sources-'+[guid]::NewGuid().ToString('N')+'.log')
    $process=Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
        '-batchmode','-nographics','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','Zjcs.Validation.TreasureItemSources.TreasureItemSourcesValidation.Run','-logFile',('"'+$log+'"'))
    $process.PriorityClass='BelowNormal'
    Write-Output "Treasure item sources PID=$($process.Id): $log"
    $deadline=[DateTime]::UtcNow.AddMinutes(15)
    while(-not $process.WaitForExit(10000)){
        if((Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -Pattern 'error CS[0-9]+:|Assembly has duplicate references:' -Quiet)){
            Stop-Process -Id $process.Id -Force
            Select-String -LiteralPath $log -Pattern 'error CS[0-9]+:' | Select-Object -Last 8
            throw "Item-source compilation failed: $log"
        }
        if([DateTime]::UtcNow -ge $deadline){Stop-Process -Id $process.Id -Force;throw "Item-source validation timed out: $log"}
    }
    if($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch 'TREASURE_ITEM_SOURCES_RUNTIME_PASSED:' -Quiet)){
        Select-String -LiteralPath $log -Pattern 'Exception:|error CS' -Context 0,7 | Select-Object -Last 5
        throw "Item-source validation failed: $log"
    }
    Select-String -LiteralPath $log -SimpleMatch 'TREASURE_ITEM_SOURCES_RUNTIME_PASSED:' | ForEach-Object {$_.Line}
}finally{$env:ZJCS_TREASURE_ITEM_SOURCES_OUTPUT=$previous}
