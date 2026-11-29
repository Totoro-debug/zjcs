param(
    [Parameter(Mandatory,ParameterSetName='Play')][string]$Project,
    [Parameter(Mandatory,ParameterSetName='Player')][string]$Player,
    [Parameter(Mandatory)][string]$Workspace,
    [switch]$BreakShield
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$workspacePath = (Get-Item -LiteralPath $Workspace).FullName.TrimEnd('\','/')
if ([IO.Path]::GetDirectoryName($workspacePath) -ne (Get-ZjcsValidationRoot).TrimEnd('\','/')) {
    throw 'Use a marked validation session.'
}
if($PSCmdlet.ParameterSetName -eq 'Play'){
    $projectPath=(Get-Item -LiteralPath $Project).FullName
    if(-not $projectPath.StartsWith($workspacePath+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)){throw 'Use the isolated Unity project.'}
    $executable=(Get-Content -LiteralPath (Join-Path $repository 'unity-tools.json') -Raw|ConvertFrom-Json).editorExecutable
}else{$executable=(Get-Item -LiteralPath $Player).FullName}
$marker = Get-Content -LiteralPath (Join-Path $workspacePath '.zjcs-validation.json') -Raw | ConvertFrom-Json
if ($marker.format -ne 1 -or $marker.repository -ne $repository) { throw 'Wrong validation workspace repository.' }
$memory = Get-CimInstance Win32_OperatingSystem
if ($memory.FreePhysicalMemory -lt 4194304 -or $memory.FreeVirtualMemory -lt 8388608) {
    throw 'Available memory is too low to start isolated skill validation.'
}
$run = Join-Path $workspacePath ('w'+[guid]::NewGuid().ToString('N').Substring(0,8))
New-Item -ItemType Directory -Path $run | Out-Null
$settings = @{
    ZJCS_REPOSITORY_ROOT = $repository; ZJCS_VALIDATION_DIR = $run
    ZJCS_SKILLS_AUTORUN = $(if($PSCmdlet.ParameterSetName -eq 'Play'){'1'}else{$null})
    ZJCS_SKILLS_PASSIVE_FLOW = $(if($PSCmdlet.ParameterSetName -eq 'Play'){'1'}else{$null})
    ZJCS_SKILLS_VALIDATE_SUMMON_ONLY = $(if($PSCmdlet.ParameterSetName -eq 'Player'){'1'}else{$null})
    ZJCS_GRAPH_CAPABILITY_ACCEPTANCE = '10600'; ZJCS_BATTLE_INPUT_AUTOMATION = '1'
    ZJCS_WIND_SHIELD_START = '1'; ZJCS_FIRST_PROMOTION_SKILL = '10008'
    ZJCS_WIND_SHIELD_BREAK = $(if($BreakShield){'1'}else{$null})
    ZJCS_DIRECTIONAL_SKILL_FACING = 'right'; ZJCS_HIT_PASSIVE_ITEM = $null
}
$previous = @{}
try {
    foreach ($key in $settings.Keys) {
        $previous[$key] = [Environment]::GetEnvironmentVariable($key,'Process')
        [Environment]::SetEnvironmentVariable($key,$settings[$key],'Process')
    }
    $arguments=@('-muteAudio','-logFile',('"'+(Join-Path $run 'player.log')+'"'))
    if($PSCmdlet.ParameterSetName -eq 'Play'){$arguments+=@('-projectPath',('"'+$projectPath+'"'),'-job-worker-count','2','-gc-helper-count','2')}
    else{$arguments+=@('-screen-fullscreen','0','-screen-width','675','-screen-height','1463','--zjcs-validate-skills',('"'+$run+'"'))}
    $process = Start-UnityOnInternalDisplay -Editor $executable -ArgumentList $arguments
    $process.PriorityClass = 'BelowNormal'
    $process.WaitForExit()
    $result = Get-Content -LiteralPath (Join-Path $run 'result.json') -Raw | ConvertFrom-Json
    if ($process.ExitCode -ne 0 -or -not $result.passed) { throw "Wind shield Play Mode failed: $run" }
    if (-not (Test-Path -LiteralPath (Join-Path $run 'wind-shield-start-native.png')) -or
        -not (Select-String -LiteralPath (Join-Path $run 'player.log') -SimpleMatch '[Wind shield] Native view and finished battle passed.')) {
        throw "Wind shield view evidence is missing: $run"
    }
    if($BreakShield){
        foreach($name in @('wind-shield-break.json','wind-shield-burst-phase-1.png','wind-shield-burst-phase-2.png','wind-shield-burst-phase-3.png','wind-shield-burst-phase-4.png')){
            if(-not(Test-Path -LiteralPath (Join-Path $run $name))){throw "Original wind shield burst evidence missing: $name ($run)"}
        }
        if(-not(Select-String -LiteralPath (Join-Path $run 'player.log') -SimpleMatch '[Wind shield break] Native shield End, burst source, four phases and finished battle passed.')){throw "Original native burst did not verify: $run"}
    }
    Write-Output "Wind shield $($PSCmdlet.ParameterSetName) passed: $run"
}
finally {
    foreach ($key in $settings.Keys) { [Environment]::SetEnvironmentVariable($key,$previous[$key],'Process') }
}
