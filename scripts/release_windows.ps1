<#
.SYNOPSIS
Build a committed version using a persistent workspace under output/release.
.DESCRIPTION
Checkout and -SourceSnapshot retain separate source, Library and Player directories.
-PrepareOnly updates committed inputs without starting Unity. -BuildOnly builds without
copying into the installed game. -CleanBuildCache explicitly requests a cache rebuild.
Legacy GUID caches are migrated when idle. The main Unity project is never modified.
#>
param(
    [string]$Commit = 'HEAD',
    [switch]$PrepareOnly,
    [switch]$BuildOnly,
    [switch]$SourceSnapshot,
    [switch]$CleanBuildCache
)
$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'release_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
. (Join-Path $PSScriptRoot 'assert_unity_shader_log.ps1')
function Invoke-ReleaseGit([string[]]$GitArguments) {
    # Runtime source manifests hash the original bytes.  A Windows user's
    # core.autocrlf setting must not rewrite checked-out build inputs.
    $result = & git -c core.autocrlf=false -c core.eol=lf @GitArguments
    if ($LASTEXITCODE -ne 0) { throw "Release Git failed: $($GitArguments -join ' ')" }
    return $result
}
# An OS file lock is released on process exit, including interrupted builds.
$output = Join-Path $repository 'output'
if ((Test-Path -LiteralPath $output) -and
    ((Get-Item -LiteralPath $output -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'Release output root must not be linked'
}
New-Item -ItemType Directory -Path $output -Force | Out-Null
$lock = [IO.File]::Open((Join-Path $output 'windows-release.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
$workspaceLease = $null
$environmentNames = @('ZJCS_VALIDATION_DIR','ZJCS_REPOSITORY_ROOT','ZJCS_WINDOWS_RELEASE_EXE','ZJCS_CLEAN_BUILD_CACHE','ZJCS_BUILD_WORKSPACE')
$previousEnvironment = @{}
foreach ($name in $environmentNames) { $previousEnvironment[$name] = [Environment]::GetEnvironmentVariable($name) }
try {
    $timer = [Diagnostics.Stopwatch]::StartNew()
    $target = Invoke-ReleaseGit -GitArguments @('-C', $repository, 'rev-parse', '--verify', ($Commit+'^{commit}'))
    $workspace = Get-ZjcsReleaseWorkspace -SourceSnapshot:$SourceSnapshot
    # A reused cache belongs to the current build while its process is alive.
    # Keep its marker readable, but prevent deletion during import and delivery.
    $workspaceMarker = Join-Path $workspace '.zjcs-release.json'
    $workspaceState = Get-Content -LiteralPath $workspaceMarker -Raw | ConvertFrom-Json
    $workspaceState | Add-Member -NotePropertyName ownerPid -NotePropertyValue $PID -Force
    $workspaceState | ConvertTo-Json | Set-Content -LiteralPath $workspaceMarker -Encoding utf8
    $workspaceLease = [IO.File]::Open($workspaceMarker, 'Open', 'Read', 'Read')
    $source = Join-Path $workspace 'source'
    $project = Join-Path $source 'unity'
    $normalizedProject = $project.Replace('\','/')
    $users = @(Get-CimInstance Win32_Process | Where-Object {
        $_.Name -eq 'Unity.exe' -and $_.CommandLine -and
        $_.CommandLine.Replace('\','/').Contains($normalizedProject)
    })
    if ($users.Count) { throw 'The release Unity project is already in use; wait for that build to exit.' }
    if ($SourceSnapshot) {
        & python -B (Join-Path $PSScriptRoot 'committed_unity_snapshot.py') --repository $repository --workspace $workspace --commit $target
        if ($LASTEXITCODE -ne 0) { throw 'Committed Unity source snapshot failed' }
    } else {
    if (-not (Test-Path -LiteralPath (Join-Path $source '.git'))) {
        Invoke-ReleaseGit -GitArguments @('-C',$repository,'worktree','add','--detach','--no-checkout',$source,$target)
        Invoke-ReleaseGit -GitArguments @('-C',$source,'sparse-checkout','set','unity','assets/reference')
        Invoke-ReleaseGit -GitArguments @('-C',$source,'checkout','--detach',$target)
    }
    # Restore only tracked build-mutated files. Do not rewrite unchanged sources or copy Library.
    $dirty = @(Invoke-ReleaseGit -GitArguments @('-C',$source,'diff','--name-only','HEAD'))
    foreach ($path in $dirty) { Invoke-ReleaseGit -GitArguments @('-C',$source,'restore','--source=HEAD','--staged','--worktree','--',$path) }
    $untracked = @(Invoke-ReleaseGit -GitArguments @('-C',$source,'ls-files','--others','--exclude-standard','--','unity/Assets','unity/Packages','unity/ProjectSettings'))
    if ($untracked.Count) { throw "Unexpected untracked release inputs: $($untracked -join ', ')" }
    Invoke-ReleaseGit -GitArguments @('-C',$source,'checkout','--detach',$target)
    }
    # Restore text encodings only to exact provenance hashes, including .meta.
    & python -B (Join-Path $PSScriptRoot 'release_source_bytes.py') --source $source
    if ($LASTEXITCODE -ne 0) { throw 'Release source byte verification failed' }
    @{format=2} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $workspace 'byte-preserved-checkout.json') -Encoding utf8
    Write-Output "Release source: $target; persistent cache: $workspace"
    $syncSeconds = $timer.Elapsed.TotalSeconds
    if ($PrepareOnly) { return }
    if (-not (Select-String -LiteralPath (Join-Path $project 'Assets/Game/Editor/ProjectTools.cs') -SimpleMatch 'ZJCS_WINDOWS_RELEASE_EXE')) {
        throw 'This commit predates the staged release builder; refusing to build directly into the live game.'
    }
    $config = Get-Content -LiteralPath (Join-Path $repository 'unity-tools.json') -Raw | ConvertFrom-Json
    $editor = $config.editorExecutable
    if (-not [IO.Path]::IsPathRooted($editor)) { $editor = Join-Path $repository $editor }
    $env:ZJCS_VALIDATION_DIR = $workspace
    $env:ZJCS_BUILD_WORKSPACE = $workspace
    $env:ZJCS_REPOSITORY_ROOT = $source
    $env:ZJCS_WINDOWS_RELEASE_EXE = Join-Path $workspace 'Player/Zjcs.exe'
    $env:ZJCS_CLEAN_BUILD_CACHE = if ($CleanBuildCache) { '1' } else { $null }
    $launchWorkspace = New-ZjcsValidationWorkspace -Name 'windows-build'
    $log = Join-Path $launchWorkspace 'build.log'
    $launch = Start-UnityOnIsolatedDesktop -Workspace $launchWorkspace -RepositoryRoot $source -Editor $editor -ArgumentList @(
        '-batchmode','-nographics','-quit','-muteAudio','-projectPath',('"'+$project+'"'),
        '-job-worker-count','2','-gc-helper-count','2',
        '-executeMethod','Zjcs.Editor.ProjectTools.BuildWindowsGame','-logFile',('"'+$log+'"'))
    $build = Wait-UnityOnIsolatedDesktop $launch $log -TimeoutMinutes 180
    Assert-UnityShaderLog -Path $log
    if ($build.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch 'Windows game built to')) {
        throw "Release build failed. See $log"
    }
    $buildSeconds = $timer.Elapsed.TotalSeconds - $syncSeconds
    @{commit=$target; builtUtc=[DateTime]::UtcNow.ToString('o'); syncSeconds=$syncSeconds; buildSeconds=$buildSeconds} | ConvertTo-Json |
        Set-Content -LiteralPath (Join-Path $workspace 'build.json') -Encoding utf8
    if ($BuildOnly) { return }
    if (@(Get-Process Zjcs -ErrorAction SilentlyContinue).Count) { throw 'Close the running game before publishing. The built Player and cache are retained.' }
    & python -B (Join-Path $PSScriptRoot 'publish_windows.py') --source (Join-Path $workspace 'Player') --destination 'D:/Desktop/ZjcsGame'
    if ($LASTEXITCODE -ne 0) { throw 'Windows publication failed' }
    Write-Output ('Sync {0:N1}s; build {1:N1}s; publish {2:N1}s' -f $syncSeconds,$buildSeconds,($timer.Elapsed.TotalSeconds-$syncSeconds-$buildSeconds))
    Write-Output "Published $target to D:/Desktop/ZjcsGame/Zjcs.exe"
} finally {
    foreach ($name in $environmentNames) { [Environment]::SetEnvironmentVariable($name, $previousEnvironment[$name]) }
    if ($workspaceLease) { $workspaceLease.Dispose() }
    $lock.Dispose()
}
