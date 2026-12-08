param([string]$Editor='D:/Tool/Unity/Editor/Unity.exe')
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
. (Join-Path $PSScriptRoot 'assert_unity_shader_log.ps1')
$work=New-ZjcsValidationWorkspace -Name 'native-resource-workspace'
$build=Join-Path $work 'release'
$project=Join-Path $build 'source/unity'
foreach ($folder in @('Assets/Editor','Packages','ProjectSettings')) {
    [void](New-Item -ItemType Directory -Path (Join-Path $project $folder) -Force)
}
@{format=1;repository=$repository;mode='snapshot'} | ConvertTo-Json |
    Set-Content -LiteralPath (Join-Path $build '.zjcs-release.json') -Encoding utf8
@{format=1;commit=('a'*40)} | ConvertTo-Json -Compress |
    Set-Content -LiteralPath (Join-Path $build 'committed-source-snapshot.json') -Encoding utf8
Copy-Item -LiteralPath (Join-Path $repository 'unity/ProjectSettings/ProjectVersion.txt') -Destination (Join-Path $project 'ProjectSettings/ProjectVersion.txt')
foreach ($name in @('NativeResourcePackScope.cs','NativeResourcePackManifest.cs')) {
    Copy-Item -LiteralPath (Join-Path $repository ('unity/Assets/Game/Runtime/Offline/NativeResourcePacks/'+$name)) -Destination (Join-Path $project ('Assets/'+$name))
}
Copy-Item -LiteralPath (Join-Path $repository 'unity/Assets/Game/Editor/NativeResourcePacks/NativeResourcePackBuild.cs') -Destination (Join-Path $project 'Assets/Editor/NativeResourcePackBuild.cs')
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/native_resource_workspace_probe.cs') -Destination (Join-Path $project 'Assets/Editor/NativeResourceWorkspaceProbe.cs')
@{dependencies=@{'com.unity.modules.jsonserialize'='1.0.0';'com.unity.modules.assetbundle'='1.0.0'}} |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $project 'Packages/manifest.json') -Encoding utf8
$prior=[Environment]::GetEnvironmentVariable('ZJCS_BUILD_WORKSPACE')
try {
    $env:ZJCS_BUILD_WORKSPACE=$build
    $log=Join-Path $work 'unity.log'
    $launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @(
        '-batchmode','-nographics','-quit','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','NativeResourceWorkspaceProbe.Run','-logFile',('"'+$log+'"'))
    Write-Output ('Native resource workspace probe: '+$work)
    $state=Wait-UnityOnIsolatedDesktop $launch $log -TimeoutMinutes 5
    Assert-UnityShaderLog -Path $log
    if ($state.ExitCode -ne 0 -or (Get-Content -LiteralPath (Join-Path $work 'probe-checks.txt') -Raw) -ne '8') {
        throw ('Native resource workspace probe failed: '+$log)
    }
    Write-Output ('NATIVE_RESOURCE_WORKSPACE_PROBE_PASSED: '+$work)
} finally { [Environment]::SetEnvironmentVariable('ZJCS_BUILD_WORKSPACE',$prior) }
