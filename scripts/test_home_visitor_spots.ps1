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
$proof=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-visitor-spots-source-manifest.json') -Raw | ConvertFrom-Json
if ($proof.manifest -ne $currentSource) { throw 'Use the selected original visitor spots.' }
foreach ($group in @($proof.outputs,$proof.validation_inputs)) {
    foreach ($entry in $group.PSObject.Properties) {
        if ((Get-FileHash -LiteralPath (Join-Path $repository $entry.Name) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
            throw ('Changed visitor-spot input: '+$entry.Name)
        }
    }
}
$schedule=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-actor-schedule-source-manifest.json') -Raw | ConvertFrom-Json
foreach ($entry in $schedule.outputs.PSObject.Properties) {
    if ((Get-FileHash -LiteralPath (Join-Path $repository $entry.Name) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
        throw ('Changed shared actor schedule input: '+$entry.Name)
    }
}
foreach ($group in @($schedule.outputs,$proof.outputs)) {
    foreach ($entry in $group.PSObject.Properties) {
        if (-not $entry.Name.StartsWith('unity/')) { throw 'Unexpected visitor runtime output.' }
        $target=Join-Path $project $entry.Name.Substring(6)
        [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
        Copy-Item -LiteralPath (Join-Path $repository $entry.Name) -Destination $target -Force
    }
}
$fixture=Join-Path $project 'Assets/Editor/HomeVisitorSpotsValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_visitor_spots_validation.cs') -Destination (Join-Path $fixture 'HomeVisitorSpotsValidation.cs') -Force
@{ name='HomeVisitorSpotsValidation'; includePlatforms=@('Editor'); references=@('Zjcs.Official.HomeVisitorSpots','Zjcs.Official.HomeActorSchedule') } |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $fixture 'HomeVisitorSpotsValidation.asmdef') -Encoding utf8
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$work=New-ZjcsValidationWorkspace -Name 'home-visitor-spots'
$log=Join-Path $work 'unity.log'
$launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @(
    '-batchmode','-nographics','-quit','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
    '-projectPath',('"'+$project+'"'),'-executeMethod','HomeVisitorSpotsValidation.Run','-logFile',('"'+$log+'"'))
Write-Output ('Visitor-spot runtime log: '+$log)
$state=Wait-UnityOnIsolatedDesktop $launch $log
if ($state.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -Pattern '^HOME_VISITOR_SPOTS_PASSED:' -Quiet)) {
    throw ('Original visitor-spot validation failed: '+$log)
}
Write-Output 'HOME_VISITOR_SPOTS_PASSED'
