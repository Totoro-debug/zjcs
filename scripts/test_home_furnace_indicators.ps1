param([Parameter(Mandatory)][string]$ProjectPath,[string]$Editor='D:/Tool/Unity/Editor/Unity.exe')
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
. (Join-Path $PSScriptRoot 'assert_unity_shader_log.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if(@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {$_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))}).Count){throw 'Do not stage into a running validation project.'}
python (Join-Path $PSScriptRoot 'prepare_home_furnace_indicators.py') --check
if($LASTEXITCODE -ne 0){throw 'Original furnace indicators differ.'}
$work=New-ZjcsValidationWorkspace -Name 'home-furnace-indicators'
@'
import hashlib,json,shutil,sys
from pathlib import Path
root,project,work=map(Path,sys.argv[1:]);sys.path.insert(0,str(root/'scripts'))
from validation_assemblies import stage_runtime_modules
stage_runtime_modules(project,root/'unity/Assets/Game/Runtime',{'Zjcs.Official.HomeFurnaceIndicators'},allowed_external={'Unity.TextMeshPro','Unity.ugui','Unity.Newtonsoft.Json','UniTask','Cinemachine','Unity.RenderPipelines.Core.Runtime','Unity.RenderPipelines.Universal.Runtime','Unity.Timeline','UnityEngine.UI','spine-csharp','spine-unity'})
shutil.copytree(root/'unity/Assets/Spine/Runtime',project/'Assets/Spine/Runtime',dirs_exist_ok=True)
fixture=project/'Assets/Editor/HomeFurnaceIndicatorsValidation';fixture.mkdir(parents=True,exist_ok=True)
shutil.copy2(root/'scripts/fixtures/home_furnace_indicators_validation.cs',fixture/'HomeFurnaceIndicatorsValidation.cs')
shutil.copy2(root/'scripts/fixtures/home_furnace_equipment_tip_validation.cs',fixture/'HomeFurnaceEquipmentTipValidation.cs')
(fixture/'Validation.asmdef').write_text(json.dumps(dict(name='HomeFurnaceIndicatorsValidation',includePlatforms=['Editor'],references=['Zjcs.Official.HomeFurnaceIndicators','Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI','Zjcs.Official.CookingUI','Zjcs.Official.TreasurePanelData','Unity.ugui'])))
(work/'staged-source.json').write_text(json.dumps({p.relative_to(project).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in (project/'Assets').rglob('*') if p.is_file()},indent=2))
'@ | python - $repository $project $work
if($LASTEXITCODE -ne 0){throw 'Furnace indicator staging failed.'}
$log=Join-Path $work 'unity.log'
$launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @('-batchmode','-nographics','-muteAudio','-job-worker-count','2','-gc-helper-count','2','-projectPath',('"'+$project+'"'),'-executeMethod','HomeFurnaceIndicatorsValidation.Run','-logFile',('"'+$log+'"'))
Write-Output "HOME_FURNACE_INDICATORS_WORK: $work"
$state=Wait-UnityOnIsolatedDesktop $launch $log 20
Assert-UnityShaderLog -Path $log
if($state.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch 'HOME_FURNACE_INDICATORS_PASSED:')){throw "Furnace indicator validation failed: $log"}
Select-String -LiteralPath $log -SimpleMatch 'HOME_FURNACE_INDICATORS_PASSED:'
