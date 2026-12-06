param([Parameter(Mandatory)][string]$Workspace)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')

$originalDesktop = [Zjcs.ValidationDesktop]::CurrentName
if ($originalDesktop.StartsWith('Zjcs.Validation.', [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Run the launch-boundary probe from the normal desktop.'
}
& (Join-Path $PSScriptRoot 'test_unity_background_launch.ps1')

$rejected = $false
try { Start-UnityOnIsolatedDesktop -Workspace $PSScriptRoot -Probe | Out-Null }
catch {
    if ($_.Exception.Message -notlike 'Use an owned validation workspace*') { throw }
    $rejected = $true
}
if (-not $rejected) { throw 'An unowned workspace reached isolated process creation.' }

$probe = Start-UnityOnIsolatedDesktop -Workspace $Workspace -Probe
$deadline = [DateTime]::UtcNow.AddSeconds(10)
do {
    $state = $null
    try { $state = [IO.File]::ReadAllText($probe.StatusPath) | ConvertFrom-Json } catch { }
    if ($state -and $state.Phase -eq 'failed') { throw $state.Error }
    if ($state -and $state.Phase -eq 'completed') { break }
    if ([DateTime]::UtcNow -ge $deadline) { throw 'The isolated desktop probe did not complete.' }
    Start-Sleep -Milliseconds 50
} while ($true)
if ($state.WorkerId -ne $probe.WorkerId -or $state.CurrentDesktop -ne $probe.Desktop -or
    $state.CurrentDesktop -eq $state.InputDesktop -or $state.ExitCode -ne 0) {
    throw ('Isolated desktop verification failed: ' + ($state | ConvertTo-Json))
}
if ([Zjcs.ValidationDesktop]::CurrentName -ne $originalDesktop -or
    [Zjcs.ValidationDesktop]::InputName -eq $probe.Desktop) {
    throw 'The probe changed the launching thread or input desktop.'
}
$worker = Get-Process -Id $probe.WorkerId -ErrorAction SilentlyContinue
if ($worker) {
    try {
        if (-not $worker.WaitForExit(5000)) { throw 'The completed probe worker remained running.' }
    } finally { $worker.Dispose() }
}
Write-Output 'UNITY_ISOLATED_DESKTOP_PROBE_PASSED (guarded non-input desktop; no Unity process launched)'
