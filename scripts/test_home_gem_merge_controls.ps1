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
python (Join-Path $PSScriptRoot 'prepare_home_gem_merge_controls.py') --check
if($LASTEXITCODE -ne 0){throw 'Original gem controls differ.'}
$work=New-ZjcsValidationWorkspace -Name 'home-gem-merge-controls'
python (Join-Path $PSScriptRoot 'prepare_home_gem_merge_controls.py') --oracle $work
if($LASTEXITCODE -ne 0){throw 'Original gem reference preparation failed.'}
@'
import hashlib,json,shutil,sys
from pathlib import Path
root,project,work=map(Path,sys.argv[1:]);sys.path.insert(0,str(root/'scripts'))
from validation_assemblies import stage_runtime_modules
stage_runtime_modules(project,root/'unity/Assets/Game/Runtime',{'Zjcs.Official.HomeGemMergeUI'},allowed_external={'Unity.TextMeshPro','Unity.ugui','Unity.Newtonsoft.Json','UniTask','Cinemachine','Unity.RenderPipelines.Core.Runtime','Unity.RenderPipelines.Universal.Runtime','Unity.Timeline','UnityEngine.UI'})
fixture=project/'Assets/Editor/HomeGemMergeValidation';fixture.mkdir(parents=True,exist_ok=True)
shutil.copy2(root/'scripts/fixtures/home_gem_merge_controls_validation.cs',fixture/'HomeGemMergeControlsValidation.cs')
shutil.copy2(root/'scripts/fixtures/home_gem_merge_panel_validation.cs',fixture/'HomeGemMergePanelValidation.cs')
shutil.copy2(work/'OriginalGemSelection.cs',fixture/'OriginalGemSelection.cs')
shutil.copy2(work/'OriginalGemCost.cs',fixture/'OriginalGemCost.cs')
(fixture/'Validation.asmdef').write_text(json.dumps(dict(name='HomeGemMergeControlsValidation',includePlatforms=['Editor'],references=['Zjcs.Official.HomeGemMergeUI','Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI','Zjcs.Official.HomeCurrencyWindowsUI','Zjcs.Official.HomeAwardUI','Unity.ugui'])))
(work/'staged-source.json').write_text(json.dumps({p.relative_to(project).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in (project/'Assets').rglob('*') if p.is_file()},indent=2))
'@ | python - $repository $project $work
if($LASTEXITCODE -ne 0){throw 'Gem controls staging failed.'}
$log=Join-Path $work 'unity.log'
$launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @('-batchmode','-nographics','-muteAudio','-job-worker-count','2','-gc-helper-count','2','-projectPath',('"'+$project+'"'),'-executeMethod','HomeGemMergeControlsValidation.Run','-logFile',('"'+$log+'"'))
Write-Output "HOME_GEM_MERGE_WORK: $work"
$state=Wait-UnityOnIsolatedDesktop $launch $log 20
Assert-UnityShaderLog -Path $log
if($state.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch 'HOME_GEM_MERGE_CONTROLS_PASSED:')){throw "Gem controls validation failed: $log"}
Select-String -LiteralPath $log -SimpleMatch 'HOME_GEM_MERGE_CONTROLS_PASSED:'
