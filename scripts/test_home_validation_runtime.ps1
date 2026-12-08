[CmdletBinding()]
param([string]$Editor='D:/Tool/Unity/Editor/Unity.exe')
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$workspace=New-ZjcsValidationWorkspace -Name 'home-runner-probe'
$project=Join-Path $workspace 'unity'
foreach ($folder in @('Assets/Editor','Packages','ProjectSettings')) {
    [void](New-Item -ItemType Directory -Path (Join-Path $project $folder) -Force)
}
Copy-Item -LiteralPath (Join-Path $repository 'unity/ProjectSettings/ProjectVersion.txt') -Destination (Join-Path $project 'ProjectSettings/ProjectVersion.txt')
foreach ($name in @('HomeValidationRuntime.cs','HomeValidationWorkspace.cs')) {
    Copy-Item -LiteralPath (Join-Path $repository ('unity/Assets/Game/Validation/HomeCommon/'+$name)) -Destination (Join-Path $project ('Assets/'+$name))
}
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_validation_runtime_probe.cs') -Destination (Join-Path $project 'Assets/Editor/HomeValidationRuntimeProbe.cs')
@{dependencies=@{'com.unity.modules.audio'='1.0.0';'com.unity.modules.jsonserialize'='1.0.0';'com.unity.modules.screencapture'='1.0.0';'com.unity.modules.imageconversion'='1.0.0'}} |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $project 'Packages/manifest.json') -Encoding utf8
$names=@('ZJCS_VALIDATION_DIR','ZJCS_HOME_RUNNER_PROBE','ZJCS_BATTLE_INPUT_AUTOMATION')
$prior=@{}
foreach ($name in $names) { $prior[$name]=[Environment]::GetEnvironmentVariable($name) }
try {
    foreach ($case in @('success','nested-failure','logged-error','timeout')) {
        $work=New-ZjcsValidationWorkspace -Name ('home-runner-'+$case)
        $env:ZJCS_VALIDATION_DIR=$work
        $env:ZJCS_HOME_RUNNER_PROBE=$case
        $env:ZJCS_BATTLE_INPUT_AUTOMATION='1'
        $log=Join-Path $work 'runtime.log'
        $launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @(
            '-batchmode','-nographics','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
            '-projectPath',('"'+$project+'"'),'-executeMethod','HomeValidationRuntimeProbe.Run','-logFile',('"'+$log+'"'))
        Write-Output ('Home runner '+$case+': '+$work)
        $state=Wait-UnityOnIsolatedDesktop $launch $log -TimeoutMinutes 5
        $result=Get-Content -LiteralPath (Join-Path $work 'result.json') -Raw | ConvertFrom-Json
        $expected=if ($case -eq 'success') { 0 } else { 1 }
        if ($state.ExitCode -ne $expected -or $result.passed -ne ($case -eq 'success')) { throw ('Incorrect runtime outcome: '+$case) }
        if (($case -in @('success','logged-error')) -and $result.checks -ne 3) { throw ('Nested success path did not finish: '+$case) }
        if (($case -in @('nested-failure','timeout')) -and $result.checks -ne 1) { throw ('Nested failure resumed its parent: '+$case) }
        if ((Get-Content -LiteralPath (Join-Path $work 'cleanup.txt') -Raw).Replace("`r",'') -ne "nested-finally`nouter-finally`ncleanup`n") {
            throw ('Nested scenario did not unwind and clean up in order: '+$case)
        }
        if ($case -eq 'nested-failure' -and $result.error -notlike '*Expected nested scenario failure*') { throw 'Nested error was lost.' }
        if ($case -eq 'timeout' -and $result.error -notlike '*TimeoutException*') { throw 'Timeout was lost.' }
        if ($case -eq 'logged-error' -and $result.error -notlike '*Unexpected Unity errors*') { throw 'Unity error was lost.' }
    }
    Write-Output ('HOME_VALIDATION_RUNTIME_PROBE_PASSED: '+$workspace)
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name,$prior[$name]) }
}
