param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe'
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
. (Join-Path $PSScriptRoot 'assert_unity_shader_log.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project -RequireRuntimeInputs
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'Do not stage into a running source project.' }
& python -B (Join-Path $PSScriptRoot 'prepare_home_furnace_ui_controls.py') --check
if ($LASTEXITCODE -ne 0) { throw 'Original furnace controller provenance differs.' }
$work=New-ZjcsValidationWorkspace -Name 'home-furnace-controls'
$hashes=@{}
foreach ($folder in @('Assets/Game/Runtime/Official/HomeFurnaceUI','Assets/Game/Validation/HomeCommon')) {
    $files=@(Get-Item -LiteralPath (Join-Path $repository ('unity/'+$folder+'.meta')))
    $files+=@(Get-ChildItem -LiteralPath (Join-Path $repository ('unity/'+$folder)) -Recurse -File)
    foreach ($file in $files) {
        $relative=$file.FullName.Substring($repository.Length+7).Replace('\','/')
        $target=Join-Path $project $relative
        $hashes[$relative]=(Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash
        [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
        Copy-Item -LiteralPath $file.FullName -Destination $target -Force
        if ((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -ne $hashes[$relative]) { throw 'Furnace stage differs.' }
    }
}
$fixture=Join-Path $project 'Assets/Editor/HomeFurnaceControlsValidation'
if (Test-Path -LiteralPath $fixture) { throw 'Preserve the previous furnace fixture before reusing this source project.' }
$oracle=Join-Path $project 'Assets/HomeFurnaceOracle'
if (Test-Path -LiteralPath $oracle) { throw 'Preserve the previous furnace oracle before reusing this source project.' }
[void](New-Item -ItemType Directory -Path $fixture)
[void](New-Item -ItemType Directory -Path $oracle)
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_furnace_controls_validation.cs') -Destination (Join-Path $fixture 'HomeFurnaceControlsValidation.cs')
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_furnace_oracle_services.cs') -Destination (Join-Path $oracle 'FurnaceHostProbe.cs')
& python -B (Join-Path $PSScriptRoot 'prepare_home_furnace_ui_controls.py') --oracle (Join-Path $oracle 'BagualuPanel.cs')
if ($LASTEXITCODE -ne 0) { throw 'Original furnace oracle preparation failed.' }
@{name='HomeFurnaceOracle';autoReferenced=$false;references=@(
    'Zjcs.Official.HomeFurnaceUI','Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI',
    'Zjcs.Official.ItemMergeUI','Zjcs.Official.CookingUI','Unity.ugui')} |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $oracle 'HomeFurnaceOracle.asmdef') -Encoding utf8
@{name='HomeFurnaceControlsValidation';includePlatforms=@('Editor');references=@(
    'Zjcs.Official.HomeFurnaceUI','Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI',
    'Zjcs.Official.ItemMergeUI','Zjcs.Official.CookingUI','Zjcs.Validation.HomeCommon','HomeFurnaceOracle','Unity.ugui')} |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $fixture 'HomeFurnaceControlsValidation.asmdef') -Encoding utf8
foreach ($file in Get-ChildItem -LiteralPath @($fixture,$oracle) -File -Recurse) {
    $relative=$file.FullName.Substring($project.Length+1).Replace('\','/')
    $hashes[$relative]=(Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash
}
$hashes | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $work 'source-inputs.json') -Encoding utf8
$prior=[Environment]::GetEnvironmentVariable('ZJCS_BATTLE_INPUT_AUTOMATION')
try {
    $env:ZJCS_BATTLE_INPUT_AUTOMATION='1'
    $log=Join-Path $work 'unity.log'
    $launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @(
        '-batchmode','-nographics','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','HomeFurnaceControlsValidation.Run','-logFile',('"'+$log+'"'))
    Write-Output ('Original furnace controls: '+$work)
    $state=Wait-UnityOnIsolatedDesktop $launch $log -TimeoutMinutes 20
    Assert-UnityShaderLog -Path $log
    Assert-HomeValidationProject -Repository $repository -Project $project -RequireRuntimeInputs
    foreach ($relative in $hashes.Keys) {
        if ((Get-FileHash -LiteralPath (Join-Path $project $relative) -Algorithm SHA256).Hash -ne $hashes[$relative]) {
            throw ('Validated furnace input changed: '+$relative)
        }
    }
    $result=Get-Content -LiteralPath (Join-Path $work 'result.json') -Raw | ConvertFrom-Json
    if ($state.ExitCode -ne 0 -or -not $result.passed) { throw ('Original furnace controls failed: '+$result.error+' ('+$work+')') }
    Write-Output ('HOME_FURNACE_CONTROLS_PASSED: '+$result.checks+' checks; '+$work)
} finally { [Environment]::SetEnvironmentVariable('ZJCS_BATTLE_INPUT_AUTOMATION',$prior) }
