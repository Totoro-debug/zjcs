param(
    [Parameter(Mandatory,ParameterSetName='Play')][string]$Project,
    [Parameter(Mandatory,ParameterSetName='Player')][string]$Player,
    [Parameter(Mandatory)][string]$Workspace,
    [Parameter(Mandatory)][ValidateCount(1,2)][string[]]$Cases,
    [switch]$Frozen
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$workspacePath = (Get-Item -LiteralPath $Workspace).FullName.TrimEnd('\','/')
if ([IO.Path]::GetDirectoryName($workspacePath) -ne (Get-ZjcsValidationRoot).TrimEnd('\','/')) {
    throw 'Use a marked validation session.'
}
if ($PSCmdlet.ParameterSetName -eq 'Play') {
    $projectPath = (Get-Item -LiteralPath $Project).FullName
    $targetPath = $projectPath
} else { $targetPath = (Get-Item -LiteralPath $Player).FullName }
if (-not $targetPath.StartsWith($workspacePath+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)) {
    throw 'Use the isolated Unity project or Player inside this session.'
}
$marker = Get-Content -LiteralPath (Join-Path $workspacePath '.zjcs-validation.json') -Raw | ConvertFrom-Json
if ($marker.format -ne 1 -or $marker.repository -ne $repository) { throw 'Wrong validation workspace repository.' }
foreach ($caseName in $Cases) {
    if ($caseName -notmatch '^(10512|10560|10562)/(damage|shield|dodge|blinding|immunity)$') {
        throw "Invalid hit passive case: $caseName"
    }
}
if ($Frozen -and @($Cases | Where-Object { $_ -notin @('10560/damage','10560/shield') }).Count) {
    throw 'The original freeze branch belongs to meaningful water-passive hits.'
}
$memory = Get-CimInstance Win32_OperatingSystem
if ($memory.FreePhysicalMemory -lt 4194304 -or $memory.FreeVirtualMemory -lt 8388608) {
    throw 'Available memory is too low to start isolated skill validation.'
}
$run = Join-Path $workspacePath ('b'+[guid]::NewGuid().ToString('N').Substring(0,8))
New-Item -ItemType Directory -Path $run | Out-Null
$settings = @{
    ZJCS_REPOSITORY_ROOT = $repository; ZJCS_VALIDATION_DIR = $run
    ZJCS_SKILLS_AUTORUN = $(if ($PSCmdlet.ParameterSetName -eq 'Play') { '1' } else { $null })
    ZJCS_SKILLS_PASSIVE_FLOW = $(if ($PSCmdlet.ParameterSetName -eq 'Play') { '1' } else { $null })
    ZJCS_SKILLS_VALIDATE_SUMMON_ONLY = $(if ($PSCmdlet.ParameterSetName -eq 'Player') { '1' } else { $null })
    ZJCS_GRAPH_CAPABILITY_ACCEPTANCE = '10600'; ZJCS_BATTLE_INPUT_AUTOMATION = '1'
    ZJCS_FIRST_PROMOTION_SKILL = '10000'; ZJCS_DIRECTIONAL_SKILL_FACING = 'right'
    ZJCS_HIT_PASSIVE_BATCH = '1'; ZJCS_HIT_PASSIVE_CASES = ($Cases -join ',')
    ZJCS_HIT_PASSIVE_ITEM = '10512'; ZJCS_HIT_PASSIVE_MODE = 'damage'
    ZJCS_HIT_PASSIVE_FREEZE_ACCEPTANCE = $(if ($Frozen) { '1' } else { $null })
}
$previous = @{}
try {
    foreach ($key in $settings.Keys) {
        $previous[$key] = [Environment]::GetEnvironmentVariable($key,'Process')
        [Environment]::SetEnvironmentVariable($key,$settings[$key],'Process')
    }
    if ($PSCmdlet.ParameterSetName -eq 'Play') {
        $executable = (Get-Content -LiteralPath (Join-Path $repository 'unity-tools.json') -Raw | ConvertFrom-Json).editorExecutable
        $arguments = @(
        '-projectPath', ('"'+$projectPath+'"'), '-muteAudio', '-job-worker-count','2', '-gc-helper-count','2',
        '-logFile', ('"'+(Join-Path $run 'player.log')+'"'))
    } else {
        $executable = $targetPath
        $arguments = @('-muteAudio','-screen-fullscreen','0','-screen-width','675','-screen-height','1463',
            '-job-worker-count','2','-gc-helper-count','2','-logFile',('"'+(Join-Path $run 'player.log')+'"'),
            '--zjcs-validate-skills',('"'+$run+'"'))
    }
    $process = Start-UnityOnInternalDisplay -Editor $executable -ArgumentList $arguments
    $process.PriorityClass = 'BelowNormal'
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while (-not $process.WaitForExit(30000)) {
        if ($timer.Elapsed.TotalMinutes -gt 40) {
            Stop-Process -Id $process.Id
            throw "Hit passive batch timed out: $run"
        }
        Write-Output "Hit passive batch remains active: $run"
    }
    $process.Refresh()
    $result = Get-Content -LiteralPath (Join-Path $run 'result.json') -Raw | ConvertFrom-Json
    if ($process.ExitCode -ne 0 -or -not $result.passed) { throw "Hit passive batch $($PSCmdlet.ParameterSetName) failed: $run" }
    foreach ($caseName in $Cases) {
            $parts = $caseName.Split('/')
            $item = [int]$parts[0]; $mode = $parts[1]
            $case = Join-Path $run "$item-$mode"
            $caseResult = Get-Content -LiteralPath (Join-Path $case 'result.json') -Raw | ConvertFrom-Json
            if (-not $caseResult.passed) { throw "Hit passive case failed: $case" }
            $active = if ($mode -eq 'immunity') { if ($item -eq 10562) { 10011 } else { 10035 } }
                elseif ($item -eq 10562) { 10008 } else { 10000 }
            foreach ($phase in 1..4) {
                if (-not (Test-Path -LiteralPath (Join-Path $case "first-promotion-$active-phase-$phase.png"))) {
                    throw "Source action frame missing: $case phase $phase"
                }
            }
            if ($mode -in @('damage','shield') -and -not (Test-Path -LiteralPath (Join-Path $case 'hit-passive-native.png'))) {
                throw "Native passive frame missing: $case"
            }
            if (-not (Select-String -LiteralPath (Join-Path $run 'player.log') -SimpleMatch "[Hit passive] Original child dispatch and checkpoint passed: $item/$mode")) {
                throw "Native passive assertion missing: $case"
            }
            if ($Frozen -and (-not (Test-Path -LiteralPath (Join-Path $run "hit-passive-freeze-$mode.json")) -or
                -not (Select-String -LiteralPath (Join-Path $run 'player.log') -SimpleMatch "[Hit passive freeze] Original 30% application, inherited source, one-round status and native graph passed: 10560/$mode"))) {
                throw "Original freeze application or native graph was not verified: $case"
            }
    }
    Write-Output "Hit passive $($PSCmdlet.ParameterSetName) cases passed: $run"
}
finally {
    foreach ($key in $settings.Keys) { [Environment]::SetEnvironmentVariable($key,$previous[$key],'Process') }
}
