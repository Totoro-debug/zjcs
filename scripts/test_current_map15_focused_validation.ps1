param([Parameter(Mandatory)][string]$Workspace, [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe')
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
$workspace = [IO.Path]::GetFullPath($Workspace)
if ([IO.Path]::GetDirectoryName($workspace) -ne (Get-ZjcsValidationRoot) -or
    -not (Test-Path -LiteralPath (Join-Path $workspace '.zjcs-validation.json')) -or
    -not (Test-Path -LiteralPath (Join-Path $workspace 'map15-focused-overlay.json'))) {
    throw 'An owned, prepared focused Map15 workspace is required.'
}
$project = (Join-Path $workspace 'focused-unity').Replace('\','/')
$result = Join-Path $workspace 'focused-result'
$log = Join-Path $result 'unity.log'
if (Test-Path -LiteralPath $log) { throw 'Use a fresh focused validation attempt.' }
$previous = $env:ZJCS_VALIDATION_DIR
$process = $null
try {
    $env:ZJCS_VALIDATION_DIR = $result
    $process = Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
        '-batchmode','-muteAudio','-force-d3d11','-job-worker-count','1','-gc-helper-count','1',
        '-screen-width','540','-screen-height','960','-projectPath',('"' + $project + '"'),
        '-executeMethod','CurrentMap15GroupTemplateValidation.Run', '-logFile',('"' + $log + '"'))
    $process.PriorityClass = 'BelowNormal'
    Write-Output "Focused Map15 validation PID=$($process.Id): $workspace"
    $deadline = [DateTime]::UtcNow.AddMinutes(20)
    while (-not $process.WaitForExit(10000)) { if ([DateTime]::UtcNow -gt $deadline) { throw 'Focused Map15 validation timed out.' } }
    @{ exit_code = $process.ExitCode; project = $project } | ConvertTo-Json |
        Set-Content -LiteralPath (Join-Path $result 'exit.json') -Encoding utf8
    if ($process.ExitCode -ne 0 -or -not (Test-Path -LiteralPath (Join-Path $result 'map15-template-passed.txt'))) {
        throw "Focused Map15 Play Mode validation failed: $result"
    }
    Write-Output 'Focused Map15 template Play Mode validation passed.'
}
finally {
    if ($process -and -not $process.HasExited) { $process.Kill(); $process.WaitForExit() }
    $env:ZJCS_VALIDATION_DIR = $previous
}
