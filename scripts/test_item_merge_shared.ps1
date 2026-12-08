param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$NativeWork='',
    [switch]$StageOnly,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe',
    [string]$Python='D:/miniconda3/envs/comm/python.exe'
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if(@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count){throw 'Do not stage into a running isolated source project.'}
$work=Join-Path $repository ('output/validation/item-merge-shared-'+[guid]::NewGuid().ToString('N'))
[void](New-Item -ItemType Directory -Path $work)
@{format=1;repository=$repository;ownerPid=$PID}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $work '.zjcs-validation.json') -Encoding utf8
$paths=@('unity/Assets/Game/Runtime/Official/ItemMergeUI.meta',
    'unity/Assets/Game/Runtime/Offline/ItemMergeUI.meta',
    'unity/Assets/Game/Runtime/Offline/Progression/OfflineItemMergeService.cs',
    'unity/Assets/Game/Runtime/Offline/Progression/OfflineItemMergeService.cs.meta')
foreach($relative in @('Official/ProfessionUI/ProfessionAwardManager.cs','Offline/HomeUI/OfflineHomeFunctionLimits.cs',
    'Offline/ProfessionUI/OfflineNativeUseItemBindings.cs','Offline/ProfessionUI/OfflineNativeInventoryView.cs')){
    $paths+='unity/Assets/Game/Runtime/'+$relative
    $paths+='unity/Assets/Game/Runtime/'+$relative+'.meta'
}
foreach($directory in @('Official/ItemMergeUI','Official/ItemMerge','Offline/ItemMergeUI')){
    $paths+=Get-ChildItem -LiteralPath (Join-Path $repository ('unity/Assets/Game/Runtime/'+$directory)) -File |
        ForEach-Object {$_.FullName.Substring($repository.Length+1).Replace('\','/')}
}
if($NativeWork){
    $nativeWorkPath=[IO.Path]::GetFullPath($NativeWork)
    $validationRoot=[IO.Path]::GetFullPath((Join-Path $repository 'output/validation'))
    if(-not $nativeWorkPath.StartsWith($validationRoot+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)){
        throw 'Use an isolated native resource staging directory.'
    }
    $native=Get-Content -LiteralPath (Join-Path $nativeWorkPath 'source-manifest.json') -Raw|ConvertFrom-Json
    @'
import hashlib,json,pathlib,sys
repository,work=map(pathlib.Path,sys.argv[1:])
sys.path.insert(0,str(repository/'scripts'))
from official_source import OfficialSource
from official_bundle_reader import OfficialBundleReader
native=json.loads((work/'source-manifest.json').read_bytes())
for name,expected in native['inputs'].items():
    if isinstance(expected,dict):
        with OfficialBundleReader(OfficialSource()) as reader:
            item=reader.read('WwiseBnk',name)
        actual=dict(item.provenance,sha256=hashlib.sha256(item.data).hexdigest())
    else:
        actual=hashlib.sha256((repository/name).read_bytes()).hexdigest()
    if actual!=expected:raise ValueError('Native resource source changed: '+name)
'@ | & $Python - $repository $nativeWorkPath
    if($LASTEXITCODE -ne 0){throw 'Native resource provenance differs.'}
}
$paths+=@('unity/Assets/Game/Resources/ItemMerge/item-merge-rules.json',
    'unity/Assets/Game/Resources/ItemMerge/item-merge-rules.json.meta',
    'unity/Assets/Game/Runtime/Offline/Progression/OfflineItemMergeCatalog.cs',
    'unity/Assets/Game/Runtime/Offline/Progression/OfflineItemMergeCatalog.cs.meta')
$proof=@{}
foreach($relative in $paths){
    $source=Join-Path $repository $relative
    $target=Join-Path $project $relative.Substring(6)
    $expected=(Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant()
    [void](New-Item -ItemType Directory -Path (Split-Path $target -Parent) -Force)
    Copy-Item -LiteralPath $source -Destination $target -Force
    if((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected){throw ('Source staging changed: '+$relative)}
    $proof[$relative]=$expected
}
if($NativeWork){
    foreach($entry in $native.staged_outputs.PSObject.Properties){
        $source=Join-Path (Join-Path $repository $native.staged) $entry.Name
        $target=Join-Path $project ('Assets/Game/Resources/ItemMerge/Native/'+$entry.Name)
        if((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value){
            throw ('Staged native resource changed: '+$entry.Name)
        }
        [void](New-Item -ItemType Directory -Path (Split-Path $target -Parent) -Force)
        Copy-Item -LiteralPath $source -Destination $target -Force
        if((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value){
            throw ('Native resource copy differs: '+$entry.Name)
        }
        $proof['native/'+$entry.Name]=$entry.Value
    }
}
$fixture=Join-Path $project 'Assets/Editor/ItemMergeSharedValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
$sourceFixture=Join-Path $PSScriptRoot 'fixtures/item_merge_shared_validation.cs'
Copy-Item -LiteralPath $sourceFixture -Destination (Join-Path $fixture 'ItemMergeSharedValidation.cs') -Force
$proof['scripts/fixtures/item_merge_shared_validation.cs']=(Get-FileHash -LiteralPath $sourceFixture -Algorithm SHA256).Hash.ToLowerInvariant()
@{name='ItemMergeSharedValidation';includePlatforms=@('Editor');references=@(
    'Zjcs.Offline.CharacterCreation','Zjcs.Offline.State','Zjcs.Offline.Progression','Zjcs.Official.ItemMerge',
    'Zjcs.Official.ItemMergeUI','Zjcs.Official.ProfessionUI','Zjcs.Official.TreasurePanelData',
    'Zjcs.Offline.ItemMergeUI','Zjcs.Offline.ProfessionUI','Zjcs.Official.World.NativeLabelUI'
)}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $fixture 'ItemMergeSharedValidation.asmdef') -Encoding utf8
$proof|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $work 'staged-source.json') -Encoding utf8
if($StageOnly){Write-Output ('ITEM_MERGE_STAGE_ONLY: '+$work);return}
$priorProject=$env:ZJCS_ITEM_MERGE_PROJECT;$priorOutput=$env:ZJCS_ITEM_MERGE_OUTPUT
$priorNative=$env:ZJCS_ITEM_MERGE_NATIVE
try {
    $env:ZJCS_ITEM_MERGE_PROJECT=$project;$env:ZJCS_ITEM_MERGE_OUTPUT=$work
    $env:ZJCS_ITEM_MERGE_NATIVE=if($NativeWork){'1'}else{''}
    . (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
    . (Join-Path $PSScriptRoot 'assert_unity_shader_log.ps1')
    $log=Join-Path $work 'unity.log'
    $launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @(
        '-muteAudio','-job-worker-count','2','-gc-helper-count','2','-projectPath',('"'+$project+'"'),
        '-executeMethod','ItemMergeSharedValidation.Run','-logFile',('"'+$log+'"'))
    Write-Output ('ITEM_MERGE_SHARED_WORK: '+$work)
    $state=Wait-UnityOnIsolatedDesktop $launch $log 15
    Assert-UnityShaderLog -Path $log
    $result=Join-Path $work 'result.json'
    if($state.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $result)){throw ('Shared merge validation failed: '+$log)}
    $data=Get-Content -LiteralPath $result -Raw|ConvertFrom-Json
    if(-not $data.success){throw ('Shared merge validation failed: '+$result)}
    Get-Content -LiteralPath $result
} finally {$env:ZJCS_ITEM_MERGE_PROJECT=$priorProject;$env:ZJCS_ITEM_MERGE_OUTPUT=$priorOutput;$env:ZJCS_ITEM_MERGE_NATIVE=$priorNative}
