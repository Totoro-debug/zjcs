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
$priorRoot = [Environment]::GetEnvironmentVariable('ZJCS_REPOSITORY_ROOT')
try {
    $env:ZJCS_REPOSITORY_ROOT = 'parent-process-root-must-remain'
    $sourceProbe = Start-UnityOnIsolatedDesktop -Workspace $Workspace -RepositoryRoot $Workspace -Probe
    $sourceState = Wait-UnityOnIsolatedDesktop $sourceProbe (Join-Path $Workspace 'source-probe.log') -TimeoutMinutes 1
    if ($sourceState.ExitCode -ne 0 -or $sourceState.RepositoryRoot -ne [IO.Path]::GetFullPath($Workspace) -or
        $env:ZJCS_REPOSITORY_ROOT -ne 'parent-process-root-must-remain') {
        throw 'The isolated worker did not retain its selected source root independently of the parent environment.'
    }
} finally { [Environment]::SetEnvironmentVariable('ZJCS_REPOSITORY_ROOT', $priorRoot) }
Write-Output 'UNITY_ISOLATED_DESKTOP_PROBE_PASSED (guarded non-input desktop; no Unity process launched)'
