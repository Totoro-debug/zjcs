[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe',
    [ValidateRange(1,180)][int]$TimeoutMinutes=30
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
. (Join-Path $PSScriptRoot 'assert_unity_shader_log.ps1')
$project=[IO.Path]::GetFullPath($ProjectPath)
Assert-HomeValidationProject -Repository $repository -Project $project
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'The pickup verification project is running.' }
$work=New-ZjcsValidationWorkspace -Name 'home-native-pickups'
$files=@('Assets/Game/Runtime/Presentation/Home/HomeRewardView.cs',
    'Assets/Game/Runtime/Presentation/Home/HomeFeatureRuntime.RandomRewards.cs',
    'Assets/Game/Runtime/Presentation/Home/HomeFeatureRuntime.RandomRewards.cs.meta',
    'Assets/Game/Runtime/Presentation/Home/HomeFeatureRuntime.NativeStorage.cs',
    'Assets/Game/Runtime/Presentation/Home/HomeFeatureRuntime.DecorationPreview.cs',
    'Assets/Game/Runtime/Presentation/Home/Zjcs.Presentation.Home.asmdef',
    'Assets/Game/Runtime/Offline/HomeNativeAssets/HomeNativeEntityRegistry.cs',
    'Assets/Game/Resources/Home/NativeRewardLeafPrefabs.asset',
    'Assets/Game/Resources/Home/NativeRewardLeafPrefabs.asset.meta')
foreach ($folder in @('Assets/Game/Runtime/Offline/Home','Assets/Game/Runtime/Offline/HomeRandomRewards','Assets/Game/Validation/HomeCommon')) {
    $files += $folder+'.meta'
    $files += @(Get-ChildItem -LiteralPath (Join-Path $repository ('unity/'+$folder)) -File -Recurse |
        ForEach-Object { $_.FullName.Substring($repository.Length+7).Replace('\','/') })
}
$hashes=@{}
foreach ($relative in ($files | Select-Object -Unique)) {
    $source=Join-Path $repository ('unity/'+$relative)
    $target=Join-Path $project $relative
    $hashes[$relative]=(Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    Copy-Item -LiteralPath $source -Destination $target -Force
}
python (Join-Path $PSScriptRoot 'prepare_home_pickup_validation.py') --project $project
if ($LASTEXITCODE -ne 0) { throw 'Pickup fixture preparation failed.' }
$hashes | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $work 'source-inputs.json') -Encoding utf8
$names=@('ZJCS_PICKUP_PROJECT','ZJCS_VALIDATION_DIR')
$prior=@{}
foreach ($name in $names) { $prior[$name]=[Environment]::GetEnvironmentVariable($name) }
try {
    $env:ZJCS_PICKUP_PROJECT=$project
    $env:ZJCS_VALIDATION_DIR=$work
    $log=Join-Path $work 'runtime.log'
    $launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @(
        '-muteAudio','-force-d3d11','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','HomePickupRuntimeValidation.Run','-logFile',('"'+$log+'"'))
    Write-Output ('Formal Home native pickup verification: '+$work)
    $state=Wait-UnityOnIsolatedDesktop $launch $log -TimeoutMinutes $TimeoutMinutes
    Assert-UnityShaderLog -Path $log
    foreach ($relative in $hashes.Keys) {
        if ((Get-FileHash -LiteralPath (Join-Path $project $relative) -Algorithm SHA256).Hash -ne $hashes[$relative]) {
            throw ('Validated pickup input changed: '+$relative)
        }
    }
    $result=Get-Content -LiteralPath (Join-Path $work 'pickup-result.json') -Raw | ConvertFrom-Json
    if ($state.ExitCode -ne 0 -or -not $result.passed) { throw ('Native pickup verification failed: '+$result.error+' '+$work) }
    Write-Output ('HOME_PICKUP_RUNTIME_PASSED: '+$result.checks+' checks; '+$work)
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name,$prior[$name]) }
}
