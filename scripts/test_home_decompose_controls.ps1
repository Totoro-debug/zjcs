param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe',
    [string]$Python='D:/miniconda3/envs/comm/python.exe'
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
. (Join-Path $PSScriptRoot 'assert_unity_shader_log.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'Do not stage into a running source project.' }
& $Python (Join-Path $PSScriptRoot 'prepare_home_decompose_ui.py') --check
if ($LASTEXITCODE -ne 0) { throw 'Original decompose provenance differs.' }
$work=New-ZjcsValidationWorkspace -Name 'home-decompose-controls'
$env:ZJCS_DECOMPOSE_STAGE_PROJECT=$project
try {
    @'
import os,json
from pathlib import Path
from official_source import ROOT
from validation_assemblies import stage_runtime_modules
project=Path(os.environ['ZJCS_DECOMPOSE_STAGE_PROJECT'])
common=json.loads((ROOT/'unity/Assets/Game/Validation/HomeCommon/Zjcs.Validation.HomeCommon.asmdef').read_bytes())
stage_runtime_modules(project, ROOT/'unity/Assets/Game/Runtime', {'Zjcs.Official.HomeDecomposeUI', *common['references']})
'@ | & $Python -c "import sys;sys.path.insert(0,sys.argv[1]);exec(sys.stdin.read())" $PSScriptRoot
    if ($LASTEXITCODE -ne 0) { throw 'Original decompose module staging failed.' }
} finally { Remove-Item Env:ZJCS_DECOMPOSE_STAGE_PROJECT }
$common='Assets/Game/Validation/HomeCommon'
foreach ($file in @(Get-ChildItem -LiteralPath (Join-Path $repository ('unity/'+$common)) -File)) {
    $target=Join-Path $project ($common+'/'+$file.Name)
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    Copy-Item -LiteralPath $file.FullName -Destination $target -Force
}
$fixture=Join-Path $project 'Assets/Editor/HomeDecomposeControlsValidation'
$oracle=Join-Path $project 'Assets/HomeDecomposeOracle'
[void](New-Item -ItemType Directory -Path $oracle -Force)
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_decompose_controls_validation.cs') -Destination (Join-Path $fixture 'HomeDecomposeControlsValidation.cs') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_decompose_oracle_ports.cs') -Destination (Join-Path $oracle 'OriginalPorts.cs') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_decompose_probe.cs') -Destination (Join-Path $oracle 'DecomposeProbe.cs') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/DecomposeScrollProbe.cs') -Destination (Join-Path $oracle 'DecomposeScrollProbe.cs') -Force
& $Python (Join-Path $PSScriptRoot 'prepare_home_decompose_ui.py') --oracle $oracle
if ($LASTEXITCODE -ne 0) { throw 'Original decompose reference staging failed.' }
@{name='HomeDecomposeOracle';autoReferenced=$false;references=@(
    'Zjcs.Official.HomeDecomposeUI','Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI',
    'Zjcs.Official.TreasurePanelData','Unity.ugui','Unity.TextMeshPro')} |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $oracle 'HomeDecomposeOracle.asmdef') -Encoding utf8
@{name='HomeDecomposeControlsValidation';includePlatforms=@('Editor');references=@('HomeDecomposeOracle',
    'Zjcs.Official.HomeDecomposeUI','Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI',
    'Zjcs.Official.TreasurePanelData','Zjcs.Validation.HomeCommon','Unity.ugui','Unity.TextMeshPro')} |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $fixture 'HomeDecomposeControlsValidation.asmdef') -Encoding utf8
$hashes=@{}
foreach ($folder in @($fixture,$oracle,(Join-Path $project 'Assets/Game/Runtime/Official/HomeDecomposeUI'))) {
    foreach ($file in Get-ChildItem -LiteralPath $folder -File -Recurse) {
        if ($file.Extension -notin @('.cs','.asmdef')) { continue }
        $relative=$file.FullName.Substring($project.Length+1).Replace('\','/')
        $hashes[$relative]=(Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash
    }
}
$hashes | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $work 'source-inputs.json') -Encoding utf8
$prior=[Environment]::GetEnvironmentVariable('ZJCS_BATTLE_INPUT_AUTOMATION')
try {
    $env:ZJCS_BATTLE_INPUT_AUTOMATION='1'
    $log=Join-Path $work 'unity.log'
    $launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @(
        '-batchmode','-nographics','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','HomeDecomposeControlsValidation.Run','-logFile',('"'+$log+'"'))
    Write-Output ('HOME_DECOMPOSE_CONTROLS_WORK: '+$work)
    $state=Wait-UnityOnIsolatedDesktop $launch $log -TimeoutMinutes 20
    Assert-UnityShaderLog -Path $log
    foreach ($relative in $hashes.Keys) {
        if ((Get-FileHash -LiteralPath (Join-Path $project $relative) -Algorithm SHA256).Hash -ne $hashes[$relative]) {
            throw ('Validated decompose input changed: '+$relative)
        }
    }
    if ($state.ExitCode -ne 0 -or -not (Test-Path -LiteralPath (Join-Path $work 'result.json'))) { throw ('Original decompose compile/runtime failed: '+$log) }
    $result=Get-Content -LiteralPath (Join-Path $work 'result.json') -Raw | ConvertFrom-Json
    if ($state.ExitCode -ne 0 -or -not $result.passed) { throw ('Original decompose controls failed: '+$result.error+' ('+$work+')') }
    Write-Output ('HOME_DECOMPOSE_CONTROLS_PASSED: '+$result.checks+' checks; '+$work)
} finally { [Environment]::SetEnvironmentVariable('ZJCS_BATTLE_INPUT_AUTOMATION',$prior) }
