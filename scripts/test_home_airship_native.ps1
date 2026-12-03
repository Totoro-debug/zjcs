[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe',
    [ValidateRange(1,180)][int]$TimeoutMinutes = 60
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
$work = New-ZjcsValidationWorkspace -Name 'airship-native'
$receipt = Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-airship-native-source-manifest.json') -Raw | ConvertFrom-Json
foreach ($entry in $receipt.outputs.PSObject.Properties) {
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
$fixture = Join-Path $project 'Assets/Editor/HomeAirshipNativeValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
foreach ($name in @('home_airship_native_import.cs', 'home_airship_native_visual.cs')) {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot ('fixtures/' + $name)) -Destination (Join-Path $fixture $name) -Force
}
@{ name = 'Zjcs.Validation.HomeAirshipNative'; includePlatforms = @('Editor'); references = @(
    'Zjcs.Official.HomeFurniture', 'Zjcs.Official.HomeUI', 'Zjcs.Official.WorldUI',
    'Zjcs.Official.HomeSceneInput', 'Zjcs.Offline.HomeSceneInput', 'Zjcs.Official.ProfessionUI',
    'spine-unity', 'spine-csharp', 'Unity.TextMeshPro', 'Unity.RenderPipelines.Universal.Runtime',
    'Unity.RenderPipelines.Core.Runtime'
) } | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $fixture 'HomeAirshipNativeValidation.asmdef') -Encoding utf8
$env:ZJCS_VALIDATION_DIR = $work
$log = Join-Path $work 'unity.log'
$process = Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
    '-batchmode', '-muteAudio', '-job-worker-count', '2', '-gc-helper-count', '2',
    '-projectPath', ('"' + $project + '"'), '-executeMethod', 'AirshipVisualProbe.Run',
    '-logFile', ('"' + $log + '"')
)
Write-Output ('Airship native validation: ' + $work)
if (-not $process.WaitForExit($TimeoutMinutes * 60000)) {
    $process.Kill(); $process.WaitForExit(); throw ('Airship validation timed out: ' + $log)
}
if ($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -Pattern 'AIRSHIP_NATIVE_RENDER_PASSED:' -Quiet)) {
    throw ('Airship validation failed: ' + $log)
}
foreach ($name in @('Airship', 'AirshipSnow', 'Airship_YellowDuck', 'Airship_YellowDuckSnow')) {
    if (-not (Test-Path -LiteralPath (Join-Path $work ($name + '.png')))) { throw ('Missing Airship rendering: ' + $name) }
}
Write-Output 'AIRSHIP_NATIVE_RENDER_PASSED: 4 variants'
