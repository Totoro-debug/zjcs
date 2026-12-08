param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe',
    [string]$Python='D:/miniconda3/envs/comm/python.exe',
    [ValidateRange(1,120)][int]$TimeoutMinutes=20
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$validation=Join-Path $repository 'output/validation'
$project=(Get-Item -LiteralPath $ProjectPath).FullName.TrimEnd('\','/')
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project -RequireRuntimeInputs
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'Do not stage into a running source project.' }
$work=Join-Path $validation ('desk-runtime-'+[Guid]::NewGuid().ToString('N'))
[void](New-Item -ItemType Directory -Path $work)
@{format=1;repository=$repository;ownerPid=$PID} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $work '.zjcs-validation.json') -Encoding utf8
(Get-Item -LiteralPath $project).LastWriteTime=Get-Date
(Get-Item -LiteralPath (Split-Path $project)).LastWriteTime=Get-Date
$staged=@{}
foreach($relative in @(
    'Assets/Game/Validation/HomeCommon',
    'Assets/Game/Runtime/Official/HomeTipDots', 'Assets/Game/Runtime/Offline/HomeTipDots',
    'Assets/Game/Runtime/Official/TreasureCultivation',
    'Assets/Game/Runtime/Offline/Progression/OfflineTreasureTipService.cs',
    'Assets/Game/Runtime/Offline/Progression/OfflineTreasureTipService.cs.meta',
    'Assets/Game/Runtime/Offline/Progression/OfflineCharacterPropertyProgress.cs',
    'Assets/Game/Runtime/Presentation/Home/HomeFeatureRuntime.HomeTipDots.cs',
    'Assets/Game/Runtime/Official/HomeFurniture',
    'Assets/Game/Runtime/Official/ProfessionUI/IDynamicTipDotNodeManager.cs',
    'Assets/Game/Runtime/Official/ProfessionUI/IDynamicTipDotNodeManager.cs.meta',
    'Assets/Game/Runtime/Official/PartnersUI/Roster/TipDots/PartnerTipDotServices.cs',
    'Assets/Game/Runtime/Presentation/Home/HomeFeatureRuntime.NativeStorage.cs',
    'Assets/Game/Runtime/Presentation/Home/OfflineHomeCartServices.cs'
)) {
    $source=Join-Path $repository ('unity/'+$relative)
    $files=if((Get-Item -LiteralPath $source).PSIsContainer) { @(Get-ChildItem -LiteralPath $source -File -Recurse) } else { @(Get-Item -LiteralPath $source) }
    foreach($file in $files) {
        $path=$file.FullName.Substring((Join-Path $repository 'unity').Length+1)
        $target=Join-Path $project $path
        [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
        $hash=(Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        Copy-Item -LiteralPath $file.FullName -Destination $target -Force
        if((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $hash -or
            (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -ne $hash) { throw 'Source changed during staging.' }
        $staged['unity/'+$path.Replace('\','/')]=$hash
    }
}
. (Join-Path $PSScriptRoot 'stage_current_home_furniture_validation.ps1')
Sync-CurrentHomeFurnitureValidation -Repository $repository -Project $project

foreach($name in @('home-native-prefab-references','home-tip-dot-catalog','treasure-tips')) {
    $receipt=Get-Content -LiteralPath (Join-Path $repository ('assets/reference/'+$name+'-source-manifest.json')) -Raw | ConvertFrom-Json
    foreach($entry in $receipt.outputs.PSObject.Properties) {
        if(-not $entry.Name.StartsWith('unity/')) { continue }
        $source=Join-Path $repository $entry.Name
        if((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) { throw ('Original bound asset changed: '+$entry.Name) }
        $target=Join-Path $project $entry.Name.Substring(6)
        [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
        Copy-Item -LiteralPath $source -Destination $target -Force
        if((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) { throw 'Bound resource changed during staging.' }
        $staged[$entry.Name]=$entry.Value
    }
}
$staged | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $work 'source-runtime.json') -Encoding utf8
& $Python (Join-Path $PSScriptRoot 'prepare_home_desk_validation.py') --project $project --work $work
if($LASTEXITCODE -ne 0) { throw 'Native workbench fixture preparation failed.' }
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
. (Join-Path $PSScriptRoot 'assert_unity_shader_log.ps1')
$environmentNames = @('ZJCS_DESK_PROJECT','ZJCS_VALIDATION_DIR','ZJCS_REPOSITORY_ROOT','ZJCS_BATTLE_INPUT_AUTOMATION')
$previousEnvironment = @{}
foreach ($name in $environmentNames) { $previousEnvironment[$name] = [Environment]::GetEnvironmentVariable($name) }
try {
    $env:ZJCS_DESK_PROJECT=$project
    $env:ZJCS_VALIDATION_DIR=$work
    $env:ZJCS_REPOSITORY_ROOT=$repository
    $env:ZJCS_BATTLE_INPUT_AUTOMATION='1'
    foreach($phase in @('Import','Run')) {
        $log=Join-Path $work ($phase.ToLowerInvariant()+'.log')
        $arguments=@('-muteAudio','-force-d3d11','-job-worker-count','2','-gc-helper-count','2','-projectPath',('"'+$project+'"'),'-executeMethod',('HomeDeskRuntimeValidation.'+$phase),'-logFile',('"'+$log+'"'))
        if($phase -eq 'Import') { $arguments=@('-batchmode','-nographics','-quit')+$arguments }
        $launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList $arguments
        Write-Output ('Desk '+$phase+' worker PID '+$launch.WorkerId+', output: '+$work)
        $state=Wait-UnityOnIsolatedDesktop $launch $log -TimeoutMinutes $TimeoutMinutes
        Assert-UnityShaderLog -Path $log
        $marker=if($phase -eq 'Import') { 'HOME_DESK_IMPORT_PASSED' } else { 'HOME_DESK_RUNTIME_PASSED:' }
        if($state.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch $marker -Quiet)) { throw ('Workbench '+$phase+' failed: '+$log) }
    }
    Assert-HomeValidationProject -Repository $repository -Project $project -RequireRuntimeInputs
    foreach ($relative in $staged.Keys) {
        if ((Get-FileHash -LiteralPath (Join-Path $project $relative.Substring(6)) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $staged[$relative]) {
            throw ('Validated workbench source changed: '+$relative)
        }
    }
    $result=Get-Content -LiteralPath (Join-Path $work 'desk-result.json') -Raw | ConvertFrom-Json
    if (-not $result.passed) { throw ('Workbench verification failed: '+$result.error) }
    Write-Output ('HOME_DESK_RUNTIME_PASSED: '+$result.checks+' checks; '+$work)
} finally {
    foreach ($name in $environmentNames) { [Environment]::SetEnvironmentVariable($name, $previousEnvironment[$name]) }
}
