param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [Parameter(Mandatory)][string]$NativeWork,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe',
    [string]$Python='D:/miniconda3/envs/comm/python.exe'
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if(@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'"|Where-Object {$_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))}).Count){throw 'Stop the isolated project before staging.'}
$work=Join-Path $repository ('output/validation/cooking-detail-controls-'+[guid]::NewGuid().ToString('N'))
[void](New-Item -ItemType Directory -Path $work)
@{format=1;repository=$repository;ownerPid=$PID}|ConvertTo-Json|Set-Content (Join-Path $work '.zjcs-validation.json') -Encoding utf8
@'
import hashlib,json,shutil,sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'scripts'))
from official_source import ROOT,OfficialSource
from validation_assemblies import stage_runtime_modules
from verify_home_native_inputs import verify
from prepare_cooking_detail_controls import prepare
prepare(True)
project,native,work=map(lambda value:Path(value).resolve(),sys.argv[1:])
if native.parent!=ROOT/'output/validation':raise ValueError('Use an owned native detail stage')
record=json.loads((native/'source-manifest.json').read_bytes())
if record['manifest']!=OfficialSource().version:raise ValueError('Use current official details')
verify(record)
runtime=ROOT/'unity/Assets/Game/Runtime'
selected=stage_runtime_modules(project,runtime,{'Zjcs.Official.CookingDetailUI','Zjcs.Offline.CookingUI','Zjcs.Official.HomeHangUpWindowsUI'})
proof={}
for entry in record['native_scripts'].values():
    for suffix,key in (('','sha256'),('.meta','meta_sha256')):
        relative=entry['path']+suffix;src=ROOT/relative;dst=project/relative.removeprefix('unity/')
        if hashlib.sha256(src.read_bytes()).hexdigest()!=entry[key]:raise ValueError('Native script changed: '+relative)
        dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst);proof[relative]=entry[key]
for relative,expected in record['staged_outputs'].items():
    src=ROOT/record['staged']/relative;dst=project/'Assets/Game/Resources/Cooking/NativeDetail'/relative
    if hashlib.sha256(src.read_bytes()).hexdigest()!=expected:raise ValueError('Native detail stage changed: '+relative)
    if dst.exists() and hashlib.sha256(dst.read_bytes()).hexdigest()!=expected:raise ValueError('Preserve another staged detail: '+relative)
    dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
fixture=project/'Assets/Editor/CookingDetailControlsValidation';fixture.mkdir(parents=True,exist_ok=True)
src=ROOT/'scripts/fixtures/cooking_detail_controls_validation.cs';shutil.copy2(src,fixture/src.name)
proof[src.relative_to(ROOT).as_posix()]=hashlib.sha256(src.read_bytes()).hexdigest()
refs=['Zjcs.Official.CookingDetailUI','Zjcs.Offline.CookingUI','Zjcs.Official.CookingUI','Zjcs.Offline.Cooking','Zjcs.Official.Cooking','Zjcs.Official.ItemDetailUI','Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI','Zjcs.Offline.ItemMergeUI','Unity.ugui']
(fixture/'CookingDetailControlsValidation.asmdef').write_text(json.dumps(dict(name='CookingDetailControlsValidation',includePlatforms=['Editor'],references=refs)),encoding='utf8')
(work/'staged-source.json').write_text(json.dumps(proof,indent=2),encoding='utf8')
'@ | & $Python - $project ([IO.Path]::GetFullPath($NativeWork)) $work
if($LASTEXITCODE -ne 0){throw 'Original cooking detail staging failed.'}
$names=@('ZJCS_COOKING_DETAIL_PROJECT','ZJCS_COOKING_DETAIL_OUTPUT','ZJCS_BATTLE_INPUT_AUTOMATION');$prior=@{}
foreach($name in $names){$prior[$name]=[Environment]::GetEnvironmentVariable($name)}
try{
    $env:ZJCS_COOKING_DETAIL_PROJECT=$project;$env:ZJCS_COOKING_DETAIL_OUTPUT=$work;$env:ZJCS_BATTLE_INPUT_AUTOMATION='1'
    . (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
    . (Join-Path $PSScriptRoot 'assert_unity_shader_log.ps1')
    $log=Join-Path $work 'unity.log'
    $launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @('-batchmode','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','CookingDetailControlsValidation.Run','-logFile',('"'+$log+'"'))
    Write-Output ('COOKING_DETAIL_CONTROLS_WORK: '+$work)
    $state=Wait-UnityOnIsolatedDesktop $launch $log 20
    Assert-UnityShaderLog -Path $log
    $result=Join-Path $work 'result.json'
    if($state.ExitCode -ne 0 -or -not(Test-Path -LiteralPath $result)){throw ('Cooking detail module validation failed: '+$log)}
    if(-not(Get-Content -LiteralPath $result -Raw|ConvertFrom-Json).success){throw ('Cooking detail module validation failed: '+$result)}
    Get-Content -LiteralPath $result
}finally{foreach($name in $names){[Environment]::SetEnvironmentVariable($name,$prior[$name])}}
