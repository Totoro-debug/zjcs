param(
    [Parameter(Mandatory)][string]$ProjectPath,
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
$proof=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-actor-schedule-source-manifest.json') -Raw | ConvertFrom-Json
if ($proof.manifest -ne $currentSource) { throw 'Use the current official actor schedule.' }
foreach ($entry in $proof.retired_outputs.PSObject.Properties) {
    if ($entry.Name -notin @('unity/Assets/Game/Runtime/Official/HomeActorSchedule/AssetGuidProxy.cs',
        'unity/Assets/Game/Runtime/Official/HomeActorSchedule/AssetGuidProxy.cs.meta')) {
        throw ('Unexpected retired schedule output: '+$entry.Name)
    }
    $target=Join-Path $project $entry.Name.Substring('unity/'.Length)
    if (Test-Path -LiteralPath $target) {
        if ((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
            throw ('Preserve modified isolated graph descriptor: '+$entry.Name)
        }
        Remove-Item -LiteralPath $target
    }
}
foreach ($entry in $proof.outputs.PSObject.Properties) {
    $source=Join-Path $repository $entry.Name
    if (-not $entry.Name.StartsWith('unity/') -or (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
        throw ('Changed actor schedule output: '+$entry.Name)
    }
    $target=Join-Path $project $entry.Name.Substring('unity/'.Length)
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    Copy-Item -LiteralPath $source -Destination $target -Force
}
$fixture=Join-Path $project 'Assets/Editor/HomeActorScheduleValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_actor_schedule_validation.cs') -Destination (Join-Path $fixture 'HomeActorScheduleValidation.cs') -Force
@{ name='HomeActorScheduleValidation'; includePlatforms=@('Editor'); references=@(
    'Zjcs.Official.HomeActorSchedule','Zjcs.Official.HomeEnvironmentTime','Zjcs.Official.HomeUI','Zjcs.Official.HomeEntityBindings'
) } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $fixture 'HomeActorScheduleValidation.asmdef') -Encoding utf8
$work=Join-Path $validation ('home-actor-schedule-'+[Guid]::NewGuid().ToString('N'))
[void](New-Item -ItemType Directory -Path $work)
$env:ZJCS_BATTLE_INPUT_AUTOMATION='1'
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
$log=Join-Path $work 'unity.log'
$process=Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
    '-batchmode','-quit','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
    '-projectPath',('"'+$project+'"'),'-executeMethod','HomeActorScheduleValidation.Run','-logFile',('"'+$log+'"'))
Write-Output ('Actor schedule log: '+$log)
$process.WaitForExit()
if ($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -Pattern '^HOME_ACTOR_SCHEDULE_PASSED:' -Quiet)) {
    throw ('Current official actor schedule validation failed: '+$log)
}
Write-Output 'HOME_ACTOR_SCHEDULE_PASSED'
