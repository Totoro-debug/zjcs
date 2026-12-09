param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$PreparedWork='',
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe',
    [string]$Python='D:/miniconda3/envs/comm/python.exe'
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if(@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'"|Where-Object {$_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))}).Count){throw 'Do not stage into a running source project.'}
$validationRoot=[IO.Path]::GetFullPath((Join-Path $repository 'output/validation'))
$work=if($PreparedWork){[IO.Path]::GetFullPath($PreparedWork)}else{Join-Path $validationRoot ('cooking-effect-rules-'+[guid]::NewGuid().ToString('N'))}
if((Split-Path $work -Parent) -ne $validationRoot){throw 'Use an owned cooking validation workspace.'}
if(Test-Path -LiteralPath $work){
    $marker=Get-Content -LiteralPath (Join-Path $work '.zjcs-validation.json') -Raw|ConvertFrom-Json
    if([IO.Path]::GetFullPath($marker.repository) -ne $repository){throw 'The workspace belongs to another repository.'}
    if(Test-Path -LiteralPath (Join-Path $work 'unity.log')){throw 'Retain the previous cooking run and use a fresh validation workspace.'}
}else{
    [void](New-Item -ItemType Directory -Path $work)
    @{format=1;repository=$repository;ownerPid=$PID}|ConvertTo-Json|Set-Content (Join-Path $work '.zjcs-validation.json') -Encoding utf8
}
& $Python (Join-Path $PSScriptRoot 'prepare_cooking_effect_rules.py') --reference-work $work
if($LASTEXITCODE -ne 0){throw 'Original cooking effect methods differ.'}
& $Python (Join-Path $PSScriptRoot 'prepare_current_cooking_effect_data.py') --reference-work $work
if($LASTEXITCODE -ne 0){throw 'Current cooking effect inputs differ.'}
& $Python (Join-Path $PSScriptRoot 'prepare_cooking_detail_data.py') --check --reference-work $work
if($LASTEXITCODE -ne 0){throw 'Current cooking detail metadata differs.'}
$record=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/current-cooking-effect-data-source-manifest.json') -Raw|ConvertFrom-Json
@'
import hashlib,json,pathlib,sys
repository,project=map(pathlib.Path,sys.argv[1:]);sys.path.insert(0,str(repository/'scripts'))
from prepare_pet_score_chest_preview import original_method
proof=json.loads((repository/'assets/reference/current-cooking-effect-data-source-manifest.json').read_bytes())
relative='Assets/Game/Runtime/Official/Combat/FightOfficialCombatCatalog.cs'
code=(project/relative).read_text('utf-8-sig')
for signature,expected in proof['runtime_methods'].items():
 actual=hashlib.sha256(original_method(code,signature).encode()).hexdigest()
 if actual!=expected:raise ValueError('Reconcile the actual shared numeric calculator before staging cooking: '+signature)
'@ | & $Python - $repository $project
if($LASTEXITCODE -ne 0){throw 'The cached shared numeric methods differ from the current source.'}
$paths=@()
foreach($directory in @('Official/Cooking','Offline/Cooking','Offline/CookingUI')){
    $paths+=Get-ChildItem -LiteralPath (Join-Path $repository ('unity/Assets/Game/Runtime/'+$directory)) -File|
        ForEach-Object {$_.FullName.Substring($repository.Length+1).Replace('\','/')}
}
foreach($relative in @('Offline/Progression/OfflineCookingEffectCatalog.cs','Offline/Progression/OfflineCharacterConfiguredPropSource.cs',
    'Offline/Progression/Zjcs.Offline.Progression.asmdef','Official/Combat/FightOfficialCombatCatalog.SkillPropertyInput.cs')){
    $paths+='unity/Assets/Game/Runtime/'+$relative;$paths+='unity/Assets/Game/Runtime/'+$relative+'.meta'
}
$paths+='unity/Assets/StreamingAssets/Cooking/cooking.json';$paths+='unity/Assets/StreamingAssets/Cooking/cooking.json.meta'
$paths+='unity/Assets/Game/Resources/Cooking/cooking-detail-current.json';$paths+='unity/Assets/Game/Resources/Cooking/cooking-detail-current.json.meta'
$paths+=$record.outputs.PSObject.Properties.Name
$proof=@{}
foreach($relative in $paths|Select-Object -Unique){
    $source=Join-Path $repository $relative;$target=Join-Path $project $relative.Substring(6)
    $expected=(Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant()
    [void](New-Item -ItemType Directory -Path (Split-Path $target -Parent) -Force)
    Copy-Item -LiteralPath $source -Destination $target -Force
    if((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected){throw ('Cooking effect staging differs: '+$relative)}
    $proof[$relative]=$expected
}
$fixture=Join-Path $project 'Assets/Editor/CookingEffectRulesValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $work 'CookingEffectReference.cs') -Destination (Join-Path $fixture 'CookingEffectReference.cs') -Force
$sourceFixture=Join-Path $PSScriptRoot 'fixtures/cooking_effect_rules_validation.cs'
Copy-Item -LiteralPath $sourceFixture -Destination (Join-Path $fixture 'CookingEffectRulesValidation.cs') -Force
$proof['scripts/fixtures/cooking_effect_rules_validation.cs']=(Get-FileHash -LiteralPath $sourceFixture -Algorithm SHA256).Hash.ToLowerInvariant()
$proof['oracle/CookingEffectReference.cs']=(Get-FileHash -LiteralPath (Join-Path $work 'CookingEffectReference.cs') -Algorithm SHA256).Hash.ToLowerInvariant()
$proof['oracle/cooking-effect-reference-inputs.json']=(Get-FileHash -LiteralPath (Join-Path $work 'cooking-effect-reference-inputs.json') -Algorithm SHA256).Hash.ToLowerInvariant()
$proof['oracle/cooking-detail-reference-inputs.json']=(Get-FileHash -LiteralPath (Join-Path $work 'cooking-detail-reference-inputs.json') -Algorithm SHA256).Hash.ToLowerInvariant()
@{name='CookingEffectRulesValidation';includePlatforms=@('Editor');references=@('Zjcs.Official.Cooking','Zjcs.Offline.Cooking',
    'Zjcs.Offline.CookingUI','Zjcs.Offline.Progression','Zjcs.Offline.Equipment','Zjcs.Offline.State','Zjcs.Offline.CharacterCreation',
    'Zjcs.Combat.Official','Zjcs.Official.World.NativeLabelUI','Zjcs.Official.CookingDetailUI','Zjcs.Official.CookingUI',
    'Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI','Zjcs.Offline.ProfessionUI','Zjcs.Offline.ItemMergeUI')}|ConvertTo-Json|
    Set-Content -LiteralPath (Join-Path $fixture 'CookingEffectRulesValidation.asmdef') -Encoding utf8
$proof|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $work 'staged-source.json') -Encoding utf8
$names=@('ZJCS_COOKING_EFFECT_PROJECT','ZJCS_COOKING_EFFECT_OUTPUT','ZJCS_BATTLE_INPUT_AUTOMATION');$prior=@{}
foreach($name in $names){$prior[$name]=[Environment]::GetEnvironmentVariable($name)}
try{
    $env:ZJCS_COOKING_EFFECT_PROJECT=$project;$env:ZJCS_COOKING_EFFECT_OUTPUT=$work;$env:ZJCS_BATTLE_INPUT_AUTOMATION='1'
    . (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
    . (Join-Path $PSScriptRoot 'assert_unity_shader_log.ps1')
    $log=Join-Path $work 'unity.log'
    $launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @('-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','CookingEffectRulesValidation.Run','-logFile',('"'+$log+'"'))
    Write-Output ('COOKING_EFFECT_WORK: '+$work)
    $state=Wait-UnityOnIsolatedDesktop $launch $log 20
    Assert-UnityShaderLog -Path $log
    $result=Join-Path $work 'result.json'
    if($state.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $result)){throw ('Cooking effect validation failed: '+$log)}
    if(-not (Get-Content -LiteralPath $result -Raw|ConvertFrom-Json).success){throw ('Cooking effect validation failed: '+$result)}
    Get-Content -LiteralPath $result
}finally{foreach($name in $names){[Environment]::SetEnvironmentVariable($name,$prior[$name])}}
