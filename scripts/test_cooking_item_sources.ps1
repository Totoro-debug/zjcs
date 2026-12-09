param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [Parameter(Mandatory)][string]$SourceWork,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe'
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$project=[IO.Path]::GetFullPath($ProjectPath)
$work=[IO.Path]::GetFullPath($SourceWork)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if([IO.Directory]::GetParent($work).FullName -ne [IO.Path]::GetFullPath((Join-Path $repository 'output/validation')) -or -not (Test-Path -LiteralPath (Join-Path $work '.zjcs-validation.json'))){throw 'Use an owned cooking-source workspace.'}
if(@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {$_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))}).Count){throw 'Do not stage into a running validation project.'}
python (Join-Path $PSScriptRoot 'prepare_cooking_item_sources.py') --check --reference-work $work
if($LASTEXITCODE -ne 0){throw 'Original cooking-source projection differs.'}
python (Join-Path $PSScriptRoot 'prepare_cooking_source_reference.py') --work $work
if($LASTEXITCODE -ne 0){throw 'Original cooking-source reference preparation failed.'}
python (Join-Path $PSScriptRoot 'prepare_nation_shop_source_rules.py') --check
if($LASTEXITCODE -ne 0){throw 'Original merchant source rules differ.'}
$fixture=Join-Path $project 'Assets/Editor/CookingItemSourceValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $work 'OriginalCookingItemSources.cs') -Destination $fixture -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/cooking_item_sources_validation.cs') -Destination (Join-Path $fixture 'CookingItemSourceValidation.cs') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/cooking_merchant_sources_validation.cs') -Destination (Join-Path $fixture 'CookingMerchantSourcesValidation.cs') -Force
@{name='Zjcs.Validation.CookingItemSources';includePlatforms=@('Editor');references=@('Zjcs.Offline.CookingUI','Zjcs.Offline.ProfessionUI','Zjcs.Offline.Progression','Zjcs.Official.ItemSources','Zjcs.Offline.CharacterCreation','Zjcs.Offline.Commerce','Zjcs.Offline.State','Unity.Newtonsoft.Json')}|ConvertTo-Json|Set-Content (Join-Path $fixture 'CookingItemSources.asmdef') -Encoding utf8
python -c "import sys;from pathlib import Path;sys.path.insert(0,str(Path('scripts').resolve()));from validation_assemblies import stage_runtime_modules;stage_runtime_modules(Path(sys.argv[1]),Path('unity/Assets/Game/Runtime').resolve(),{'Zjcs.Offline.CookingUI','Zjcs.Offline.CharacterCreation'})" $project
if($LASTEXITCODE -ne 0){throw 'Cooking source runtime staging failed.'}
foreach($name in @('cooking-item-sources-current.json','cooking-item-sources-current.json.meta')){
    Copy-Item -LiteralPath (Join-Path $repository ('unity/Assets/Game/Resources/Cooking/'+$name)) -Destination (Join-Path $project ('Assets/Game/Resources/Cooking/'+$name)) -Force
}
python -c "import sys,json,hashlib;from pathlib import Path;project,work=map(Path,sys.argv[1:]);root=Path.cwd();files=[root/'scripts/fixtures/cooking_item_sources_validation.cs',root/'scripts/fixtures/cooking_merchant_sources_validation.cs',root/'scripts/fixtures/cooking_source_reference_ports.cs',root/'scripts/prepare_cooking_source_reference.py',root/'scripts/prepare_cooking_item_sources.py'];record={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files};record.update({('unity/'+p.relative_to(project).as_posix()):hashlib.sha256(p.read_bytes()).hexdigest() for pattern in ('Assets/Game/Runtime/**/*.cs','Assets/Game/Runtime/**/*.asmdef','Assets/Game/Resources/Cooking/cooking-item-sources-current.json') for p in project.glob(pattern)});(work/'staged-source.json').write_text(json.dumps(record,indent=2),encoding='utf8')" $project $work
if($LASTEXITCODE -ne 0){throw 'Cooking source staging receipt failed.'}
$prior=[Environment]::GetEnvironmentVariable('ZJCS_COOKING_SOURCE_OUTPUT')
try{
    $env:ZJCS_COOKING_SOURCE_OUTPUT=$work
    . (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
    $log=Join-Path $work ('cooking-item-sources-'+[guid]::NewGuid().ToString('N')+'.log')
    $launch=Start-UnityOnIsolatedDesktop -Workspace (Split-Path $project -Parent) -Editor $Editor -ArgumentList @('-batchmode','-nographics','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','CookingItemSourceValidation.Run','-logFile',('"'+$log+'"'))
    Write-Output ('COOKING_ITEM_SOURCES_WORK: '+$work)
    $state=Wait-UnityOnIsolatedDesktop $launch $log 20
    if($state.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch 'COOKING_ITEM_SOURCES_PASSED:')){throw ('Cooking item source comparison failed: '+$log)}
    Get-Content -LiteralPath (Join-Path $work 'result.json')
}finally{[Environment]::SetEnvironmentVariable('ZJCS_COOKING_SOURCE_OUTPUT',$prior)}
