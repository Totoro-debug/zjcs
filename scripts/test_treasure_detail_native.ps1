param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$PreparedWork='',
    [switch]$Piece,
    [switch]$Family,
    [switch]$Collection,
    [switch]$SceneSources,
    [switch]$SceneWorkbench,
    [switch]$ItemMerge,
    [string]$ItemMergeNativeWork='',
    [switch]$PropertyTooltips,
    [switch]$OrdinaryDetails,
    [switch]$OrdinaryLifetime,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe',
    [string]$Python='D:/miniconda3/envs/comm/python.exe'
)
$ErrorActionPreference='Stop'
if($OrdinaryLifetime){$OrdinaryDetails=[switch]::new($true)}
$focusedSuites=@{
    SceneSources=[bool]$SceneSources
    SceneWorkbench=[bool]$SceneWorkbench
    ItemMerge=[bool]$ItemMerge
    PropertyTooltips=[bool]$PropertyTooltips
    OrdinaryDetails=[bool]$OrdinaryDetails
}
$selectedSuites=@($focusedSuites.Keys | Where-Object {$focusedSuites[$_]})
if($selectedSuites.Count -gt 1){
    throw ('Run focused suites separately; otherwise the fixture skips later suites: '+($selectedSuites -join ', '))
}
if($PropertyTooltips -or $OrdinaryDetails){$Collection=[switch]::new($true)}
if($SceneWorkbench){$Collection=[switch]::new($true)}
if($Collection){$Family=[switch]::new($true)}
if($Family){$Piece=[switch]::new($true)}
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if(@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'"|Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count){throw 'Do not stage into a running source project.'}
if($PreparedWork){
    $work=[IO.Path]::GetFullPath($PreparedWork)
    if(-not $work.StartsWith((Join-Path $repository 'output/validation')+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase) -or
        -not (Test-Path -LiteralPath (Join-Path $work '.zjcs-validation.json'))){throw 'Reuse an owned validation directory.'}
}else{
    $work=Join-Path $repository ('output/validation/treasure-detail-runtime-'+[Guid]::NewGuid().ToString('N'))
    [void](New-Item -ItemType Directory -Path $work)
    @{format=1;repository=$repository;ownerPid=$PID}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $work '.zjcs-validation.json') -Encoding utf8
}
& $Python (Join-Path $PSScriptRoot 'prepare_treasure_detail_controls.py') --check
if($LASTEXITCODE -ne 0){throw 'Original detail controls differ.'}
if($ItemMerge){
    if(-not $ItemMergeNativeWork){throw 'Bind the verified original merge resource staging directory.'}
    & (Join-Path $PSScriptRoot 'test_item_merge_shared.ps1') -ProjectPath $project -NativeWork $ItemMergeNativeWork -StageOnly -Python $Python
    $ItemMergeNativeWork|Set-Content -LiteralPath (Join-Path $work 'item-merge-native-work.txt') -Encoding utf8
}
& $Python (Join-Path $PSScriptRoot 'prepare_treasure_detail_configuration.py') --check
if($LASTEXITCODE -ne 0){throw 'Original detail data differs.'}
$wanted=@{}
$receipts=@('treasure-suit-ui','treasure-icon-controls','treasure-icon-native','treasure-detail-controls','treasure-detail-configuration','treasure-detail-native',
    'treasure-item-sources','treasure-source-rules','treasure-item-source-bindings','home-treasure-source-runtime','property-tooltip-native','workbench-item-details','home-income-item-detail-images','pet-item-detail-native')
