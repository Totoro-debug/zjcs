[CmdletBinding(DefaultParameterSetName='Editor')]
param(
    [Parameter(Mandatory,ParameterSetName='Editor')][string]$ProjectPath,
    [Parameter(Mandatory,ParameterSetName='Player')][string]$Player,
    [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe',
    [ValidateRange(1,180)][int]$TimeoutMinutes = 30,
    [switch]$RoomThemesOnly,
    [switch]$OutsideThemesOnly,
    [switch]$OutsideViewsOnly,
    [ValidateSet(4700,4701,4702,4703,4704,4705)][int[]]$HouseItemIds = @(4701,4702,4703,4704,4705,4700),
    [switch]$KeepOutput
)
$ErrorActionPreference = 'Stop'
if (($RoomThemesOnly -and ($OutsideThemesOnly -or $OutsideViewsOnly)) -or ($OutsideThemesOnly -and $OutsideViewsOnly)) {
    throw 'Select one focused Home validation mode.'
}
if ($HouseItemIds.Count -eq 0 -or @($HouseItemIds | Select-Object -Unique).Count -ne $HouseItemIds.Count) {
    throw 'Select distinct original house themes.'
}
if (-not $RoomThemesOnly -and $PSBoundParameters.ContainsKey('HouseItemIds')) {
    throw 'House selection is only supported for a focused room regression.'
}
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
. (Join-Path $PSScriptRoot 'assert_unity_shader_log.ps1')
. (Join-Path $PSScriptRoot 'windows_player_snapshot.ps1')
$work = New-ZjcsValidationWorkspace -Name 'bed-runtime'
if ($PSCmdlet.ParameterSetName -eq 'Editor') {
    $project = [IO.Path]::GetFullPath($ProjectPath)
    . (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
    Assert-HomeValidationProject -Repository $repository -Project $project -RequireRuntimeInputs
    if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
        $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
    }).Count) { throw 'The validation project is already running.' }
    if (-not (Test-Path -LiteralPath (Join-Path $project 'Assets/Game/Validation/HomeBed/HomeBedRuntimeValidation.cs'))) {
        throw 'Prepare the current independent source project before bed verification.'
    }
    $executable = $Editor
} else {
    $executable = Resolve-ZjcsWindowsPlayerSnapshot -PlayerPath $Player -Workspace $work -Repository $repository
}
$memory = Get-CimInstance Win32_OperatingSystem
if ($memory.FreePhysicalMemory -lt 4MB -or $memory.FreeVirtualMemory -lt 8MB) {
    throw 'Not enough available memory to start Unity verification.'
}
$names = @('ZJCS_BED_PROJECT','ZJCS_VALIDATION_DIR','ZJCS_REPOSITORY_ROOT','ZJCS_BATTLE_INPUT_AUTOMATION','ZJCS_HOME_BED_TIMEOUT_SECONDS',
    'ZJCS_HOME_ROOM_THEMES_ONLY','ZJCS_HOME_ROOM_THEME_IDS','ZJCS_HOME_OUTSIDE_THEMES_ONLY','ZJCS_HOME_OUTSIDE_VIEWS_ONLY')
$previous = @{}
foreach ($name in $names) { $previous[$name] = [Environment]::GetEnvironmentVariable($name) }

