param([Parameter(Mandatory)][string]$Workspace, [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe', [switch]$Retry)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
$workspace = [IO.Path]::GetFullPath($Workspace)
if ([IO.Path]::GetDirectoryName($workspace) -ne (Get-ZjcsValidationRoot) -or
    -not (Test-Path -LiteralPath (Join-Path $workspace '.zjcs-validation.json')) -or
    -not (Test-Path -LiteralPath (Join-Path $workspace 'current-activity-page-stage/exploratory-overlay.json'))) {
    throw 'An owned focused activity-page validation workspace is required.'
}
$project = (Join-Path $workspace 'source/unity').Replace('\','/')
$log = Join-Path $workspace 'current-activity-page-unity.log'
$exitPath = Join-Path $workspace 'current-activity-page-unity-exit.json'
if ((Test-Path -LiteralPath $log) -or (Test-Path -LiteralPath $exitPath)) {
    if (-not $Retry -or ((Test-Path -LiteralPath $exitPath) -and
        (Get-Content -LiteralPath $exitPath -Raw | ConvertFrom-Json).exit_code -eq 0)) {
        throw 'Use a fresh validation attempt, or retry an unsuccessful attempt.'
    }
    $attempt = 1
    while (Test-Path -LiteralPath (Join-Path $workspace ('current-activity-page-previous-' + $attempt))) { $attempt++ }
    $prior = Join-Path $workspace ('current-activity-page-previous-' + $attempt)
    New-Item -ItemType Directory -Path $prior -ErrorAction Stop | Out-Null
    foreach ($path in @($log, $exitPath)) { if (Test-Path -LiteralPath $path) { Move-Item -LiteralPath $path -Destination $prior } }
}
$previous = $env:ZJCS_VALIDATION_DIR
$process = $null
try {
    $env:ZJCS_VALIDATION_DIR = $workspace
    $env:ZJCS_SKILLS_AUTORUN = '1'
    $env:ZJCS_BATTLE_INPUT_AUTOMATION = '1'
    $env:ZJCS_BATTLE_HOSTS_ACCEPTANCE = '1'
    $env:ZJCS_BATTLE_HOSTS_DIRECT = '1'
    $env:ZJCS_BATTLE_HOSTS_ONLY = 'dailyChallenge'
    $env:ZJCS_CURRENT_ACTIVITY_PAGE_PROBE = '1'
    $process = Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
        '-muteAudio','-force-d3d11','-job-worker-count','2','-gc-helper-count','2',
        '-screen-width','608','-screen-height','1080','-projectPath',('"' + $project + '"'),
        '-executeMethod','Zjcs.Editor.Skills.SkillPlayModeAcceptance.Run','-logFile',('"' + $log + '"'))
    $process.PriorityClass = 'BelowNormal'
    Write-Output "Current native activity page validation PID=$($process.Id): $workspace"
    $deadline = [DateTime]::UtcNow.AddHours(2)
    while (-not $process.WaitForExit(10000)) {
        if ([DateTime]::UtcNow -gt $deadline -or (Get-CimInstance Win32_OperatingSystem).FreeVirtualMemory -lt 2MB -or
            ((Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors|Assembly has duplicate references' -Quiet))) {
            throw "Activity page validation stopped after timeout, low memory or compilation failure: $log"
        }
    }
    @{ exit_code = $process.ExitCode; project = $project } | ConvertTo-Json |
        Set-Content -LiteralPath $exitPath -Encoding utf8
    if ($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch '[Skills acceptance] passed' -Quiet) -or
        -not (Test-Path -LiteralPath (Join-Path $workspace 'current-activity-page-passed.txt'))) {
        throw "Activity page native Play Mode validation failed: $log"
    }
    Write-Output 'Current native activity page Play Mode validation passed.'
}
finally {
    if ($process -and -not $process.HasExited) { $process.Kill(); $process.WaitForExit() }
    $env:ZJCS_VALIDATION_DIR = $previous
}
