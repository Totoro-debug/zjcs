param([string]$Workspace)
$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
if (-not $Workspace) { $Workspace = New-ZjcsValidationWorkspace -Name 'opening-shared-runtime' }
$Workspace = [IO.Path]::GetFullPath($Workspace)
if ([IO.Path]::GetDirectoryName($Workspace) -ne (Get-ZjcsValidationRoot) -or
    -not (Test-Path -LiteralPath (Join-Path $Workspace '.zjcs-validation.json'))) {
    throw 'Use one owned validation workspace directly under output/validation.'
}
$project = Join-Path $Workspace 'opening-unity'
$result = Join-Path $Workspace 'opening-shared-result.json'
if (Test-Path -LiteralPath $result) { throw 'Preserve the previous result and use a fresh validation run.' }
$previousWork = $env:ZJCS_VALIDATION_DIR
$previousRoot = $env:ZJCS_REPOSITORY_ROOT
$process = $null
try {
    $env:ZJCS_VALIDATION_DIR = $Workspace
    $env:ZJCS_REPOSITORY_ROOT = $repository
    if (-not (Test-Path -LiteralPath $project)) {
        & python (Join-Path $PSScriptRoot 'prepare_opening_shared_runtime_validation.py') --work $Workspace
        if ($LASTEXITCODE -ne 0) { throw 'Opening validation preparation failed.' }
    }
    $process = Start-UnityOnInternalDisplay -Editor 'D:/Tool/Unity/Editor/Unity.exe' -ArgumentList @(
        '-batchmode', '-muteAudio', '-force-d3d11', '-job-worker-count', '2', '-gc-helper-count', '2',
        '-projectPath', ('"' + $project + '"'), '-executeMethod', 'OpeningSharedRuntimeAcceptance.Run',
        '-logFile', ('"' + (Join-Path $Workspace 'unity-native.log') + '"'))
    $deadline = [DateTime]::UtcNow.AddMinutes(20)
    while (-not $process.WaitForExit(1000)) {
        if ([DateTime]::UtcNow -gt $deadline) { throw 'Opening native runtime verification timed out.' }
    }
    $process.WaitForExit()
    if (-not (Test-Path -LiteralPath $result)) { throw 'Unity did not write the opening result.' }
    $record = Get-Content -LiteralPath $result -Raw | ConvertFrom-Json
    if ($process.ExitCode -ne 0 -or -not $record.passed) { throw "Opening playback failed: $($record.error)" }
    foreach ($name in @('prepared', 'native-skill', 'native-damage', 'native-movement', 'finished')) {
        if (-not (Test-Path -LiteralPath (Join-Path $Workspace "opening-shared-$name.png"))) {
            throw "Missing actual rendered capture: $name"
        }
    }
    Write-Output "Shared opening runtime passed: $Workspace"
}
finally {
    if ($process -and -not $process.HasExited) { $process.Kill(); $process.WaitForExit() }
    $env:ZJCS_VALIDATION_DIR = $previousWork
    $env:ZJCS_REPOSITORY_ROOT = $previousRoot
}
