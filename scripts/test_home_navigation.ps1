param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Python = 'D:/miniconda3/envs/comm/python.exe',
    [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe'
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$currentSource=(Get-Content -LiteralPath (Join-Path $repository 'official-source.json') -Raw|ConvertFrom-Json).active
$project=[IO.Path]::GetFullPath($ProjectPath)
$validation=[IO.Path]::GetFullPath((Join-Path $repository 'output/validation'))
if (-not $project.StartsWith($validation+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase) -or
    -not (Test-Path -LiteralPath (Join-Path $project 'ProjectSettings/ProjectVersion.txt'))) {
    throw 'Select an isolated Unity project below output/validation.'
}
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'Do not stage into a running Unity project.' }
$proof=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-navigation-source-manifest.json') -Raw | ConvertFrom-Json
if ($proof.manifest -ne $currentSource) { throw 'Use the current official home navigation.' }
foreach ($entry in $proof.validation_inputs.PSObject.Properties) {
    if ((Get-FileHash -LiteralPath (Join-Path $repository $entry.Name) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
        throw ('Changed navigation validation input: '+$entry.Name)
    }
}
foreach ($entry in $proof.outputs.PSObject.Properties) {
    $source=Join-Path $repository $entry.Name
    if (-not $entry.Name.StartsWith('unity/') -or (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
        throw ('Changed home navigation output: '+$entry.Name)
    }
    $target=Join-Path $project $entry.Name.Substring('unity/'.Length)
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    Copy-Item -LiteralPath $source -Destination $target -Force
}
$graphs=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-actor-graphs-source-manifest.json') -Raw | ConvertFrom-Json
if ($graphs.manifest -ne $currentSource) { throw 'Use the selected current actor graphs.' }
foreach ($entry in $graphs.outputs.PSObject.Properties) {
    $source=Join-Path $repository $entry.Name
    if (-not $entry.Name.StartsWith('unity/Assets/Game/Resources/Home/ActorGraphs') -or
        (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
        throw ('Changed current actor graph output: '+$entry.Name)
    }
    $target=Join-Path $project $entry.Name.Substring('unity/'.Length)
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    Copy-Item -LiteralPath $source -Destination $target -Force
}
$fixture=Join-Path $project 'Assets/Editor/HomeNavigationValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_navigation_validation.cs') -Destination (Join-Path $fixture 'HomeNavigationValidation.cs') -Force
@{ name='HomeNavigationValidation'; includePlatforms=@('Editor'); references=@(
    'Zjcs.Official.HomeNavigation','Zjcs.Official.HomeEntityBindings','Zjcs.Official.HomeActorSchedule',
    'Zjcs.Official.HomeEntityRuntime','Zjcs.Official.HomeUI','Zjcs.Official.ProfessionUI','Unity.Newtonsoft.Json'
) } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $fixture 'HomeNavigationValidation.asmdef') -Encoding utf8
$work=Join-Path $validation ('home-navigation-'+[Guid]::NewGuid().ToString('N'))
[void](New-Item -ItemType Directory -Path $work)
& $Python (Join-Path $PSScriptRoot 'prepare_home_navigation_validation.py') --stage $work
if ($LASTEXITCODE -ne 0) { throw 'Failed to extract actual ground/bed navigation bindings.' }
$env:ZJCS_HOME_NAVIGATION_INPUT=Join-Path $work 'native-bindings.json'
$env:ZJCS_BATTLE_INPUT_AUTOMATION='1'
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
$log=Join-Path $work 'unity.log'
$process=Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
    '-batchmode','-quit','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
    '-projectPath',('"'+$project+'"'),'-executeMethod','HomeNavigationValidation.Run','-logFile',('"'+$log+'"'))
Write-Output ('Navigation log: '+$log)
$process.WaitForExit()
if ($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -Pattern '^HOME_NAVIGATION_PASSED:' -Quiet)) {
    throw ('Current official home navigation validation failed: '+$log)
}
Write-Output 'HOME_NAVIGATION_PASSED'