try {
    $env:ZJCS_BED_PROJECT = $project
    $env:ZJCS_VALIDATION_DIR = $work
    $env:ZJCS_REPOSITORY_ROOT = $repository
    $env:ZJCS_BATTLE_INPUT_AUTOMATION = '1'
    $env:ZJCS_HOME_BED_TIMEOUT_SECONDS = [string]($TimeoutMinutes * 60)
    $env:ZJCS_HOME_ROOM_THEMES_ONLY = if ($RoomThemesOnly) { '1' } else { '0' }
    $env:ZJCS_HOME_OUTSIDE_THEMES_ONLY = if ($OutsideThemesOnly -or $OutsideViewsOnly) { '1' } else { '0' }
    $env:ZJCS_HOME_OUTSIDE_VIEWS_ONLY = if ($OutsideViewsOnly) { '1' } else { '0' }
    $env:ZJCS_HOME_ROOM_THEME_IDS = $HouseItemIds -join ','
    if ($PSCmdlet.ParameterSetName -eq 'Editor' -and -not $OutsideViewsOnly) {
        $importLog = Join-Path $work 'import.log'
        $launch = Start-UnityOnIsolatedDesktop -Workspace $work -Editor $executable -ArgumentList @(
            '-batchmode','-nographics','-quit','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
            '-projectPath',('"'+$project+'"'),'-executeMethod','HomeBedRuntimeValidation.Import',
            '-logFile',('"'+$importLog+'"'))
        Write-Output "Bed import worker PID=$($launch.WorkerId): $work"
        $importState = Wait-UnityOnIsolatedDesktop $launch $importLog $TimeoutMinutes
        Assert-UnityShaderLog -Path $importLog
        if ($importState.ExitCode -ne 0 -or -not (Select-String -LiteralPath $importLog -SimpleMatch 'HOME_BED_IMPORT_PASSED' -Quiet)) {
            throw "Bed import failed: $importLog"
        }
    }
    $log = Join-Path $work 'runtime.log'
    $arguments = @('-muteAudio','-force-d3d11','-job-worker-count','2','-gc-helper-count','2','-logFile',('"'+$log+'"'))
    if ($PSCmdlet.ParameterSetName -eq 'Editor') {
        $arguments += @('-projectPath',('"'+$project+'"'),'-executeMethod','HomeBedRuntimeValidation.Run')
    } else {
        $arguments += @('-screen-fullscreen','0','-screen-width','675','-screen-height','1463',
            '--zjcs-validate-home-bed',('"'+$work+'"'))
    }
    $launch = Start-UnityOnIsolatedDesktop -Workspace $work -Editor $executable -ArgumentList $arguments
    Write-Output "Bed $($PSCmdlet.ParameterSetName) worker PID=$($launch.WorkerId): $work"
    $runtimeState = Wait-UnityOnIsolatedDesktop $launch $log $TimeoutMinutes
    if ($PSCmdlet.ParameterSetName -eq 'Editor') {
        Assert-HomeValidationProject -Repository $repository -Project $project -RequireRuntimeInputs
    }
    Assert-UnityShaderLog -Path $log
    $resultPath = Join-Path $work 'bed-result.json'
    if (-not (Test-Path -LiteralPath $resultPath)) { throw "Bed verification produced no result: $log" }
    $result = Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
    if ($runtimeState.ExitCode -ne 0 -or -not $result.passed) { throw "Bed verification failed: $($result.error) ($work)" }
    $frames = @()
    if (-not $RoomThemesOnly -and -not $OutsideThemesOnly -and -not $OutsideViewsOnly) {
        $frames = @('01-bed-repair-notice.png','02-bed-can-repair.png','03-bed-repair-dialog.png',
        '03b-bed-repair-effect.png','03b-bed-repair-scene.png','04-bed-repaired.png','04b-bed-native-sleep.png','04c-bed-native-awake.png','05-bed-dialog-open.png',
        '06-bed-tip-level-0.png','07-bed-tip-level-1.png','08-bed-quick-receive-award.png',
        '10-bed-item-fast-tipdot.png','11-bed-fast-selection-dialog.png','12-bed-quick-off-dialog.png')
    foreach ($skinFrame in @('13-skin-4215-christmas.png','14-skin-4222-chinesestyle.png',
        '15-skin-4234-anniversary.png','16-skin-4244-odyssey.png','17-skin-4254-nonhuman.png',
        '18-skin-4257-halloween.png','19-skin-4201-default.png')) {
        $frames += $skinFrame, ('restored-' + $skinFrame)
    }
    foreach ($skinId in 4215,4222,4234,4244,4254,4257,4201) {
        $frames += "skin-$skinId-sleep.png", "skin-$skinId-awake.png"
    }
    }
    foreach ($frame in $frames) {
        if (-not (Test-Path -LiteralPath (Join-Path $work $frame))) { throw "Missing rendered bed frame: $frame" }
    }
    if ($OutsideThemesOnly -or $OutsideViewsOnly) {
        $suffixes = if ($OutsideViewsOnly) { @('', '-snow') } else { @('', '-snow', '-restored') }
        foreach ($id in 4601,4602,4603,4604,4600) {
            foreach ($suffix in $suffixes) {
                if (-not (Test-Path -LiteralPath (Join-Path $work "outside-$id$suffix.png"))) { throw "Missing exterior frame: $id$suffix" }
            }
        }
    } else {
        foreach ($id in $HouseItemIds) {
            $houseFrames = @("house-$id.png", "restored-house-$id.png", "house-$id-sleep.png", "house-$id-awake.png")
            if ($id -ne 4700) { $houseFrames += "house-preview-$id.png", "house-preview-restored-$id.png" }
            foreach ($frame in $houseFrames) {
                if (-not (Test-Path -LiteralPath (Join-Path $work $frame))) { throw "Missing rendered native room frame: $frame" }
            }
        }
    }
    $passedLabel = if ($OutsideViewsOnly) { 'HOME_OUTSIDE_VIEWS_PASSED' } elseif ($OutsideThemesOnly) { 'HOME_OUTSIDE_RUNTIME_PASSED' } else { 'HOME_BED_RUNTIME_PASSED' }
    Write-Output "${passedLabel}: $($result.checks) checks; $work"
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $previous[$name]) }
    # Retain rendered frames for inspection; cleanup is restricted to the owning session.
}
