param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe'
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
    'unity/Assets/Game/Runtime/Offline/Progression/OfflineItemMergeService.cs',
    'unity/Assets/Game/Runtime/Offline/Progression/OfflineItemMergeService.cs.meta')
foreach($directory in @('Official/ItemMergeUI','Official/ItemMerge')){
    $paths+=Get-ChildItem -LiteralPath (Join-Path $repository ('unity/Assets/Game/Runtime/'+$directory)) -File |
        ForEach-Object {$_.FullName.Substring($repository.Length+1).Replace('\','/')}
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
$fixture=Join-Path $project 'Assets/Editor/ItemMergeSharedValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
$sourceFixture=Join-Path $PSScriptRoot 'fixtures/item_merge_shared_validation.cs'
Copy-Item -LiteralPath $sourceFixture -Destination (Join-Path $fixture 'ItemMergeSharedValidation.cs') -Force
$proof['scripts/fixtures/item_merge_shared_validation.cs']=(Get-FileHash -LiteralPath $sourceFixture -Algorithm SHA256).Hash.ToLowerInvariant()
@{name='ItemMergeSharedValidation';includePlatforms=@('Editor');references=@(
    'Zjcs.Offline.CharacterCreation','Zjcs.Offline.State','Zjcs.Offline.Progression','Zjcs.Official.ItemMerge',
    'Zjcs.Official.ItemMergeUI','Zjcs.Official.ProfessionUI'
)}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $fixture 'ItemMergeSharedValidation.asmdef') -Encoding utf8
$proof|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $work 'staged-source.json') -Encoding utf8
$priorProject=$env:ZJCS_ITEM_MERGE_PROJECT;$priorOutput=$env:ZJCS_ITEM_MERGE_OUTPUT
try {
    $env:ZJCS_ITEM_MERGE_PROJECT=$project;$env:ZJCS_ITEM_MERGE_OUTPUT=$work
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
} finally {$env:ZJCS_ITEM_MERGE_PROJECT=$priorProject;$env:ZJCS_ITEM_MERGE_OUTPUT=$priorOutput}
