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
python (Join-Path $PSScriptRoot 'prepare_treasure_source_rules.py') --check
if($LASTEXITCODE -ne 0){throw 'Original source availability generation differs.'}
python (Join-Path $PSScriptRoot 'prepare_treasure_source_rule_reference.py') --work $work
if($LASTEXITCODE -ne 0){throw 'Original availability reference preparation failed.'}
$rawRelative='output/validation/'+(Split-Path $work -Leaf)+'/treasure-source-raw-tables.json'
$rawProof=Get-Content -LiteralPath (Join-Path $work 'treasure-source-reference.json') -Raw | ConvertFrom-Json
if((Get-FileHash -LiteralPath (Join-Path $work 'treasure-source-raw-tables.json')).Hash.ToLowerInvariant() -ne $rawProof.inputs.$rawRelative){throw 'Verified original raw table inputs changed.'}
python (Join-Path $PSScriptRoot 'prepare_treasure_source_ui_reference.py') --work $work
if($LASTEXITCODE -ne 0){throw 'Original client source reference preparation failed.'}
python (Join-Path $PSScriptRoot 'record_treasure_item_source_bindings.py') --check
if($LASTEXITCODE -ne 0){throw 'Original item-source binding receipt differs.'}
$inputs=@{}
foreach($receiptName in @('treasure-item-sources-source-manifest.json','treasure-source-rules-source-manifest.json','treasure-item-source-bindings-source-manifest.json')){
    $receipt=Get-Content -LiteralPath (Join-Path $repository ('assets/reference/'+$receiptName)) -Raw | ConvertFrom-Json
    foreach($entry in $receipt.outputs.PSObject.Properties){
        $source=Join-Path $repository $entry.Name
        if((Get-FileHash -LiteralPath $source).Hash.ToLowerInvariant() -ne $entry.Value){throw 'Original source changed during staging.'}
        $target=Join-Path $project $entry.Name.Substring(6)
        [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
        Copy-Item -LiteralPath $source -Destination $target -Force
        $inputs[$entry.Name]=$entry.Value
    }
}
foreach($relative in @(
    'unity/Assets/Game/Runtime/Official/ItemSources/ItemSourceRulePorts.cs',
    'unity/Assets/Game/Runtime/Official/ItemSources/ItemSourceRulePorts.cs.meta',
    'unity/Assets/Game/Runtime/Offline/Progression/OfflineItemSourceCatalog.cs',
    'unity/Assets/Game/Runtime/Offline/Progression/OfflineItemSourceCatalog.cs.meta',
    'unity/Assets/Game/Runtime/Offline/Progression/OfflineArenaRewardSeason.cs',
    'unity/Assets/Game/Runtime/Offline/Progression/OfflineArenaRewardSeason.cs.meta',
    'unity/Assets/Game/Runtime/Offline/Progression/Zjcs.Offline.Progression.asmdef')){
    Copy-Item -LiteralPath (Join-Path $repository $relative) -Destination (Join-Path $project $relative.Substring(6)) -Force
    $inputs[$relative]=(Get-FileHash -LiteralPath (Join-Path $repository $relative)).Hash.ToLowerInvariant()
}
$ruleFixture=Join-Path $project 'Assets/Editor/TreasureSourceRuleValidation'
[void](New-Item -ItemType Directory -Path $ruleFixture -Force)
Copy-Item -LiteralPath (Join-Path $work 'OriginalTreasureSourceRules.cs') -Destination $ruleFixture -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/treasure_source_rules_validation.cs') -Destination (Join-Path $ruleFixture 'TreasureSourceRulesValidation.cs') -Force
@{name='Zjcs.Validation.TreasureSourceRules';includePlatforms=@('Editor');references=@('Zjcs.Official.ItemSources','Zjcs.Offline.Progression','Unity.Newtonsoft.Json')} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $ruleFixture 'TreasureSourceRulesValidation.asmdef') -Encoding utf8
$fixture=Join-Path $project 'Assets/Editor/TreasureSourceUIValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $work 'OriginalTreasureSourceUI.cs') -Destination $fixture -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/treasure_source_ui_validation.cs') -Destination (Join-Path $fixture 'TreasureSourceUIValidation.cs') -Force
@{name='Zjcs.Validation.TreasureSourceUI';includePlatforms=@('Editor');references=@('Zjcs.Official.ItemSources','Zjcs.Offline.Progression','Zjcs.Offline.TreasureUI','Zjcs.Official.ItemDetailUI','Zjcs.Official.ProfessionUI','Zjcs.Official.World.NativeLabelUI','Zjcs.Validation.TreasureSourceRules','Unity.Newtonsoft.Json')} |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $fixture 'TreasureSourceUIValidation.asmdef') -Encoding utf8
$inputs | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $work 'treasure-source-ui-staged-source.json') -Encoding utf8
$previous=$env:ZJCS_TREASURE_SOURCE_UI_OUTPUT
try{
    $env:ZJCS_TREASURE_SOURCE_UI_OUTPUT=$work
    $log=Join-Path $work ('treasure-source-ui-'+[guid]::NewGuid().ToString('N')+'.log')
    $process=Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
        '-batchmode','-nographics','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','Zjcs.Validation.TreasureSourceUI.TreasureSourceUIValidation.Run','-logFile',('"'+$log+'"'))
    $process.PriorityClass='BelowNormal'
    Write-Output "Treasure source bindings PID=$($process.Id): $log"
    $deadline=[DateTime]::UtcNow.AddMinutes(15)
    while(-not $process.WaitForExit(10000)){
        if((Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -Pattern 'error CS[0-9]+:|Assembly has duplicate references:' -Quiet)){
            Stop-Process -Id $process.Id -Force
            Select-String -LiteralPath $log -Pattern 'error CS[0-9]+:' | Select-Object -Last 8
            throw "Item-source compilation failed: $log"
        }
        if([DateTime]::UtcNow -ge $deadline){Stop-Process -Id $process.Id -Force;throw "Item-source validation timed out: $log"}
    }
    if($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch 'TREASURE_SOURCE_UI_RUNTIME_PASSED:' -Quiet)){
        Select-String -LiteralPath $log -Pattern 'Exception:|error CS' -Context 0,7 | Select-Object -Last 5
        throw "Item-source validation failed: $log"
    }
    Select-String -LiteralPath $log -SimpleMatch 'TREASURE_SOURCE_UI_RUNTIME_PASSED:' | ForEach-Object {$_.Line}
}finally{$env:ZJCS_TREASURE_SOURCE_UI_OUTPUT=$previous}
