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
$proof=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-visitor-entrance-source-manifest.json') -Raw | ConvertFrom-Json
if ($proof.manifest -ne $currentSource) { throw 'Use the selected original visitor entrance.' }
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
            throw ('Changed visitor-entrance input: '+$entry.Name)
        }
    }
}
foreach ($entry in $proof.outputs.PSObject.Properties) {
    if (-not $entry.Name.StartsWith('unity/')) { throw 'Unexpected visitor entrance runtime output.' }
    $target=Join-Path $project $entry.Name.Substring(6)
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    Copy-Item -LiteralPath (Join-Path $repository $entry.Name) -Destination $target -Force
}
$fixture=Join-Path $project 'Assets/Editor/HomeVisitorEntranceValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
$house=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-house-native-source-manifest.json') -Raw | ConvertFrom-Json
if ($house.manifest -ne $currentSource) { throw 'Use the selected original native house for the entrance animation check.' }
foreach ($entry in $house.outputs.PSObject.Properties) {
    foreach ($assetPath in @((Join-Path $repository $entry.Name),(Join-Path $project $entry.Name.Substring(6)))) {
        if (-not (Test-Path -LiteralPath $assetPath) -or
            (Get-FileHash -LiteralPath $assetPath -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
            throw ('Changed original house validation resource: '+$entry.Name)
        }
    }
}
@{Roots=@($house.prefabs | ForEach-Object { [IO.Path]::GetDirectoryName($_.prefab.Substring(6)).Replace('\','/') } | Sort-Object -Unique)} |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $fixture 'source-roots.json') -Encoding utf8
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_visitor_entrance_validation.cs') -Destination (Join-Path $fixture 'HomeVisitorEntranceValidation.cs') -Force
@{ name='HomeVisitorEntranceValidation'; includePlatforms=@('Editor'); references=@('Zjcs.Official.HomeVisitorEntrance','Zjcs.Official.HomeSceneInput','Zjcs.Official.HomeMainUiControls','Zjcs.Official.MapTracking','Zjcs.Official.WorldUI','Unity.TextMeshPro','spine-unity','spine-csharp') } |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $fixture 'HomeVisitorEntranceValidation.asmdef') -Encoding utf8
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$work=New-ZjcsValidationWorkspace -Name 'home-visitor-entrance'
$log=Join-Path $work 'unity.log'
$launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @(
    '-batchmode','-nographics','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
    '-projectPath',('"'+$project+'"'),'-executeMethod','HomeVisitorEntranceValidation.Run','-logFile',('"'+$log+'"'))
Write-Output ('Visitor-entrance runtime log: '+$log)
$state=Wait-UnityOnIsolatedDesktop $launch $log
if ($state.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -Pattern '^HOME_VISITOR_ENTRANCE_PASSED:' -Quiet)) {
    throw ('Original visitor-entrance validation failed: '+$log)
}
Write-Output 'HOME_VISITOR_ENTRANCE_PASSED'