if($Family){$receipts+=@('treasure-promote-controls','treasure-promote-native')}
if($Collection){$receipts+=@('treasure-window-native','treasure-element-native','treasure-panel-native','treasure-slots-native','treasure-page-native','home-treasure-runtime-assets')}
if($Piece){
    & $Python (Join-Path $PSScriptRoot 'prepare_treasure_piece_controls.py') --check
    if($LASTEXITCODE -ne 0){throw 'Original fragment controls differ.'}
    $receipts+=@('treasure-piece-controls','treasure-piece-native')
}
foreach($name in $receipts){
    $receipt=Get-Content -LiteralPath (Join-Path $repository ('assets/reference/'+$name+'-source-manifest.json')) -Raw|ConvertFrom-Json
    foreach($entry in $receipt.outputs.PSObject.Properties){if($entry.Name.StartsWith('unity/')){$wanted[$entry.Name]=$entry.Value}}
}
foreach($suffix in @('','.meta')){
    $key='unity/Assets/Game/Resources/Home/income-item-details.json'+$suffix
    $wanted[$key]=(Get-FileHash -LiteralPath (Join-Path $repository $key) -Algorithm SHA256).Hash.ToLowerInvariant()
}
$native=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/treasure-detail-native-source-manifest.json') -Raw|ConvertFrom-Json
foreach($folder in @('Official/TreasureDetailUI','Official/TreasurePromoteUI','Official/ItemDetailUI','Official/ItemSources','Offline/TreasureUI','Official/MainlandUI','Offline/MainlandUI','Official/PropertyTooltipUI','Offline/PropertyTooltipUI','Official/ItemMergeUI','Offline/ItemMergeUI')){
    foreach($file in Get-ChildItem -LiteralPath (Join-Path $repository ('unity/Assets/Game/Runtime/'+$folder)) -File -Recurse){
        $key=$file.FullName.Substring($repository.Length+1).Replace('\','/');$wanted[$key]=(Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    }
}
foreach($file in @('Presentation/Home/OfflineHomeTreasureAssets.cs','Offline/HomeTaskUI/OfflineHomeAchievementRewardIcons.cs')){
    foreach($suffix in @('','.meta')){
        $key='unity/Assets/Game/Runtime/'+$file+$suffix
        $wanted[$key]=(Get-FileHash -LiteralPath (Join-Path $repository $key) -Algorithm SHA256).Hash.ToLowerInvariant()
    }
}
foreach($file in @('Official/PartnersUI/Detail/PartnerAdventureUiUtils.cs','Official/WorldUI/WorldPopupWindow.cs','Official/WorldUI/WorldWindowBlurMask.cs','Presentation/Home/PartnerWindowBlurCapture.cs','Presentation/World/OfficialDungeonPopupMask.cs','Presentation/Home/HomeHudView.PropertyTooltips.cs','Presentation/Home/OfflineNativeItemDetails.cs','Presentation/Home/OfflineNativeItemDetailWindows.cs','Presentation/Home/OfflineHomeIncomeItemDetails.cs','Offline/HomePlayerHealthUI/OfflineHomePlayerHealthConfiguration.cs','Official/WorldUI/WorldNativeGradientData.cs','Official/ProfessionUI/ProfessionPlayerPropItem.cs','Official/ProfessionUI/ProfessionImageResourceBridge.cs',
    'Offline/ProfessionUI/OfflineProfessionGradientPresets.cs','Offline/ProfessionUI/OfflineProfessionPropertyScope.cs','Offline/ProfessionUI/OfflineSceneItemIconContext.cs','Offline/Progression/OfflineTreasureTipService.cs','Offline/HomeCurrencyUI/OfflineHomeCurrencyWindows.cs',
    'Offline/ProfessionUI/ProfessionNativeSceneRenderer.Parts.cs','Offline/ProfessionUI/OfflineNativeMaterialIcons.cs','Offline/ProfessionUI/OfflineNativeUseItemBindings.cs','Official/ProfessionUI/ProfessionAwardManager.cs','Official/ProfessionUI/BaseSkeletonFollower.cs','Official/ProfessionUI/SkeletonRendererFollower.cs',
    'Presentation/Home/HomeHudView.NativeMainland.cs',
    'Presentation/Home/HomeFeatureRuntime.MainlandEntry.cs','Presentation/Home/HomeFeatureRuntime.MainlandState.cs',
    'Presentation/Home/HomeFeatureRuntime.MainlandStory.cs','Presentation/Home/HomeFeatureRuntime.MainlandTips.cs',
    'Offline/HomeHudUI/OfflineHomeHudConditions.cs','Official/HomeCamera/UIBloomManager.cs','Official/SkillsUI/FancyScrollView.cs',
    'Offline/Progression/OfflineTreasureTaskCatalog.cs','Offline/ProfessionUI/OfflineProfessionSoundHost.cs',
    'Presentation/Home/HomeFeatureRuntime.cs','Presentation/Home/HomeHudView.cs','Presentation/Home/HomeHudView.NativeTreasure.cs',
    'Presentation/Home/HomeFeatureRuntime.ItemSourceMaps.cs','Offline/Progression/OfflineItemSourceMapTables.cs',
    'Offline/PartnersUI/OfflinePartnerLocalizationService.cs','Offline/PartnersUI/OfflinePartnerGiftRuntimeBindings.cs',
    'Offline/Progression/OfflineCumulativeCounters.cs','Offline/Progression/OfflineTreasureTaskProgress.cs',
    'Offline/Progression/OfflineCharacterPropertyProgress.cs','Offline/Progression/OfflineInventoryOperations.cs',
    'Offline/Progression/OfflineMainlineProgressSession.cs','Offline/Progression/OfflineFruitTreeService.cs',
    'Official/TreasureCultivation/OfficialTreasureTaskQueries.cs',
    'Presentation/Home/HomeFeatureRuntime.NativeStorage.cs','Presentation/Home/HomeFeatureRuntime.TreasureSources.cs','Presentation/Home/HomeFeatureRuntime.ItemMerge.cs','Presentation/Home/Zjcs.Presentation.Home.asmdef',
    'Offline/Progression/OfflineItemSourceCatalog.cs','Offline/Progression/OfflineArenaRewardSeason.cs','Offline/Progression/Zjcs.Offline.Progression.asmdef',
    'Official/ItemSources/ItemSourceRulePorts.cs','Offline/HomeUI/OfflineCurrentHomeFurniture.cs',
    'Offline/HomeUI/OfflineHomeFunctionLimits.cs','Official/HomeConditions/HomeConditionRules.cs','Offline/Progression/OfficialTreasureGachaCatalog.cs',
    'Offline/Progression/OfflineTreasureGachaPoolConditions.cs','Offline/Progression/OfflineTreasureSlotService.Levels.cs')){
    foreach($suffix in @('','.meta')){
        $key='unity/Assets/Game/Runtime/'+$file+$suffix
        $wanted[$key]=(Get-FileHash -LiteralPath (Join-Path $repository $key) -Algorithm SHA256).Hash.ToLowerInvariant()
    }
}
foreach($name in @('treasure-task-data.json','treasure-task-data.json.meta')){
    $key='unity/Assets/Game/Resources/Treasure/'+$name
    $wanted[$key]=(Get-FileHash -LiteralPath (Join-Path $repository $key) -Algorithm SHA256).Hash.ToLowerInvariant()
}
foreach($suffix in @('','.meta')){
    $key='unity/Assets/Game/Resources/Treasure/workbench-map-sources.json'+$suffix
    $wanted[$key]=(Get-FileHash -LiteralPath (Join-Path $repository $key) -Algorithm SHA256).Hash.ToLowerInvariant()
}
$used=@{}
foreach($file in Get-ChildItem -LiteralPath (Join-Path $repository 'unity/Assets/Game/Validation/HomeCommon') -File){
    $key=$file.FullName.Substring($repository.Length+1).Replace('\','/')
    $wanted[$key]=(Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
}
foreach($script in $native.selection.scripts){$name=if($script.namespace){$script.namespace+'.'+$script.type}else{$script.type};$used[$name]=$true}
foreach($entry in $native.extra_prefabs.PSObject.Properties){
    foreach($script in $entry.Value.selection.scripts){$name=if($script.namespace){$script.namespace+'.'+$script.type}else{$script.type};$used[$name]=$true}
}
foreach($script in $native.native_scripts.PSObject.Properties){
    if($used.ContainsKey($script.Name)){
        foreach($suffix in @('','.meta')){
            $key=$script.Value.path+$suffix
            $wanted[$key]=(Get-FileHash -LiteralPath (Join-Path $repository $key) -Algorithm SHA256).Hash.ToLowerInvariant()
        }
    }
}
$wanted|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $work 'stage-request.json') -Encoding utf8
$receipts|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $work 'stage-receipts.json') -Encoding utf8
@'
import hashlib,json,pathlib,shutil,subprocess,sys
repository,project,work=map(pathlib.Path,sys.argv[1:])
sys.path.insert(0,str(repository/'scripts'))
from official_source import OfficialSource
from official_apk import Apk
from official_bundle_reader import OfficialBundleReader
from home_native_cache_verification import code_receipt_matches,resolve_missing_code_input
def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
historical={}
def original_blob(name,expected,allow_text_line_endings=False):
    commits=subprocess.check_output(['git','log','--format=%H','-n','120','--',name],cwd=repository,text=True).splitlines()
    for commit in commits:
        raw=subprocess.check_output(['git','cat-file','blob',commit+':'+name],cwd=repository)
        variants=[('git_blob',raw)]
        if allow_text_line_endings and pathlib.PurePosixPath(name).suffix in ('.py','.ps1','.cs','.md','.json','.asmdef'):
            lf=raw.replace(b'\r\n',b'\n')
            variants.extend((('LF',lf),('CRLF',lf.replace(b'\n',b'\r\n'))))
        for normalization,value in variants:
            if hashlib.sha256(value).hexdigest()==expected:
                historical[name]=dict(commit=commit,sha256=expected,normalization=normalization)
                return value
    raise ValueError('Original extraction input unavailable in Git: '+name)
native_outputs={}
for receipt_name in json.loads((work/'stage-receipts.json').read_text('utf-8-sig')):
    if not receipt_name.endswith('-native'):continue
    receipt_path=repository/('assets/reference/'+receipt_name+'-source-manifest.json')
    if receipt_name=='treasure-piece-native' and not receipt_path.exists():continue
    native=json.loads(receipt_path.read_bytes())
    for name,expected in native['outputs'].items():
        if name in native_outputs and native_outputs[name]!=expected:raise ValueError('Native output receipts disagree: '+name)
        native_outputs[name]=expected
    for name,expected in native['inputs'].items():
        if isinstance(expected,dict):
            if name.startswith('table:'):
                apk=Apk.current()
                try:
                    obj=apk.asset('config_luban','/'+name.removeprefix('table:')+'.g.bytes')
                    raw=obj.read().m_Script.encode('utf8','surrogateescape')
                    actual=dict(source=apk.provenance(obj),object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(),payload_sha256=hashlib.sha256(raw).hexdigest())
                    if actual!=expected:raise ValueError('Consumed original property table differs: '+name)
                finally:apk.close()
                continue
            with OfficialBundleReader(OfficialSource()) as reader:
                item=reader.read('WwiseBnk',name)
            actual=dict(item.provenance,sha256=hashlib.sha256(item.data).hexdigest())
            if actual!=expected:raise ValueError('Original native language bundle differs: '+name)
            continue
        input_path=repository/name
        if not input_path.is_file() and name.startswith('.tools/'):
            resolved=resolve_missing_code_input(input_path,expected)
            if resolved is not None:
                historical[name]=dict(resolved_path=resolved.relative_to(repository).as_posix(),sha256=expected,source_manifest=OfficialSource().version)
                continue
        if input_path.is_file() and digest(input_path)==expected:continue
        # Preserve the extraction's original input receipt. Only tracked historical
        # tooling can be recovered from Git; official input/cache bytes must match.
        if name.startswith('.tools/'):
            if code_receipt_matches(repository/name,expected,native['manifest']):continue
            raise ValueError('Consumed original native input differs: '+name)
        if receipt_name in ('treasure-piece-native','property-tooltip-native') and not (name.startswith('scripts/') and name.endswith('.py')):
            raise ValueError('Consumed original native input differs: '+name)
        original_blob(name,expected,allow_text_line_endings=True)
for name,expected in json.loads((work/'stage-request.json').read_text('utf-8-sig')).items():
    source=(repository/name).resolve();target=(project/name.removeprefix('unity/')).resolve()
    if not name.startswith('unity/') or not source.is_relative_to(repository.resolve()) or not target.is_relative_to(project.resolve()):
        raise ValueError('Stage only source assets into the explicit independent project: '+name)
    if digest(source)!=expected:
        # Test the receipt's exact native output without changing another
        # session's worktree asset (Unity may clear a dynamic font atlas).
        if native_outputs.get(name)!=expected:
            raise ValueError('Source differs: '+name)
        raw=original_blob(name,expected)
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
    elif not target.exists() or digest(target)!=expected:
        target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
    if digest(target)!=expected:raise ValueError('Source changed during staging: '+name)
(work/'historical-native-inputs.json').write_text(json.dumps(historical,indent=2)+'\n','utf8')
'@ | & $Python - $repository $project $work
if($LASTEXITCODE -ne 0){throw 'Exact source staging failed.'}
Copy-Item -LiteralPath (Join-Path $repository 'assets/reference/treasure-detail-native-source-manifest.json') -Destination (Join-Path $work 'native.json') -Force
if($Family){Copy-Item -LiteralPath (Join-Path $repository 'assets/reference/treasure-promote-native-source-manifest.json') -Destination (Join-Path $work 'promote-native.json') -Force}
$fixture=Join-Path $project 'Assets/Editor/TreasureDetailNativeValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/treasure_detail_native_validation.cs') -Destination (Join-Path $fixture 'TreasureDetailNativeValidation.cs') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/treasure_piece_native_validation.cs') -Destination (Join-Path $fixture 'TreasurePieceNativeValidation.cs') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/treasure_family_native_validation.cs') -Destination (Join-Path $fixture 'TreasureFamilyNativeValidation.cs') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/treasure_gacha_condition_reference.cs') -Destination (Join-Path $fixture 'TreasureGachaConditionReference.cs') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_treasure_source_runtime_validation.cs') -Destination (Join-Path $fixture 'HomeTreasureSourceRuntimeValidation.cs') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_treasure_workbench_validation.cs') -Destination (Join-Path $fixture 'HomeTreasureWorkbenchValidation.cs') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_workbench_unlock_validation.cs') -Destination (Join-Path $fixture 'HomeWorkbenchUnlockValidation.cs') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/treasure_collection_native_validation.cs') -Destination (Join-Path $fixture 'TreasureCollectionNativeValidation.cs') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_ordinary_item_detail_validation.cs') -Destination (Join-Path $fixture 'HomeOrdinaryItemDetailValidation.cs') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_workbench_map_hint_validation.cs') -Destination (Join-Path $fixture 'HomeWorkbenchMapHintValidation.cs') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_item_merge_native_validation.cs') -Destination (Join-Path $fixture 'HomeItemMergeNativeValidation.cs') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_property_tooltip_validation.cs') -Destination (Join-Path $fixture 'HomePropertyTooltipValidation.cs') -Force
@{name='TreasureDetailNativeValidation';includePlatforms=@('Editor');references=@(
    'Zjcs.Validation.HomeCommon','Zjcs.Official.HomeFurniture','Zjcs.Official.HomeUI','Zjcs.Official.HomeDecorationUI',
    'Zjcs.Offline.PropertyTooltipUI','Zjcs.Official.PropertyTooltipUI','Zjcs.Official.HomePlayerPanelUI','Zjcs.Official.SkillsUI','Launch','Zjcs.Editor','Zjcs.Presentation.Home','Zjcs.Offline.Home','Zjcs.Offline.HomeUI',
    'Zjcs.Offline.HomeCurrencyUI','Zjcs.Offline.HomeExperienceUI','Zjcs.Offline.HomeHudUI','Zjcs.Offline.PartnersUI',
    'Zjcs.Offline.ProfessionUI','Zjcs.Offline.TreasureUI','Zjcs.Offline.Progression','Zjcs.Offline.State','Zjcs.Offline.CharacterCreation','Zjcs.Offline.HomeTaskUI',
    'Zjcs.Official.TreasurePanelUI','Zjcs.Official.TreasureSlots','Zjcs.Official.ItemFilterListUI',
    'Zjcs.Official.HomeTaskUI','Zjcs.Official.TreasurePanelData','Zjcs.Official.BattlePlanUI',
    'Zjcs.Official.HomePetGachaUI','Zjcs.Official.ItemSources','Zjcs.Offline.ItemMergeUI','Zjcs.Official.ItemMergeUI','Zjcs.Official.ItemMerge',
    'Zjcs.Official.HomeAwardUI','Zjcs.Official.HomeCartWindowsUI','Zjcs.Official.HomeConditions','Zjcs.Official.HomeCountControlsUI',
    'Zjcs.Official.ProfessionUI','Zjcs.Official.TreasureUI','Zjcs.Official.TreasureIconUI','Zjcs.Official.TreasureDetailUI','Zjcs.Official.TreasurePromoteUI','Zjcs.Official.TreasureSlotsUI',
    'Zjcs.Official.TreasureCultivation','Zjcs.Official.ItemDetailUI','Zjcs.Official.HomeCurrencyWindowsUI',
    'Zjcs.Official.HomePlayerInfoUI','Zjcs.Official.HomeHudUI','Zjcs.Official.HomeExperienceRules','Zjcs.Official.HomeSceneInput','Zjcs.Official.HomeMainUiControls',
    'Zjcs.Official.WorldUI','Zjcs.Official.World.NativeLabelUI','Unity.ugui','Unity.TextMeshPro','Unity.Newtonsoft.Json'
)}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $fixture 'TreasureDetailNativeValidation.asmdef') -Encoding utf8
$wanted['scripts/fixtures/treasure_detail_native_validation.cs']=(Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'fixtures/treasure_detail_native_validation.cs') -Algorithm SHA256).Hash.ToLowerInvariant()
$wanted['scripts/fixtures/treasure_piece_native_validation.cs']=(Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'fixtures/treasure_piece_native_validation.cs') -Algorithm SHA256).Hash.ToLowerInvariant()
$wanted['scripts/fixtures/treasure_family_native_validation.cs']=(Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'fixtures/treasure_family_native_validation.cs') -Algorithm SHA256).Hash.ToLowerInvariant()
$wanted['scripts/fixtures/home_treasure_source_runtime_validation.cs']=(Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_treasure_source_runtime_validation.cs') -Algorithm SHA256).Hash.ToLowerInvariant()
$wanted['scripts/fixtures/home_treasure_workbench_validation.cs']=(Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_treasure_workbench_validation.cs') -Algorithm SHA256).Hash.ToLowerInvariant()
$wanted['scripts/fixtures/home_workbench_unlock_validation.cs']=(Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_workbench_unlock_validation.cs') -Algorithm SHA256).Hash.ToLowerInvariant()
$wanted['scripts/fixtures/treasure_collection_native_validation.cs']=(Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'fixtures/treasure_collection_native_validation.cs') -Algorithm SHA256).Hash.ToLowerInvariant()
$wanted['scripts/fixtures/home_property_tooltip_validation.cs']=(Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_property_tooltip_validation.cs') -Algorithm SHA256).Hash.ToLowerInvariant()
$wanted['scripts/fixtures/home_ordinary_item_detail_validation.cs']=(Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_ordinary_item_detail_validation.cs') -Algorithm SHA256).Hash.ToLowerInvariant()
$wanted['scripts/fixtures/home_workbench_map_hint_validation.cs']=(Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_workbench_map_hint_validation.cs') -Algorithm SHA256).Hash.ToLowerInvariant()
$wanted['scripts/fixtures/home_item_merge_native_validation.cs']=(Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_item_merge_native_validation.cs') -Algorithm SHA256).Hash.ToLowerInvariant()
$wanted|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $work 'staged-source.json') -Encoding utf8
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
. (Join-Path $PSScriptRoot 'assert_unity_shader_log.ps1')
$oldProject=$env:ZJCS_TREASURE_DETAIL_PROJECT;$oldOutput=$env:ZJCS_TREASURE_DETAIL_OUTPUT;$oldAutomation=$env:ZJCS_BATTLE_INPUT_AUTOMATION
$oldPiece=$env:ZJCS_TREASURE_PIECE
$oldFamily=$env:ZJCS_TREASURE_FAMILY
$oldCollection=$env:ZJCS_TREASURE_COLLECTION
$oldSceneSources=$env:ZJCS_HOME_TREASURE_SOURCES
$oldSceneWorkbench=$env:ZJCS_HOME_TREASURE_WORKBENCH
$oldItemMerge=$env:ZJCS_HOME_ITEM_MERGE
$oldTooltips=$env:ZJCS_HOME_PROPERTY_TOOLTIPS
$oldTooltipFocus=$env:ZJCS_PROPERTY_TOOLTIPS_FOCUSED
$oldOrdinary=$env:ZJCS_HOME_ORDINARY_DETAILS
$oldOrdinaryLifetime=$env:ZJCS_ORDINARY_LIFETIME_FOCUSED
try{
    $env:ZJCS_TREASURE_DETAIL_PROJECT=$project;$env:ZJCS_TREASURE_DETAIL_OUTPUT=$work;$env:ZJCS_BATTLE_INPUT_AUTOMATION='1'
    $env:ZJCS_TREASURE_PIECE=if($Piece){'1'}else{'0'}
    $env:ZJCS_TREASURE_FAMILY=if($Family){'1'}else{'0'}
    $env:ZJCS_TREASURE_COLLECTION=if($Collection){'1'}else{'0'}
    $env:ZJCS_HOME_TREASURE_SOURCES=if($SceneSources){'1'}else{'0'}
    $env:ZJCS_HOME_TREASURE_WORKBENCH=if($SceneWorkbench){'1'}else{'0'}
    $env:ZJCS_HOME_ITEM_MERGE=if($ItemMerge){'1'}else{'0'}
    $env:ZJCS_HOME_PROPERTY_TOOLTIPS=if($PropertyTooltips){'1'}else{'0'}
    $env:ZJCS_HOME_ORDINARY_DETAILS=if($OrdinaryDetails){'1'}else{'0'}
    $env:ZJCS_ORDINARY_LIFETIME_FOCUSED=if($OrdinaryLifetime){'1'}else{'0'}
    $log=Join-Path $work ('unity-'+[Guid]::NewGuid().ToString('N')+'.log')
$log|Set-Content -LiteralPath (Join-Path $work 'current-unity-log.txt') -Encoding utf8
    $result=Join-Path $work 'result.json'
    if(Test-Path -LiteralPath $result){Remove-Item -LiteralPath $result}
    $launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @('-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','TreasureDetailNativeValidation.Run','-logFile',('"'+$log+'"'))
}finally{$env:ZJCS_HOME_ITEM_MERGE=$oldItemMerge;$env:ZJCS_TREASURE_DETAIL_PROJECT=$oldProject;$env:ZJCS_TREASURE_DETAIL_OUTPUT=$oldOutput;$env:ZJCS_BATTLE_INPUT_AUTOMATION=$oldAutomation;$env:ZJCS_TREASURE_PIECE=$oldPiece;$env:ZJCS_TREASURE_FAMILY=$oldFamily;$env:ZJCS_TREASURE_COLLECTION=$oldCollection;$env:ZJCS_HOME_TREASURE_SOURCES=$oldSceneSources;$env:ZJCS_HOME_TREASURE_WORKBENCH=$oldSceneWorkbench;$env:ZJCS_HOME_PROPERTY_TOOLTIPS=$oldTooltips;$env:ZJCS_PROPERTY_TOOLTIPS_FOCUSED=$oldTooltipFocus;$env:ZJCS_HOME_ORDINARY_DETAILS=$oldOrdinary;$env:ZJCS_ORDINARY_LIFETIME_FOCUSED=$oldOrdinaryLifetime}
Write-Output ('Treasure detail worker '+$launch.WorkerId+', output: '+$work)
$state=Wait-UnityOnIsolatedDesktop $launch $log 25
Assert-UnityShaderLog -Path $log
if($state.ExitCode -ne 0 -or -not (Test-Path -LiteralPath (Join-Path $work 'result.json')) -or
    -not (Select-String -LiteralPath $log -SimpleMatch 'TREASURE_DETAIL_NATIVE_PASSED:' -Quiet)){
    throw ('Original detail checks failed: '+$log)
}
Write-Output ('TREASURE_DETAIL_NATIVE_PASSED: '+$work)
