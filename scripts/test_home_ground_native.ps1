param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [Parameter(Mandatory)][string]$StagedReceipt,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe',
    [ValidateRange(1,120)][int]$TimeoutMinutes=30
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
$receiptPath=[IO.Path]::GetFullPath($StagedReceipt)
$validation=[IO.Path]::GetFullPath((Join-Path $repository 'output/validation'))
if (-not $receiptPath.StartsWith($validation+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)) {
    throw 'Use this session''s independently staged native ground receipt.'
}
$proof=Get-Content -LiteralPath $receiptPath -Raw | ConvertFrom-Json
if ($proof.manifest -ne $currentSource) { throw 'Use the selected original ground source.' }
if ((Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'prepare_current_home_ground.py') -Algorithm SHA256).Hash.ToLowerInvariant() -ne $proof.generator_sha256) {
    throw 'The native ground generator changed after staging.'
}
foreach ($entry in $proof.inputs.PSObject.Properties) {
    $original=Join-Path $repository $entry.Name
    if (-not (Test-Path -LiteralPath $original -PathType Leaf) -or
        (Get-FileHash -LiteralPath $original -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
        throw ('Restage changed original ground input: '+$entry.Name)
    }
}
$tips=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-visitor-presence-tips-source-manifest.json') -Raw | ConvertFrom-Json
foreach ($entry in $tips.outputs.PSObject.Properties) {
    if (-not $entry.Name.StartsWith('unity/')) { throw 'Unexpected visitor tip runtime output.' }
    $source=Join-Path $repository $entry.Name
    if ((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
        throw ('Changed native ground tip condition: '+$entry.Name)
    }
    $target=Join-Path $project $entry.Name.Substring(6)
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    Copy-Item -LiteralPath $source -Destination $target -Force
}
$staged=[IO.Path]::GetFullPath((Join-Path $repository $proof.staged_folder))
if (-not $staged.StartsWith((Split-Path $receiptPath)+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)) {
    throw 'Ground payload escapes its staged workspace.'
}
$targetRoot=Join-Path $project 'Assets/Official/Home/Ground/Current'
foreach ($entry in $proof.outputs.PSObject.Properties) {
    $source=[IO.Path]::GetFullPath((Join-Path $staged $entry.Name))
    $target=[IO.Path]::GetFullPath((Join-Path $targetRoot $entry.Name))
    if (-not $source.StartsWith($staged+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase) -or
        -not $target.StartsWith($targetRoot+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)) {
        throw 'Invalid native ground output path.'
    }
    if ((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
        throw ('Changed staged ground output: '+$entry.Name)
    }
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    Copy-Item -LiteralPath $source -Destination $target -Force
}
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$work=New-ZjcsValidationWorkspace -Name 'home-ground-native-render'
$fixture=Join-Path $project 'Assets/Editor/HomeGroundNativeValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
@{output=$work;prefabs=$proof.prefabs} | ConvertTo-Json -Depth 100 |
    Set-Content -LiteralPath (Join-Path $fixture 'source.json') -Encoding utf8
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_ground_native_validation.cs') -Destination (Join-Path $fixture 'HomeGroundNativeValidation.cs') -Force
@{name='HomeGroundNativeValidation';includePlatforms=@('Editor');references=@(
    'Zjcs.Official.HomeRandomRewardItems','Zjcs.Official.HomeEntityCreation','Zjcs.Official.HomeFurniture',
    'Zjcs.Official.HomeSceneInput','Zjcs.Official.HomeMainUiControls','Zjcs.Official.HomeUI',
    'Zjcs.Official.HomeSkinConfiguration','Zjcs.Official.HomeVisitorHost','Zjcs.Official.HomeVisitorViews',
    'Zjcs.Official.ProfessionUI','Zjcs.Official.HomeNativeTime','Zjcs.Offline.HomeNativeTime',
    'Zjcs.Offline.HomeNativeAssets','spine-unity','spine-csharp','Unity.Newtonsoft.Json')} |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $fixture 'HomeGroundNativeValidation.asmdef') -Encoding utf8
$log=Join-Path $work 'unity.log'
$launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @(
    '-batchmode','-muteAudio','-job-worker-count','2','-gc-helper-count','2','-force-d3d11',
    '-screen-width','608','-screen-height','1080','-projectPath',('"'+$project+'"'),
    '-executeMethod','HomeGroundNativeValidation.Run','-logFile',('"'+$log+'"'))
Write-Output ('Native ground runtime log: '+$log)
$state=Wait-UnityOnIsolatedDesktop $launch $log -TimeoutMinutes $TimeoutMinutes
foreach ($entry in $proof.outputs.PSObject.Properties) {
    $target=Join-Path $targetRoot $entry.Name
    if (-not (Test-Path -LiteralPath $target) -or
        (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
        throw ('Validated native ground changed during execution: '+$entry.Name)
    }
}
if ($state.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -Pattern '^HOME_GROUND_NATIVE_PASSED:' -Quiet)) {
    throw ('Original native ground validation failed: '+$log)
}
Write-Output 'HOME_GROUND_NATIVE_PASSED'
