param([Parameter(Mandatory)][string]$Workspace, [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe', [switch]$Retry)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
$workspace = [IO.Path]::GetFullPath($Workspace)
if ([IO.Path]::GetDirectoryName($workspace) -ne (Get-ZjcsValidationRoot) -or
    -not (Test-Path -LiteralPath (Join-Path $workspace '.zjcs-validation.json')) -or
    -not (Test-Path -LiteralPath (Join-Path $workspace 'story-dialog-validation-inputs.json'))) {
    throw 'An owned focused story-dialog validation workspace is required.'
}
$project = (Join-Path $workspace 'focused-unity').Replace('\','/')
$log = Join-Path $workspace 'story-dialog-unity.log'
$exitPath = Join-Path $workspace 'story-dialog-unity-exit.json'
if ((Test-Path -LiteralPath $log) -or (Test-Path -LiteralPath $exitPath)) {
    $visualPath = Join-Path $workspace 'story-dialog-visual-inspection.json'
    $visualFailed = (Test-Path -LiteralPath $visualPath) -and
        -not (Get-Content -LiteralPath $visualPath -Raw | ConvertFrom-Json).reviewed
    if (-not $Retry -or ((Test-Path -LiteralPath $exitPath) -and
        (Get-Content -LiteralPath $exitPath -Raw | ConvertFrom-Json).exit_code -eq 0 -and -not $visualFailed)) {
        throw 'Use a fresh validation attempt, or retry an unsuccessful attempt.'
    }
    $attempt = 1
    while (Test-Path -LiteralPath (Join-Path $workspace ('story-dialog-previous-' + $attempt))) { $attempt++ }
    $prior = Join-Path $workspace ('story-dialog-previous-' + $attempt)
    New-Item -ItemType Directory -Path $prior -ErrorAction Stop | Out-Null
    foreach ($path in @($log, $exitPath, $visualPath,
        (Join-Path $workspace 'story-dialog-first.png'), (Join-Path $workspace 'story-dialog-options.png'),
        (Join-Path $workspace 'story-dialog-before-click.png'))) {
        if (Test-Path -LiteralPath $path) { Move-Item -LiteralPath $path -Destination $prior }
    }
}
$previous = $env:ZJCS_VALIDATION_DIR
$process = $null
try {
    $env:ZJCS_VALIDATION_DIR = $workspace
    $process = Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
        '-muteAudio','-force-d3d11','-job-worker-count','2','-gc-helper-count','2',
        '-screen-width','608','-screen-height','1080','-projectPath',('"' + $project + '"'),
        '-executeMethod','HomeStoryDialogValidation.Run','-logFile',('"' + $log + '"'))
    $process.PriorityClass = 'BelowNormal'
    Write-Output "Current story-dialog validation PID=$($process.Id): $workspace"
    $deadline = [DateTime]::UtcNow.AddHours(2)
    while (-not $process.WaitForExit(10000)) {
        if ([DateTime]::UtcNow -gt $deadline -or (Get-CimInstance Win32_OperatingSystem).FreeVirtualMemory -lt 2MB -or
            ((Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors|Assembly has duplicate references' -Quiet))) {
            throw "Story-dialog validation stopped after timeout, low memory or compilation failure: $log"
        }
    }
    @{ exit_code = $process.ExitCode; project = $project } | ConvertTo-Json |
        Set-Content -LiteralPath $exitPath -Encoding utf8
    if ($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch 'HOME_STORY_DIALOG_PASSED' -Quiet) -or
        -not (Select-String -LiteralPath $log -SimpleMatch 'HOME_STORY_GRAPH_PASSED' -Quiet)) {
        throw "Furniture-story native Play Mode validation failed: $log"
    }
    Write-Output 'Current story-dialog native Play Mode validation passed.'
}
finally {
    if ($process -and -not $process.HasExited) { $process.Kill(); $process.WaitForExit() }
    $env:ZJCS_VALIDATION_DIR = $previous
}
