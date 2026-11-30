param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Python='D:/miniconda3/envs/comm/python.exe',
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe'
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$project=[IO.Path]::GetFullPath($ProjectPath)
$validation=[IO.Path]::GetFullPath((Join-Path $repository 'output/validation'))
if (-not $project.StartsWith($validation+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase) -or
    -not (Test-Path -LiteralPath (Join-Path $project 'ProjectSettings/ProjectVersion.txt'))) { throw 'Use an isolated Unity validation project.' }
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'Do not stage into a running Unity project.' }
foreach ($name in @('home-actor-graph-runtime','home-actor-graphs','home-actor-animation-clips','character-creation/home-animators')) {
    $proof=Get-Content -LiteralPath (Join-Path $repository ('assets/reference/'+$name+'-source-manifest.json')) -Raw | ConvertFrom-Json
    if ($proof.manifest -ne '911_156995') { throw 'Use selected current actor graph sources.' }
    foreach ($entry in $proof.validation_inputs.PSObject.Properties) {
        if ((Get-FileHash -LiteralPath (Join-Path $repository $entry.Name) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
            throw ('Changed actor graph validation input: '+$entry.Name)
        }
    }
    foreach ($entry in $proof.outputs.PSObject.Properties) {
        $source=Join-Path $repository $entry.Name
        if (-not $entry.Name.StartsWith('unity/') -or (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
            throw ('Changed original graph output: '+$entry.Name)
        }
        $target=Join-Path $project $entry.Name.Substring('unity/'.Length)
        [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
        Copy-Item -LiteralPath $source -Destination $target -Force
    }
}
$fixture=Join-Path $project 'Assets/Editor/HomeActorGraphRuntimeValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_actor_graph_runtime_validation.cs') -Destination (Join-Path $fixture 'HomeActorGraphRuntimeValidation.cs') -Force
@{ name='HomeActorGraphRuntimeValidation'; includePlatforms=@('Editor'); references=@(
    'Zjcs.Official.HomeActorGraphs','Zjcs.Official.NodeGraph','Zjcs.Official.HomeEntityBindings',
    'Zjcs.Official.HomeNavigation','Zjcs.Official.HomeActorSchedule','Zjcs.Official.HomeEnvironmentTime',
    'Zjcs.Official.HomeFurniture','Zjcs.Official.HomeModelEnvironment','Zjcs.Official.ProfessionUI',
    'Zjcs.Official.HomeEntityRuntime','Zjcs.Official.HomeUI','Unity.Newtonsoft.Json'
) } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $fixture 'HomeActorGraphRuntimeValidation.asmdef') -Encoding utf8
$work=Join-Path $validation ('home-actor-graph-runtime-'+[Guid]::NewGuid().ToString('N'))
[void](New-Item -ItemType Directory -Path $work)
& $Python (Join-Path $PSScriptRoot 'prepare_home_navigation_validation.py') --stage $work
if ($LASTEXITCODE -ne 0) { throw 'Cannot extract original scene/bed binding inputs.' }
$env:ZJCS_HOME_ACTOR_GRAPH_BINDINGS=Join-Path $work 'native-bindings.json'
$env:ZJCS_BATTLE_INPUT_AUTOMATION='1'
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
$log=Join-Path $work 'unity.log'
$process=Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
    '-batchmode','-quit','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
    '-projectPath',('"'+$project+'"'),'-executeMethod','HomeActorGraphRuntimeValidation.Run','-logFile',('"'+$log+'"'))
Write-Output ('Actor graph runtime log: '+$log)
$process.WaitForExit()
if ($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -Pattern '^HOME_ACTOR_GRAPH_RUNTIME_PASSED:' -Quiet)) {
    throw ('Original actor graph runtime validation failed: '+$log)
}
Write-Output 'HOME_ACTOR_GRAPH_RUNTIME_PASSED'
