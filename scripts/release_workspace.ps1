# Dot-source after validation_workspace.ps1. Caller holds windows-release.lock.
function Assert-ZjcsReleaseIdle([string]$Path) {
    $normalized = [IO.Path]::GetFullPath($Path).Replace('\','/')
    $users = @(Get-CimInstance Win32_Process -ErrorAction Stop | Where-Object {
        $_.ProcessId -ne $PID -and $_.CommandLine -and
        $_.CommandLine.Replace('\','/').IndexOf($normalized, [StringComparison]::OrdinalIgnoreCase) -ge 0
    })
    if ($users.Count) { throw "Release workspace is in use: $Path ($($users.ProcessId -join ', '))" }
}

function Get-ZjcsReleaseWorkspace([switch]$SourceSnapshot) {
    $repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
    $output = Join-Path $repository 'output'
    $root = Join-Path $output 'release'
    $mode = if ($SourceSnapshot) { 'snapshot' } else { 'checkout' }
    $workspace = Join-Path $root $mode
    # Check ancestors before creating anything through them.
    foreach ($path in @($output, $root, $workspace)) {
        if ((Test-Path -LiteralPath $path) -and
            ((Get-Item -LiteralPath $path -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "Release path must not be linked: $path"
        }
    }
    New-Item -ItemType Directory -Path $root -Force | Out-Null
    $pointer = Join-Path $output $(if ($SourceSnapshot) { 'windows-release-snapshot.json' } else { 'windows-release.json' })
    if (-not (Test-Path -LiteralPath $workspace)) {
        # Move the previously selected cache once, retaining Library and Player.
        if (Test-Path -LiteralPath $pointer) {
            $candidate = [IO.Path]::GetFullPath((Get-Content -LiteralPath $pointer -Raw | ConvertFrom-Json).workspace)
            if ($candidate -ne $workspace) {
                $legacyRoot = [IO.Path]::GetFullPath((Get-ZjcsValidationRoot)).TrimEnd('\','/')
                if ([IO.Path]::GetDirectoryName($candidate) -ne $legacyRoot -or
                    [IO.Path]::GetFileName($candidate) -notmatch '^windows-release-[a-f0-9]{32}$') {
                    throw 'Invalid legacy release workspace pointer'
                }
                if (Test-Path -LiteralPath $candidate) {
                    if ((Get-Item -LiteralPath $legacyRoot -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
                        throw 'Legacy validation root must not be linked'
                    }
                    Assert-ZjcsValidationTree $candidate
                    $marker = Get-Content -LiteralPath (Join-Path $candidate '.zjcs-validation.json') -Raw | ConvertFrom-Json
                    if ($marker.format -ne 1 -or $marker.repository -ne $repository) { throw 'Legacy release workspace belongs to another repository' }
                    $byteMarker = Join-Path $candidate $(if ($SourceSnapshot) { 'committed-source-snapshot.json' } else { 'byte-preserved-checkout.json' })
                    if (-not (Test-Path -LiteralPath $byteMarker)) { throw 'Legacy release cache has no verified source identity' }
                    $byteState = Get-Content -LiteralPath $byteMarker -Raw | ConvertFrom-Json
                    if ($SourceSnapshot -and ($byteState.format -ne 1 -or $byteState.repository -ne $repository)) {
                        throw 'Legacy source snapshot belongs to another repository'
                    }
                    if (-not $SourceSnapshot -and $byteState.format -ne 2) {
                        throw 'Legacy release checkout does not preserve source bytes'
                    }
                    Assert-ZjcsReleaseIdle $candidate
                    if ($marker.ownerPid -gt 0 -and $marker.ownerPid -ne $PID -and (Get-Process -Id $marker.ownerPid -ErrorAction SilentlyContinue)) {
                        throw 'Another live session owns the legacy release workspace'
                    }
                    # Both absolute endpoints are validated above; never merge into an existing target.
                    # Write identity first so an interrupted move can be resumed at the fixed path.
                    $marker | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $candidate '.zjcs-release.json') -Encoding utf8
                    Move-Item -LiteralPath $candidate -Destination $workspace -ErrorAction Stop
                }
            }
        }
        if (-not (Test-Path -LiteralPath $workspace)) {
            New-Item -ItemType Directory -Path $workspace | Out-Null
        }
    }
    $markerPath = Join-Path $workspace '.zjcs-release.json'
    if (-not (Test-Path -LiteralPath $markerPath)) {
        if (@(Get-ChildItem -LiteralPath $workspace -Force).Count) { throw 'Refusing to adopt an unowned release directory' }
        @{format=1; repository=$repository; mode=$mode} | ConvertTo-Json |
            Set-Content -LiteralPath $markerPath -Encoding utf8
    }
    $state = Get-Content -LiteralPath $markerPath -Raw | ConvertFrom-Json
    if ($state.format -ne 1 -or $state.repository -ne $repository) { throw 'Release workspace belongs to another repository' }
    Assert-ZjcsReleaseIdle $workspace
    if (-not $SourceSnapshot -and (Test-Path -LiteralPath (Join-Path $workspace 'source/.git'))) {
        # A move changes the worktree's absolute Git backlink. Also repairs interrupted migration.
        Invoke-ReleaseGit -GitArguments @('-C',$repository,'worktree','repair',(Join-Path $workspace 'source')) | Out-Null
    }
    @{workspace=$workspace} | ConvertTo-Json | Set-Content -LiteralPath $pointer -Encoding utf8
    return $workspace
}
