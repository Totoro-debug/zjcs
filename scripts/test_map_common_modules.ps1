param([string]$Workspace, [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe', [string]$SourceRoot, [switch]$Countries, [switch]$Statues, [ValidateSet(0,12,13,14)][int]$Country = 0, [string]$PackageManagerIpcPath)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
if ($SourceRoot) { $repository = [IO.Path]::GetFullPath($SourceRoot) }
if (-not $Workspace) { $Workspace = New-ZjcsValidationWorkspace -Name 'map-common-modules' }
$Workspace = [IO.Path]::GetFullPath($Workspace)
if ([IO.Path]::GetDirectoryName($Workspace) -ne (Get-ZjcsValidationRoot) -or
    -not (Test-Path -LiteralPath (Join-Path $Workspace '.zjcs-validation.json'))) { throw 'Owned validation workspace required.' }
if (Test-Path -LiteralPath (Join-Path $Workspace 'unity.log')) { throw 'Preserve the previous run and use a fresh workspace.' }
$previousWork = $env:ZJCS_VALIDATION_DIR
$previousRoot = $env:ZJCS_REPOSITORY_ROOT
$process = $null
try {
    $env:ZJCS_VALIDATION_DIR = $Workspace
    $env:ZJCS_REPOSITORY_ROOT = $repository
    $editorArguments = @(
        '-batchmode', '-muteAudio', '-force-d3d11', '-job-worker-count', '2', '-gc-helper-count', '2',
        '-screen-width', '540', '-screen-height', '960',
        '-projectPath', ('"' + (Join-Path $repository 'unity') + '"'),
        '-executeMethod', 'Zjcs.Editor.MainlineMapModuleValidation.RunLoadedProbe',
        '-verify-mainline-modules', ('"' + $Workspace + '"'),
        $(if ($Countries) { '-verify-map-gathering-countries' } elseif ($Statues) { '-verify-map-statues-only' } else { '-verify-map-common-modules' }),
        "-verify-map-gathering-country-$Country",
        '-logFile', ('"' + (Join-Path $Workspace 'unity.log') + '"'))
    if ($PackageManagerIpcPath) { $editorArguments += @('-upmIpcPath', $PackageManagerIpcPath) }
    $process = Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList $editorArguments
    $process.PriorityClass = 'BelowNormal'
    $deadline = [DateTime]::UtcNow.AddMinutes($(if ($Countries) { 30 } else { 20 }))
    while (-not $process.WaitForExit(1000)) {
        if ([DateTime]::UtcNow -gt $deadline) { throw 'Common map module validation timed out.' }
    }
    $process.WaitForExit()
    if ($process.ExitCode -ne 0 -or (Test-Path -LiteralPath (Join-Path $Workspace 'failed.txt')) -or
        -not (Test-Path -LiteralPath (Join-Path $Workspace 'passed.txt'))) {
        if (Test-Path -LiteralPath (Join-Path $Workspace 'failed.txt')) { Get-Content -LiteralPath (Join-Path $Workspace 'failed.txt') }
        throw "Common map module validation failed: $Workspace"
    }
    $screens = if ($Countries) {
        $(if ($Country) { @($Country) } else { @(12,13,14) }) | ForEach-Object { "map-$_-country-material-award"; "map-$_-country-material-refreshed"; "map-$_-country-material-second" }
    }
    elseif ($Statues) { @('map-11-hero-touch', 'map-11-hero-first-reward', 'map-11-hero-daily', 'map-11-hero-daily-reward') }
    else { @('map-10-hud', 'map-11-goddess', 'map-11-hero-first-reward',
        'map-11-stamina-gold-award', 'map-11-explore-confirm-first', 'map-11-region-fog-cold',
        'map-10-gathering-award', 'map-10-gathering-cold', 'map-11-gathering-award', 'map-11-common-switch',
        'map-11-public-wheat-award', 'map-11-public-wheat-second', 'map-11-public-material-award', 'map-11-public-material-second') }
    foreach ($name in $screens) {
        if (-not (Test-Path -LiteralPath (Join-Path $Workspace ($name + '.png')))) { throw "Missing rendered flow: $name" }
    }
    Write-Output "Common map modules passed: $Workspace"
}
finally {
    if ($process -and -not $process.HasExited) { $process.Kill(); $process.WaitForExit() }
    $env:ZJCS_VALIDATION_DIR = $previousWork
    $env:ZJCS_REPOSITORY_ROOT = $previousRoot
}
