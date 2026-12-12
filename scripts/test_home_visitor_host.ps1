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
$proof=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-visitor-host-source-manifest.json') -Raw | ConvertFrom-Json
if ($proof.manifest -ne $currentSource) { throw 'Use the selected original visitor host.' }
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
            throw ('Changed visitor-host input: '+$entry.Name)
        }
    }
}
$schedule=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-actor-schedule-source-manifest.json') -Raw | ConvertFrom-Json
foreach ($entry in $schedule.outputs.PSObject.Properties) {
    if ((Get-FileHash -LiteralPath (Join-Path $repository $entry.Name) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
        throw ('Changed shared actor schedule input: '+$entry.Name)
    }
}
$spots=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-visitor-spots-source-manifest.json') -Raw | ConvertFrom-Json
foreach ($entry in $spots.outputs.PSObject.Properties) {
    if ((Get-FileHash -LiteralPath (Join-Path $repository $entry.Name) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) { throw ('Changed visitor-spot dependency: '+$entry.Name) }
}
$motion=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-visitor-motion-source-manifest.json') -Raw | ConvertFrom-Json
foreach ($entry in $motion.outputs.PSObject.Properties) {
    if ((Get-FileHash -LiteralPath (Join-Path $repository $entry.Name) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) { throw ('Changed visitor-motion dependency: '+$entry.Name) }
}
$views=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-visitor-views-source-manifest.json') -Raw | ConvertFrom-Json
foreach ($entry in $views.outputs.PSObject.Properties) {
    if ((Get-FileHash -LiteralPath (Join-Path $repository $entry.Name) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) { throw ('Changed visitor-view dependency: '+$entry.Name) }
}
foreach ($group in @($schedule.outputs,$spots.outputs,$motion.outputs,$views.outputs,$proof.outputs)) {
    foreach ($entry in $group.PSObject.Properties) {
        if (-not $entry.Name.StartsWith('unity/')) { throw 'Unexpected visitor runtime output.' }
        $target=Join-Path $project $entry.Name.Substring(6)
        [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
        Copy-Item -LiteralPath (Join-Path $repository $entry.Name) -Destination $target -Force
    }
}
$fixture=Join-Path $project 'Assets/Editor/HomeVisitorHostValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_visitor_host_validation.cs') -Destination (Join-Path $fixture 'HomeVisitorHostValidation.cs') -Force
@{ name='HomeVisitorHostValidation'; includePlatforms=@('Editor'); references=@('Zjcs.Official.HomeVisitorHost','Zjcs.Official.HomeVisitorViews','Zjcs.Official.HomeVisitorMotion','Zjcs.Official.HomeVisitorSpots','Zjcs.Official.HomeEntityBindings','Zjcs.Official.ProfessionUI') } |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $fixture 'HomeVisitorHostValidation.asmdef') -Encoding utf8
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$work=New-ZjcsValidationWorkspace -Name 'home-visitor-host'
$log=Join-Path $work 'unity.log'
$launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @(
    '-batchmode','-nographics','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
    '-projectPath',('"'+$project+'"'),'-executeMethod','HomeVisitorHostValidation.Run','-logFile',('"'+$log+'"'))
Write-Output ('Visitor-host runtime log: '+$log)
$state=Wait-UnityOnIsolatedDesktop $launch $log
if ($state.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -Pattern '^HOME_VISITOR_HOST_PASSED:' -Quiet)) {
    throw ('Original visitor-host validation failed: '+$log)
}
Write-Output 'HOME_VISITOR_HOST_PASSED'
