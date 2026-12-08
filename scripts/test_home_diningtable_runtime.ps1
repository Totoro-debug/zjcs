[CmdletBinding(DefaultParameterSetName='Editor')]
param(
    [Parameter(Mandatory,ParameterSetName='Editor')][string]$ProjectPath,
    [Parameter(Mandatory,ParameterSetName='Player')][string]$Player,
    [Parameter(ParameterSetName='Editor')][switch]$ImportOnly,
    [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe',
    [ValidateRange(1,180)][int]$TimeoutMinutes = 30,
    [switch]$KeepOutput
)
$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
. (Join-Path $PSScriptRoot 'assert_unity_shader_log.ps1')
. (Join-Path $PSScriptRoot 'windows_player_snapshot.ps1')
$work = New-ZjcsValidationWorkspace -Name 'diningtable-runtime'
$hashes = @{}
if ($PSCmdlet.ParameterSetName -eq 'Editor') {
    $project = [IO.Path]::GetFullPath($ProjectPath)
    Assert-HomeValidationProject -Repository $repository -Project $project -RequireRuntimeInputs
    if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
        $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
    }).Count) { throw 'Do not stage inputs into a running Unity project.' }
    if (Test-Path -LiteralPath (Join-Path $project 'Assets/Editor/HomeDiningTableValidation')) {
        throw 'Use a source project without the superseded Editor-only dining-table fixture.'
    }
    $paths = @('Assets/Game/Validation/HomeDiningTable', 'Assets/Game/Validation/HomeCommon')
    $files = @('Assets/Game/Runtime/Presentation/CharacterCreation/CharacterCreationFlowController.cs',
        'Assets/Game/Runtime/Offline/PartnersUI/OfflinePartnerNpcIconBindings.cs',
        'Assets/Game/Runtime/Presentation/Home/HomeFeatureRuntime.NativeStorage.cs')
    foreach ($folder in $paths) {
        $files += $folder + '.meta'
        $files += @(Get-ChildItem -LiteralPath (Join-Path $repository ('unity/' + $folder)) -File -Recurse |
            ForEach-Object { $_.FullName.Substring($repository.Length + 7).Replace('\','/') })
    }
    foreach ($relative in $files) {
        $source = Join-Path $repository ('unity/' + $relative)
        $target = Join-Path $project $relative
        $hashes[$relative] = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
        [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
        Copy-Item -LiteralPath $source -Destination $target -Force
    }
    $executable = $Editor
} else {
    $executable = Resolve-ZjcsWindowsPlayerSnapshot -PlayerPath $Player -Workspace $work -Repository $repository
    $managed = Join-Path (Split-Path $executable) ([IO.Path]::GetFileNameWithoutExtension($executable) + '_Data/Managed/Zjcs.Validation.HomeDiningTable.dll')
    if (-not (Test-Path -LiteralPath $managed)) { throw 'Build the committed dining-table Player verification entry before launching this candidate.' }
}
$memory = Get-CimInstance Win32_OperatingSystem
if ($memory.FreePhysicalMemory -lt 4MB -or $memory.FreeVirtualMemory -lt 8MB) {
    throw 'Not enough available memory to start Unity verification.'
}
$names = @('ZJCS_DINING_PROJECT','ZJCS_VALIDATION_DIR','ZJCS_REPOSITORY_ROOT','ZJCS_BATTLE_INPUT_AUTOMATION')
$prior = @{}
foreach ($name in $names) { $prior[$name] = [Environment]::GetEnvironmentVariable($name) }
try {
    $env:ZJCS_DINING_PROJECT = $project
    $env:ZJCS_VALIDATION_DIR = $work
    $env:ZJCS_REPOSITORY_ROOT = $repository
    $env:ZJCS_BATTLE_INPUT_AUTOMATION = '1'
    $log = Join-Path $work 'unity.log'
    $arguments = @('-muteAudio','-force-d3d11','-job-worker-count','2','-gc-helper-count','2','-logFile',('"'+$log+'"'))
    if ($PSCmdlet.ParameterSetName -eq 'Editor') {
        $method = if ($ImportOnly) { 'HomeDiningTableRuntimeValidation.Import' } else { 'HomeDiningTableRuntimeValidation.Run' }
        $arguments += @('-projectPath',('"'+$project+'"'),'-executeMethod',$method)
        if ($ImportOnly) { $arguments += @('-batchmode','-nographics','-quit') }
    } else {
        $arguments += @('-screen-fullscreen','0','-screen-width','675','-screen-height','1463',
            '--zjcs-validate-home-diningtable',('"'+$work+'"'))
    }
    $launch = Start-UnityOnIsolatedDesktop -Workspace $work -Editor $executable -ArgumentList $arguments
    Write-Output ('Dining-table ' + $PSCmdlet.ParameterSetName + ' verification: ' + $work)
    $state = Wait-UnityOnIsolatedDesktop $launch $log -TimeoutMinutes $TimeoutMinutes
    if ($PSCmdlet.ParameterSetName -eq 'Editor') {
        Assert-HomeValidationProject -Repository $repository -Project $project -RequireRuntimeInputs
    }
    Assert-UnityShaderLog -Path $log
    foreach ($relative in $hashes.Keys) {
        if ((Get-FileHash -LiteralPath (Join-Path $project $relative) -Algorithm SHA256).Hash -ne $hashes[$relative]) {
            throw ('Validated dining-table source changed: ' + $relative)
        }
    }
    if ($ImportOnly) {
        if ($state.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch 'HOME_DININGTABLE_IMPORT_PASSED' -Quiet)) {
            throw ('Dining-table import verification failed: ' + $work)
        }
        Write-Output ('HOME_DININGTABLE_IMPORT_PASSED: ' + $work)
        return
    }
    $result = Get-Content -LiteralPath (Join-Path $work 'diningtable-result.json') -Raw | ConvertFrom-Json
    if ($state.ExitCode -ne 0 -or -not $result.passed) { throw ('Dining-table verification failed: ' + $result.error + ' (' + $work + ')') }
    foreach ($skin in 4217,4224,4236,4246,4259,4205) {
        if (-not (Test-Path -LiteralPath (Join-Path $work ('diningtable-decoration-' + $skin + '.png')))) {
            throw ('Missing native dining-table decoration render: ' + $skin)
        }
    }
    Write-Output ('HOME_DININGTABLE_RUNTIME_PASSED: ' + $result.checks + ' checks; ' + $work)
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $prior[$name]) }
}
