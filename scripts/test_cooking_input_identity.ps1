param([string]$Editor='D:/Tool/Unity/Editor/Unity.exe')
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
. (Join-Path $PSScriptRoot 'assert_unity_shader_log.ps1')
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$work=New-ZjcsValidationWorkspace -Name 'cooking-input-identity'
@'
import hashlib,json,shutil,sys
from pathlib import Path
root,work=map(Path,sys.argv[1:]);sys.path.insert(0,str(root/'scripts'))
from validation_assemblies import stage_runtime_modules
project=work/'unity';project.mkdir()
for folder in ('Packages','ProjectSettings'):
 shutil.copytree(root/'unity'/folder,project/folder)
stage_runtime_modules(project,root/'unity/Assets/Game/Runtime',{'Zjcs.Offline.Cooking'},allowed_external={'Unity.Newtonsoft.Json'})
for relative in ('Assets/StreamingAssets/Cooking/cooking.json','Assets/Game/Resources/Cooking/cooking-effects-current.json','Assets/Game/Resources/Cooking/cooking-skill-properties-current.json','Assets/Game/Resources/Cooking/cooking-effects-current-hashes.json'):
 for suffix in ('','.meta'):
  source=root/'unity'/(relative+suffix);target=project/(relative+suffix);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
fixture=project/'Assets/Editor/CookingInputIdentity';fixture.mkdir(parents=True)
shutil.copy2(root/'scripts/fixtures/cooking_input_identity_validation.cs',fixture/'CookingInputIdentityValidation.cs')
(fixture/'Validation.asmdef').write_text(json.dumps(dict(name='CookingInputIdentityValidation',includePlatforms=['Editor'],references=['Zjcs.Offline.Cooking','Zjcs.Offline.Progression'])))
proof={p.relative_to(project).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for base in ('Assets','Packages','ProjectSettings') for p in (project/base).rglob('*') if p.is_file()}
(work/'staged-source.json').write_text(json.dumps(proof,indent=2))
'@ | python - $repository $work
if($LASTEXITCODE -ne 0){throw 'Cooking identity project preparation failed.'}
$log=Join-Path $work 'unity.log'
$launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @('-batchmode','-nographics','-muteAudio','-job-worker-count','2','-gc-helper-count','2','-projectPath',('"'+(Join-Path $work 'unity')+'"'),'-executeMethod','CookingInputIdentityValidation.Run','-logFile',('"'+$log+'"'))
Write-Output "COOKING_INPUT_IDENTITY_WORK: $work"
$state=Wait-UnityOnIsolatedDesktop $launch $log 20
Assert-UnityShaderLog -Path $log
if($state.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch 'COOKING_INPUT_IDENTITY_PASSED:')){throw "Cooking identity validation failed: $log"}
Select-String -LiteralPath $log -SimpleMatch 'COOKING_INPUT_IDENTITY_PASSED:'
