$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')

# Run on the normal user desktop. Exercise the actual Win32 gate, without
# starting Unity, creating windows, changing focus, or touching game saves.
function Assert-DesktopRejected([scriptblock]$Action) {
    try { & $Action }
    catch {
        if ($_.Exception.ToString().Contains('Automatic Unity validation is paused: a dedicated non-input desktop is required.')) { return }
        throw
    }
    throw 'Expected automatic validation to be rejected on the input desktop.'
}

Assert-DesktopRejected { [Zjcs.UnityDisplay]::AssertNonInputDesktop() }

# Prove that both import and visual launch stop before discovery/launch work.
function Get-UnitySourceAssemblyArguments { throw 'Launch gate ran too late: assembly preparation reached.' }
function Enter-UnityProjectLaunch { throw 'Launch gate ran too late: project discovery reached.' }
foreach ($arguments in @(@('-batchmode', '-nographics', '-quit'), @('-force-d3d11'))) {
    Assert-DesktopRejected {
        Start-UnityOnInternalDisplay -Editor 'Z:/must-not-launch/Unity.exe' -ArgumentList $arguments
    }
}

# Direct watcher invocations must also reject the input desktop before any
# window enumeration, restoration, display discovery, or mutex acquisition.
Assert-DesktopRejected { & (Join-Path $PSScriptRoot 'unity_internal_display.ps1') -WatchProcessId $PID }
Assert-DesktopRejected { & (Join-Path $PSScriptRoot 'unity_internal_display.ps1') -WatchProjectRoot $PSScriptRoot }
Write-Output 'UNITY_BACKGROUND_LAUNCH_GATE_PASSED (no Unity process launched)'
