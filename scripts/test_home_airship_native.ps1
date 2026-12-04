[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe',
    [ValidateRange(1,180)][int]$TimeoutMinutes = 60,
    [switch]$ActivityBanners
)
$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$project = [IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'The independent validation project is already running.' }
$memory = Get-CimInstance Win32_OperatingSystem
if ($memory.FreePhysicalMemory -lt 4MB -or $memory.FreeVirtualMemory -lt 8MB) {
    throw 'Not enough available memory to start Unity verification.'
}
$work = New-ZjcsValidationWorkspace -Name $(if ($ActivityBanners) { 'airship-banners-native' } else { 'airship-native' })
$receiptName = if ($ActivityBanners) { 'home-airship-activity-banner-native' } else { 'home-airship-native' }
$receipt = Get-Content -LiteralPath (Join-Path $repository ('assets/reference/'+$receiptName+'-source-manifest.json')) -Raw | ConvertFrom-Json
$files = @{}
foreach ($entry in $receipt.outputs.PSObject.Properties) { $files[$entry.Name] = $entry.Value }
if ($ActivityBanners) {
    foreach ($entry in $receipt.inputs.PSObject.Properties | Where-Object { $_.Name.StartsWith('unity/') }) { $files[$entry.Name] = $entry.Value }
    $config = Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-airship-config-source-manifest.json') -Raw | ConvertFrom-Json
    foreach ($entry in $config.outputs.PSObject.Properties) { $files[$entry.Name] = $entry.Value }
    $language = Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-airship-banner-assets-source-manifest.json') -Raw | ConvertFrom-Json
    foreach ($entry in $language.outputs.PSObject.Properties) { $files[$entry.Name] = $entry.Value }
    foreach ($entry in $language.inputs.PSObject.Properties | Where-Object { $_.Name.StartsWith('unity/') }) { $files[$entry.Name] = $entry.Value }
    $routes = Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-native-prefab-references-source-manifest.json') -Raw | ConvertFrom-Json
    foreach ($route in $routes.routes | Where-Object source -eq 'home-airship-activity-banner-native') {
        foreach ($name in @($route.reference,($route.reference+'.meta'))) { $files[$name] = $routes.outputs.$name }
    }
}
foreach ($entry in $files.GetEnumerator()) {
    $entry = [pscustomobject]@{ Name = $entry.Key; Value = $entry.Value }
    if (-not $entry.Name.StartsWith('unity/')) { throw 'Airship output is outside Unity.' }
    $src = Join-Path $repository $entry.Name
    if ((Get-FileHash -LiteralPath $src).Hash.ToLowerInvariant() -ne $entry.Value) {
        throw ('Bound Airship output changed: ' + $entry.Name)
    }
    $dst = Join-Path $project $entry.Name.Substring(6)
    [void](New-Item -ItemType Directory -Path (Split-Path $dst) -Force)
    Copy-Item -LiteralPath $src -Destination $dst -Force
    if ((Get-FileHash -LiteralPath $dst).Hash.ToLowerInvariant() -ne $entry.Value) { throw 'Airship snapshot differs.' }
}
$fixture = Join-Path $project $(if ($ActivityBanners) { 'Assets/Editor/HomeAirshipBannerNativeValidation' } else { 'Assets/Editor/HomeAirshipNativeValidation' })
[void](New-Item -ItemType Directory -Path $fixture -Force)
$fixtures = if ($ActivityBanners) { @('home_airship_banner_native_visual.cs') } else { @('home_airship_native_import.cs', 'home_airship_native_visual.cs') }
foreach ($name in $fixtures) {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot ('fixtures/' + $name)) -Destination (Join-Path $fixture $name) -Force
}
$references = @(
    'Zjcs.Official.HomeFurniture', 'Zjcs.Official.HomeUI', 'Zjcs.Official.WorldUI',
    'Zjcs.Official.HomeSceneInput', 'Zjcs.Offline.HomeSceneInput', 'Zjcs.Official.ProfessionUI',
    'spine-unity', 'spine-csharp', 'Unity.TextMeshPro', 'Unity.RenderPipelines.Universal.Runtime',
    'Unity.RenderPipelines.Core.Runtime'
)
if ($ActivityBanners) { $references += @('Unity.Newtonsoft.Json', 'Zjcs.Official.HomeAirship',
    'Zjcs.Offline.HomeAirship', 'Zjcs.Offline.HomeNativeAssets', 'Zjcs.Official.HomeEntityCreation',
    'Zjcs.Offline.HomeHudUI', 'Zjcs.Official.SystemMessages') }
@{ name = $(if ($ActivityBanners) { 'Zjcs.Validation.HomeAirshipBannerNative' } else { 'Zjcs.Validation.HomeAirshipNative' }); includePlatforms = @('Editor'); references = $references } |
    ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $fixture 'HomeAirshipNativeValidation.asmdef') -Encoding utf8
$previousWork = $env:ZJCS_VALIDATION_DIR
try {
$env:ZJCS_VALIDATION_DIR = $work
if ($ActivityBanners) {
    & python -B (Join-Path $PSScriptRoot 'prepare_home_airship_banner_assets.py') --validation
    if ($LASTEXITCODE) { throw 'Current banner source preparation failed.' }
}
$method = if ($ActivityBanners) { 'AirshipBannerVisualProbe.Run' } else { 'AirshipVisualProbe.Run' }
$passed = if ($ActivityBanners) { 'AIRSHIP_BANNER_NATIVE_RENDER_PASSED:' } else { 'AIRSHIP_NATIVE_RENDER_PASSED:' }
$log = Join-Path $work 'unity.log'
$process = Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
    '-batchmode', '-muteAudio', '-job-worker-count', '2', '-gc-helper-count', '2',
    '-projectPath', ('"' + $project + '"'), '-executeMethod', $method,
    '-logFile', ('"' + $log + '"')
)
Write-Output ('Airship native validation: ' + $work)
$process.PriorityClass = 'BelowNormal'
if (-not $process.WaitForExit($TimeoutMinutes * 60000)) {
    $process.Kill(); $process.WaitForExit(); throw ('Airship validation timed out: ' + $log)
}
if ($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -Pattern $passed -Quiet)) {
    throw ('Airship validation failed: ' + $log)
}
$frames = if ($ActivityBanners) { @('ActivePayItem','SeasonPreviewItem1','SeasonPreviewItem2','SimpleSunnyItemPreview','ActivityEntrySummerItem') } else { @('Airship', 'AirshipSnow', 'Airship_YellowDuck', 'Airship_YellowDuckSnow') }
foreach ($name in $frames) {
    if (-not (Test-Path -LiteralPath (Join-Path $work ($name + '.png')))) { throw ('Missing Airship rendering: ' + $name) }
}
Write-Output ($passed + ' ' + $frames.Count + ' variants')
} finally { $env:ZJCS_VALIDATION_DIR = $previousWork }
