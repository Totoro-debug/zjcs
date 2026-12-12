param([Parameter(Mandatory)][string]$Workspace, [Parameter(Mandatory)][ValidateSet(10,11)][int]$Map, [switch]$StatuesOnly)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$work = [IO.Path]::GetFullPath($Workspace)
if ([IO.Path]::GetDirectoryName($work) -ne (Get-ZjcsValidationRoot) -or
    -not (Test-Path -LiteralPath (Join-Path $work '.zjcs-validation.json'))) { throw 'Use one owned validation workspace.' }
$marker = Get-Content -LiteralPath (Join-Path $work '.zjcs-validation.json') -Raw | ConvertFrom-Json
if ($marker.repository -ne $repository) { throw 'Wrong validation workspace repository.' }
$project = Join-Path $work 'source/unity'
if ($StatuesOnly -and $Map -ne 11) { throw 'The statue pointer diagnostic uses Map11.' }
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'The selected validation project is already in use.' }
$output = Join-Path $work ('current-shared-interactions-' + $(if ($StatuesOnly) { 'statue' } else { 'map-' + $Map }) + '-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $output | Out-Null
$log = Join-Path $output 'editor.log'
$launch = $null
try {
    $arguments = @(
        '-muteAudio','-force-d3d11','-job-worker-count','2','-gc-helper-count','2',
        '-screen-width','540','-screen-height','960','-projectPath',('"'+$project+'"'),
        '-executeMethod','Zjcs.Editor.MainlineMapModuleValidation.RunLoadedProbe',
        '-verify-mainline-modules',('"'+$output+'"'),'-verify-map-common-modules',('-verify-current-common-map-'+$Map),
        '-logFile',('"'+$log+'"'))
    if ($StatuesOnly) { $arguments += '-verify-current-statue-pointer' }
    $launch = Start-UnityOnIsolatedDesktop -Workspace $work -Editor 'D:/Tool/Unity/Editor/Unity.exe' -ArgumentList $arguments
    Write-Output ('Shared mainline interactions isolated worker '+$launch.WorkerId+' output: '+$output+' status: '+$launch.StatusPath)
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while ($true) {
        try { $state = Get-Content -LiteralPath $launch.StatusPath -Raw | ConvertFrom-Json }
        catch { Start-Sleep -Milliseconds 200; continue }
        if ($state.WorkerId -ne $launch.WorkerId -or $state.CurrentDesktop -ne $launch.Desktop -or
            $state.CurrentDesktop -eq $state.InputDesktop) { throw 'Validation desktop identity changed.' }
        if ($state.Phase -eq 'failed') { throw $state.Error }
        if ($state.Phase -eq 'completed') { break }
        if (-not (Get-Process -Id $launch.WorkerId -ErrorAction SilentlyContinue)) { throw 'Validation worker exited without a result.' }
        $free = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory
        if ($timer.Elapsed.TotalMinutes -gt 20 -or $free -lt 1572864 -or ((Test-Path -LiteralPath $log) -and
            (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors|executeMethod method .* threw exception' -Quiet))) {
            throw ('Shared interactions Editor stopped; free memory KB='+$free+'; output='+$output)
        }
        Start-Sleep -Seconds 5
    }
    if ($state.ExitCode -ne 0 -or (Test-Path -LiteralPath (Join-Path $output 'failed.txt')) -or
        -not (Test-Path -LiteralPath (Join-Path $output 'passed.txt'))) {
        if (Test-Path -LiteralPath (Join-Path $output 'failed.txt')) { Get-Content -LiteralPath (Join-Path $output 'failed.txt') }
        throw ('Shared mainline interactions Editor failed: '+$output)
    }
    $screens = if ($StatuesOnly) { @('map-11-hero-touch','map-11-hero-first-reward','map-11-hero-daily','map-11-hero-daily-reward') } elseif ($Map -eq 10) { @('map-10-hud','map-10-gathering-award','map-10-gathering-cold') } else { @('map-11-hud','map-11-goddess','map-11-hero-first-reward',
        'map-11-stamina-gold-award','map-11-explore-confirm-first','map-11-region-fog-cold',
        'map-11-gathering-award','map-11-common-switch',
        'map-11-public-wheat-award','map-11-public-wheat-second','map-11-public-material-award','map-11-public-material-second') }
    foreach ($name in $screens) {
        if (-not (Test-Path -LiteralPath (Join-Path $output ($name+'.png')))) { throw ('Missing rendered flow: '+$name) }
    }
    Write-Output ('Shared mainline interactions Editor passed: '+$output)
}
finally {
    if ($launch) {
        $worker = Get-CimInstance Win32_Process -Filter "ProcessId=$($launch.WorkerId)" -ErrorAction SilentlyContinue
        $config = $launch.StatusPath.Replace('-status.json','.json')
        if ($worker -and $worker.CommandLine -and $worker.CommandLine.Contains($config)) {
            Get-CimInstance Win32_Process -Filter "ParentProcessId=$($launch.WorkerId)" -ErrorAction SilentlyContinue |
                Where-Object { $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($log.Replace('\','/')) } |
                ForEach-Object { Stop-Process -Id $_.ProcessId -ErrorAction SilentlyContinue }
            Stop-Process -Id $launch.WorkerId -ErrorAction SilentlyContinue
        }
    }
}
