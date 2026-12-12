param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe'
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$currentSource=(Get-Content -LiteralPath (Join-Path $repository 'official-source.json') -Raw|ConvertFrom-Json).active
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'Do not stage into a running validation project.' }
$proof=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-skin-configuration-source-manifest.json') -Raw | ConvertFrom-Json
if ($proof.manifest -ne $currentSource) { throw 'Use the selected original skin configuration.' }
foreach ($entry in $proof.inputs.PSObject.Properties) {
    if (-not $entry.Name.StartsWith('unity/')) { continue }
    foreach ($sharedPath in @((Join-Path $repository $entry.Name),(Join-Path $project $entry.Name.Substring(6)))) {
        if (-not (Test-Path -LiteralPath $sharedPath) -or
            (Get-FileHash -LiteralPath $sharedPath -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
            throw ('Refresh the visitor shared type or its validation snapshot: '+$entry.Name)
        }
    }
}
foreach ($group in @($proof.outputs,$proof.validation_inputs)) {
    foreach ($entry in $group.PSObject.Properties) {
        if ((Get-FileHash -LiteralPath (Join-Path $repository $entry.Name) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
            throw ('Changed skin-configuration input: '+$entry.Name)
        }
    }
}
foreach ($entry in $proof.outputs.PSObject.Properties) {
    if (-not $entry.Name.StartsWith('unity/')) { throw 'Unexpected skin configuration runtime output.' }
    $target=Join-Path $project $entry.Name.Substring(6)
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    if (-not (Test-Path -LiteralPath $target) -or
        (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
        Copy-Item -LiteralPath (Join-Path $repository $entry.Name) -Destination $target -Force
    }
}
$fixture=Join-Path $project 'Assets/Editor/HomeSkinConfigurationValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
$proof | ConvertTo-Json -Depth 100 | Set-Content -LiteralPath (Join-Path $fixture 'source.json') -Encoding utf8
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_skin_configuration_validation.cs') -Destination (Join-Path $fixture 'HomeSkinConfigurationValidation.cs') -Force
@{ name='HomeSkinConfigurationValidation'; includePlatforms=@('Editor'); references=@('Zjcs.Official.HomeSkinConfiguration','Zjcs.Official.HomeEntityBindings','Zjcs.Official.ProfessionUI','Unity.Newtonsoft.Json') } |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $fixture 'HomeSkinConfigurationValidation.asmdef') -Encoding utf8
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$work=New-ZjcsValidationWorkspace -Name 'home-skin-configuration'
$log=Join-Path $work 'unity.log'
$launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @(
    '-batchmode','-nographics','-quit','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
    '-projectPath',('"'+$project+'"'),'-executeMethod','HomeSkinConfigurationValidation.Run','-logFile',('"'+$log+'"'))
Write-Output ('Skin-configuration runtime log: '+$log)
$state=Wait-UnityOnIsolatedDesktop $launch $log
if ($state.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -Pattern '^HOME_SKIN_CONFIGURATION_PASSED:' -Quiet)) {
    throw ('Original skin-configuration validation failed: '+$log)
}
Write-Output 'HOME_SKIN_CONFIGURATION_PASSED'
