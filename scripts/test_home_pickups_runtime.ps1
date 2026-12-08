[CmdletBinding(DefaultParameterSetName='Editor')]
param(
    [Parameter(Mandatory,ParameterSetName='Editor')][string]$ProjectPath,
    [Parameter(Mandatory,ParameterSetName='Player')][string]$Player,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe',
    [ValidateRange(1,180)][int]$TimeoutMinutes=30
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
. (Join-Path $PSScriptRoot 'assert_unity_shader_log.ps1')
. (Join-Path $PSScriptRoot 'windows_player_snapshot.ps1')
$work=New-ZjcsValidationWorkspace -Name 'home-native-pickups'
$hashes=@{}
if ($PSCmdlet.ParameterSetName -eq 'Editor') {
    $project=[IO.Path]::GetFullPath($ProjectPath)
    Assert-HomeValidationProject -Repository $repository -Project $project -RequireRuntimeInputs
    if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
        $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
    }).Count) { throw 'The pickup verification project is running.' }
    if (Test-Path -LiteralPath (Join-Path $project 'Assets/Editor/HomePickupValidation')) {
        throw 'Use a source project without the superseded Editor-only pickup fixture.'
    }
    $files=@('Assets/Game/Runtime/Presentation/Home/HomeRewardView.cs',
        'Assets/Game/Runtime/Presentation/CharacterCreation/CharacterCreationFlowController.cs',
        'Assets/Game/Runtime/Presentation/Home/HomeFeatureRuntime.RandomRewards.cs',
        'Assets/Game/Runtime/Presentation/Home/HomeFeatureRuntime.RandomRewards.cs.meta',
        'Assets/Game/Runtime/Presentation/Home/HomeFeatureRuntime.NativeStorage.cs',
        'Assets/Game/Runtime/Presentation/Home/HomeFeatureRuntime.DecorationPreview.cs',
        'Assets/Game/Runtime/Presentation/Home/Zjcs.Presentation.Home.asmdef',
        'Assets/Game/Runtime/Offline/HomeNativeAssets/HomeNativeEntityRegistry.cs',
        'Assets/Game/Resources/Home/NativeRewardLeafPrefabs.asset',
        'Assets/Game/Resources/Home/NativeRewardLeafPrefabs.asset.meta')
    foreach ($folder in @('Assets/Game/Runtime/Offline/Home','Assets/Game/Runtime/Offline/HomeRandomRewards','Assets/Game/Validation/HomeCommon','Assets/Game/Validation/HomePickups')) {
        $files += $folder+'.meta'
        $files += @(Get-ChildItem -LiteralPath (Join-Path $repository ('unity/'+$folder)) -File -Recurse |
            ForEach-Object { $_.FullName.Substring($repository.Length+7).Replace('\','/') })
    }
    foreach ($relative in ($files | Select-Object -Unique)) {
        $source=Join-Path $repository ('unity/'+$relative)
        $target=Join-Path $project $relative
        $hashes[$relative]=(Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
        [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
        Copy-Item -LiteralPath $source -Destination $target -Force
    }
    $hashes | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $work 'source-inputs.json') -Encoding utf8
    $executable=$Editor
} else {
    $executable=Resolve-ZjcsWindowsPlayerSnapshot -PlayerPath $Player -Workspace $work -Repository $repository
    $managed=Join-Path (Split-Path $executable) ([IO.Path]::GetFileNameWithoutExtension($executable)+'_Data/Managed/Zjcs.Validation.HomePickups.dll')
    if (-not (Test-Path -LiteralPath $managed)) { throw 'Build the committed pickup Player verification entry before launching this candidate.' }
}
$memory=Get-CimInstance Win32_OperatingSystem
if ($memory.FreePhysicalMemory -lt 4MB -or $memory.FreeVirtualMemory -lt 8MB) {
    throw 'Not enough available memory to start Unity verification.'
}
$names=@('ZJCS_PICKUP_PROJECT','ZJCS_VALIDATION_DIR','ZJCS_REPOSITORY_ROOT','ZJCS_BATTLE_INPUT_AUTOMATION')
$prior=@{}
foreach ($name in $names) { $prior[$name]=[Environment]::GetEnvironmentVariable($name) }
try {
    $env:ZJCS_PICKUP_PROJECT=$project
    $env:ZJCS_VALIDATION_DIR=$work
    $env:ZJCS_REPOSITORY_ROOT=$repository
    $env:ZJCS_BATTLE_INPUT_AUTOMATION='1'
    $log=Join-Path $work 'runtime.log'
    $arguments=@('-muteAudio','-force-d3d11','-job-worker-count','2','-gc-helper-count','2','-logFile',('"'+$log+'"'))
    if ($PSCmdlet.ParameterSetName -eq 'Editor') {
        $arguments+=@('-projectPath',('"'+$project+'"'),'-executeMethod','HomePickupRuntimeValidation.Run')
    } else {
        $arguments+=@('-screen-fullscreen','0','-screen-width','675','-screen-height','1463',
            '--zjcs-validate-home-pickups',('"'+$work+'"'))
    }
    $launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $executable -ArgumentList $arguments
    Write-Output ('Formal Home native pickup '+$PSCmdlet.ParameterSetName+' verification: '+$work)
    $state=Wait-UnityOnIsolatedDesktop $launch $log -TimeoutMinutes $TimeoutMinutes
    if ($PSCmdlet.ParameterSetName -eq 'Editor') {
        Assert-HomeValidationProject -Repository $repository -Project $project -RequireRuntimeInputs
    }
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
