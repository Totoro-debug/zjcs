param([Parameter(Mandatory)][string]$Workspace, [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe', [switch]$Retry)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
$workspace = [IO.Path]::GetFullPath($Workspace)
if ([IO.Path]::GetDirectoryName($workspace) -ne (Get-ZjcsValidationRoot) -or
    -not (Test-Path -LiteralPath (Join-Path $workspace '.zjcs-validation.json')) -or
    -not (Test-Path -LiteralPath (Join-Path $workspace 'map15-template-overlay.json'))) {
    throw 'An owned, prepared Map15 validation workspace is required.'
}
$project = (Join-Path $workspace 'source/unity').Replace('\','/')
$log = Join-Path $workspace 'map15-template-unity.log'
if (Test-Path -LiteralPath $log) {
    if (-not $Retry -or (Test-Path -LiteralPath (Join-Path $workspace 'map15-template-passed.txt'))) {
        throw 'Use a fresh validation attempt, or retry an unsuccessful attempt.'
    }
    $attempt = 1
    while (Test-Path -LiteralPath (Join-Path $workspace ('previous-attempt-' + $attempt))) { $attempt++ }
    $prior = Join-Path $workspace ('previous-attempt-' + $attempt)
    New-Item -ItemType Directory -Path $prior -ErrorAction Stop | Out-Null
    foreach ($name in @('map15-template-unity.log', 'map15-template-unity-exit.json')) {
        $path = Join-Path $workspace $name
        if (Test-Path -LiteralPath $path) { Move-Item -LiteralPath $path -Destination $prior }
    }
}
$previous = $env:ZJCS_VALIDATION_DIR
$process = $null
try {
    $env:ZJCS_VALIDATION_DIR = $workspace
    $process = Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
        '-batchmode','-muteAudio','-force-d3d11','-job-worker-count','2','-gc-helper-count','2',
        '-screen-width','540','-screen-height','960','-projectPath',('"' + $project + '"'),
        '-executeMethod','CurrentMap15GroupTemplateValidation.Run',
        '-logFile',('"' + (Join-Path $workspace 'map15-template-unity.log') + '"'))
    $process.PriorityClass = 'BelowNormal'
    Write-Output "Map15 template validation PID=$($process.Id): $workspace"
    $deadline = [DateTime]::UtcNow.AddHours(6)
    while (-not $process.WaitForExit(10000)) {
        if ([DateTime]::UtcNow -gt $deadline -or (Get-CimInstance Win32_OperatingSystem).FreeVirtualMemory -lt 2MB) {
            throw 'Map15 template validation stopped after timeout or low available virtual memory.'
        }
    }
    @{ exit_code = $process.ExitCode; project = $project } | ConvertTo-Json |
        Set-Content -LiteralPath (Join-Path $workspace 'map15-template-unity-exit.json') -Encoding utf8
    if ($process.ExitCode -ne 0 -or -not (Test-Path -LiteralPath (Join-Path $workspace 'map15-template-passed.txt'))) {
        throw "Map15 template Play Mode validation failed: $workspace"
    }
    Write-Output 'Map15 template Play Mode validation passed.'
}
finally {
    if ($process -and -not $process.HasExited) { $process.Kill(); $process.WaitForExit() }
    $env:ZJCS_VALIDATION_DIR = $previous
}
