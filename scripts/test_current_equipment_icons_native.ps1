param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe'
)
$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$currentSource=(Get-Content -LiteralPath (Join-Path $repository 'official-source.json') -Raw|ConvertFrom-Json).active
$project = [IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
. (Join-Path $PSScriptRoot 'assert_unity_shader_log.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'Stop the validation project before staging its inputs.' }
$proof = Get-Content -LiteralPath (Join-Path $repository 'assets/reference/character-ui/equipment-icons-native-source-manifest.json') -Raw | ConvertFrom-Json
if ($proof.manifest -ne $currentSource) { throw 'Use the selected official equipment icon source.' }
$inputs = @{}
foreach ($row in $proof.installed_outputs) { $inputs[$row.path] = $row.sha256 }
$paths = @('unity/Assets/Game/Runtime/Official/EquipmentUI',
    'unity/Assets/Game/Runtime/Offline/EquipmentUI', 'unity/Assets/Game/Validation/InitialMainline',
    'unity/Assets/Game/Resources/Equipment/Icons', 'unity/Assets/Official/Equipment/NativeIcons')
foreach ($folder in $paths) {
    foreach ($file in Get-ChildItem -LiteralPath (Join-Path $repository $folder) -File -Recurse) {
        $relative = $file.FullName.Substring($repository.Length + 1).Replace('\','/')
        if (-not $inputs.ContainsKey($relative)) { $inputs[$relative] = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash }
    }
    $meta = Join-Path $repository ($folder + '.meta')
    $inputs[$folder + '.meta'] = (Get-FileHash -LiteralPath $meta -Algorithm SHA256).Hash
}
foreach ($relative in @('unity/Assets/Game/Runtime/Presentation/Home/HomeHudView.NativeEquipment.cs')) {
    $inputs[$relative] = (Get-FileHash -LiteralPath (Join-Path $repository $relative) -Algorithm SHA256).Hash
}
foreach ($relative in $inputs.Keys) {
    if (-not $relative.StartsWith('unity/')) { throw 'Unexpected equipment input outside Unity.' }
    $source = Join-Path $repository $relative
    if ((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash -ne $inputs[$relative]) { throw ('Equipment input changed: ' + $relative) }
    $target = Join-Path $project $relative.Substring(6)
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    Copy-Item -LiteralPath $source -Destination $target -Force
}
$work = New-ZjcsValidationWorkspace -Name 'equipment-icons-native'
$inputs | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $work 'source-inputs.json') -Encoding utf8
$priorWear = [Environment]::GetEnvironmentVariable('ZJCS_INITIAL_EQUIPMENT_WEAR')
try {
    $env:ZJCS_INITIAL_EQUIPMENT_WEAR = '1'
    $log = Join-Path $work 'unity.log'
    $launch = Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @(
        '-muteAudio','-force-d3d11','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','InitialMainlineHomeValidation.Run',
        '-logFile',('"'+$log+'"'))
    Write-Output ('Native equipment icon flow: ' + $work)
    $state = Wait-UnityOnIsolatedDesktop $launch $log -TimeoutMinutes 30
    Assert-UnityShaderLog -Path $log
    foreach ($relative in $inputs.Keys) {
        if ((Get-FileHash -LiteralPath (Join-Path $project $relative.Substring(6)) -Algorithm SHA256).Hash -ne $inputs[$relative]) {
            throw ('Validated equipment input changed: ' + $relative)
        }
    }
    if ($state.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -Pattern '^INITIAL_NATIVE_EQUIPMENT_WEAR_PASSED:' -Quiet)) {
        throw ('Original reward, list, comparison and durable wear flow failed: ' + $log)
    }
    foreach ($frame in @('initial-equipment-real-list.png','initial-equipment-real-compare.png','initial-equipment-real-worn.png')) {
        if (-not (Test-Path -LiteralPath (Join-Path $work $frame))) { throw ('Missing native equipment render: ' + $frame) }
    }
    Write-Output 'CURRENT_EQUIPMENT_ICONS_NATIVE_PASSED'
} finally { [Environment]::SetEnvironmentVariable('ZJCS_INITIAL_EQUIPMENT_WEAR', $priorWear) }
