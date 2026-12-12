param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe',
    [switch]$RenderNativeLeaves
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$currentSource=(Get-Content -LiteralPath (Join-Path $repository 'official-source.json') -Raw|ConvertFrom-Json).active
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'Do not stage into a running validation project.' }
$proof=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-random-reward-items-source-manifest.json') -Raw | ConvertFrom-Json
if ($proof.manifest -ne $currentSource) { throw 'Use the selected original pickup items.' }
foreach ($entry in $proof.inputs.PSObject.Properties) {
    if (-not $entry.Name.StartsWith('unity/')) { continue }
    foreach ($sharedPath in @((Join-Path $repository $entry.Name),(Join-Path $project $entry.Name.Substring(6)))) {
        if (-not (Test-Path -LiteralPath $sharedPath) -or
            (Get-FileHash -LiteralPath $sharedPath -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
            throw ('Refresh the visitor shared type or its validation snapshot: '+$entry.Name)
        }
    }
}
foreach ($group in @($proof.outputs,$proof.validation_inputs)) {
    foreach ($entry in $group.PSObject.Properties) {
        if ((Get-FileHash -LiteralPath (Join-Path $repository $entry.Name) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
            throw ('Changed pickup-item input: '+$entry.Name)
        }
    }
}
foreach ($entry in $proof.outputs.PSObject.Properties) {
    if (-not $entry.Name.StartsWith('unity/')) { throw 'Unexpected pickup items runtime output.' }
    $target=Join-Path $project $entry.Name.Substring(6)
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    Copy-Item -LiteralPath (Join-Path $repository $entry.Name) -Destination $target -Force
}
$fixture=Join-Path $project 'Assets/Editor/HomeRandomRewardItemsValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$work=New-ZjcsValidationWorkspace -Name 'home-random-reward-items'
$leaves=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-random-reward-leaves-native-source-manifest.json') -Raw | ConvertFrom-Json
if ($leaves.manifest -ne $currentSource) { throw 'Use the selected native leaf closure.' }
foreach ($entry in $leaves.outputs.PSObject.Properties) {
    $asset=Join-Path $repository $entry.Name
    if ((Get-FileHash -LiteralPath $asset -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) { throw ('Changed original leaf: '+$entry.Name) }
    $target=Join-Path $project $entry.Name.Substring(6)
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    Copy-Item -LiteralPath $asset -Destination $target -Force
}
$config=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-skin-configuration-source-manifest.json') -Raw | ConvertFrom-Json
$house=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-house-native-source-manifest.json') -Raw | ConvertFrom-Json
if ($house.manifest -ne $currentSource) { throw 'Use the selected original Spine resource for the component animation check.' }
foreach ($entry in $house.outputs.PSObject.Properties) {
    foreach ($assetPath in @((Join-Path $repository $entry.Name),(Join-Path $project $entry.Name.Substring(6)))) {
        if (-not (Test-Path -LiteralPath $assetPath) -or (Get-FileHash -LiteralPath $assetPath -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) { throw ('Changed original animation validation asset: '+$entry.Name) }
    }
}
$sourceLeaves=@(foreach ($asset in $leaves.configured_assets) {
    $name=[IO.Path]::GetFileNameWithoutExtension($asset.path)
    $prefab=@($leaves.prefabs | Where-Object { $_.name -eq $name })
    if ($prefab.Count -ne 1) { throw ('Ambiguous original leaf: '+$name) }
    @{guid=$asset.guid;prefab=$prefab[0].prefab.Substring(6)}
})
@{configuration=$config.asset.Substring(6);groups=$config.configuration.mLeavePrefabConfigs;leaves=$sourceLeaves;renderFolder=$(if ($RenderNativeLeaves) { $work } else { '' });skeletonRoots=@($house.prefabs | ForEach-Object { [IO.Path]::GetDirectoryName($_.prefab.Substring(6)).Replace('\','/') } | Sort-Object -Unique)} |
    ConvertTo-Json -Depth 100 | Set-Content -LiteralPath (Join-Path $fixture 'source.json') -Encoding utf8
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_random_reward_items_validation.cs') -Destination (Join-Path $fixture 'HomeRandomRewardItemsValidation.cs') -Force
@{ name='HomeRandomRewardItemsValidation'; includePlatforms=@('Editor'); references=@('Zjcs.Official.HomeRandomRewardItems','Zjcs.Official.HomeEntityCreation','Zjcs.Official.HomeEntityBindings','Zjcs.Official.HomeFurniture','Zjcs.Official.HomeSkinConfiguration','Zjcs.Official.HomeUI','Zjcs.Official.ProfessionUI','Zjcs.Official.HomeSceneInput','Zjcs.Official.HomeMainUiControls','spine-unity','spine-csharp','Unity.Newtonsoft.Json') } |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $fixture 'HomeRandomRewardItemsValidation.asmdef') -Encoding utf8
$log=Join-Path $work 'unity.log'
$arguments=@('-batchmode','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
    '-projectPath',('"'+$project+'"'),'-executeMethod','HomeRandomRewardItemsValidation.Run','-logFile',('"'+$log+'"'))
if ($RenderNativeLeaves) { $arguments+=@('-force-d3d11','-screen-width','608','-screen-height','1080') } else { $arguments+='-nographics' }
$launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList $arguments
Write-Output ('Pickup-item runtime log: '+$log)
$state=Wait-UnityOnIsolatedDesktop $launch $log
if ($state.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -Pattern '^HOME_RANDOM_REWARD_ITEMS_PASSED:' -Quiet)) {
    throw ('Original pickup-item validation failed: '+$log)
}
Write-Output 'HOME_RANDOM_REWARD_ITEMS_PASSED'
