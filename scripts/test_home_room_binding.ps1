param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe'
)
$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$project = [IO.Path]::GetFullPath($ProjectPath)
$validationBase = [IO.Path]::GetFullPath((Join-Path $repository 'output/validation'))
if (-not $project.StartsWith($validationBase + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase) -or
    -not (Test-Path -LiteralPath (Join-Path $project 'ProjectSettings/ProjectVersion.txt'))) {
    throw 'Select an isolated validation project with the verified native house resources and their runtime assemblies.'
}
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'Do not stage into a running Unity project.' }
$work = Join-Path $validationBase ('home-room-binding-' + [Guid]::NewGuid().ToString('N'))
[void](New-Item -ItemType Directory -Path $work)
foreach ($relative in @(
    'Assets/Game/Runtime/Offline/HomeNativeAssets/HomeNativeRoomBinding.cs',
    'Assets/Game/Runtime/Offline/HomeNativeAssets/HomeNativeRoomBinding.cs.meta',
    'Assets/Game/Runtime/Offline/HomeNativeAssets/Zjcs.Offline.HomeNativeAssets.asmdef',
    'Assets/Game/Resources/Home/EntityCreation/catalog.json',
    'Assets/Game/Resources/Home/EntityCreation/catalog.json.meta'
)) {
    $target = Join-Path $project $relative
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    Copy-Item -LiteralPath (Join-Path $repository ('unity/' + $relative)) -Destination $target -Force
}
$routes = Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-native-prefab-references-source-manifest.json') -Raw | ConvertFrom-Json
$houses = @($routes.routes | Where-Object source -eq 'home-house-native')
if ($houses.Count -ne 6) { throw 'All six verified original house routes are required.' }
foreach ($house in $houses) {
    foreach ($relative in @($house.reference, ($house.reference + '.meta'))) {
        $source = Join-Path $repository $relative
        if ((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant() -ne $routes.outputs.$relative) {
            throw ('Original house route changed: ' + $relative)
        }
        $target = Join-Path $project $relative.Substring('unity/'.Length)
        [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
        Copy-Item -LiteralPath $source -Destination $target -Force
    }
}
$fixture = Join-Path $project 'Assets/Editor/RoomBindingValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_room_binding_validation.cs') -Destination (Join-Path $fixture 'HomeRoomBindingValidation.cs') -Force
@{ name='RoomBindingValidation'; includePlatforms=@('Editor'); references=@(
    'Zjcs.Offline.HomeNativeAssets','Zjcs.Official.HomeEntityCreation','Zjcs.Official.HomeEntityRuntime',
    'Zjcs.Official.HomeEntityBindings','Zjcs.Official.HomeFurniture','Zjcs.Official.HomeUI','Zjcs.Official.ProfessionUI'
) } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $fixture 'RoomBindingValidation.asmdef') -Encoding utf8
$env:ZJCS_HOME_ROOM_BINDING_PROJECT = $project
$env:ZJCS_BATTLE_INPUT_AUTOMATION = '1'
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
$log = Join-Path $work 'unity.log'
$process = Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
    '-batchmode','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
    '-projectPath', ('"' + $project + '"'), '-executeMethod','HomeRoomBindingValidation.Run',
    '-logFile', ('"' + $log + '"'))
Write-Output ('Room binding log: ' + $log)
$process.WaitForExit()
if ($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -Pattern '^HOME_ROOM_BINDING_PASSED:' -Quiet)) {
    throw ('Original room/furniture lifecycle validation failed: ' + $log)
}
Write-Output 'HOME_ROOM_BINDING_PASSED'
