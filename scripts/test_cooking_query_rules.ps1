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
$validationRoot=Join-Path $repository 'output/validation'
$work=if($PreparedWork){[IO.Path]::GetFullPath($PreparedWork)}else{Join-Path $validationRoot ('cooking-query-rules-'+[guid]::NewGuid().ToString('N'))}
if((Split-Path $work -Parent) -ne [IO.Path]::GetFullPath($validationRoot)){throw 'Use an owned workspace directly under output/validation.'}
if(Test-Path -LiteralPath $work){
    $marker=Get-Content -LiteralPath (Join-Path $work '.zjcs-validation.json') -Raw|ConvertFrom-Json
    if([IO.Path]::GetFullPath($marker.repository) -ne $repository){throw 'The validation workspace belongs to another repository.'}
}else{[void](New-Item -ItemType Directory -Path $work);@{format=1;repository=$repository;ownerPid=$PID}|ConvertTo-Json|Set-Content (Join-Path $work '.zjcs-validation.json') -Encoding utf8}
& $Python (Join-Path $PSScriptRoot 'prepare_cooking_query_rules.py') --reference-work $work
if($LASTEXITCODE -ne 0){throw 'Cooking query source verification failed.'}
$paths=@('unity/Assets/Game/Runtime/Official/Cooking.meta')
$paths+=Get-ChildItem -LiteralPath (Join-Path $repository 'unity/Assets/Game/Runtime/Official/Cooking') -File|ForEach-Object {$_.FullName.Substring($repository.Length+1).Replace('\','/')}
foreach($name in @('Offline/Cooking/OfflineCookingService.cs','Offline/Cooking/OfficialCookingCatalog.cs','Offline/Cooking/Zjcs.Offline.Cooking.asmdef',
    'Offline/Progression/OfflineCookingUseHistory.cs','Offline/BagItemQueries/OfflineBagItemQueries.cs','Offline/BagItemQueries/Zjcs.Offline.BagItemQueries.asmdef')){
    $paths+='unity/Assets/Game/Runtime/'+$name;$paths+='unity/Assets/Game/Runtime/'+$name+'.meta'
}
foreach($name in @('cooking.json','ui.json')){$paths+='unity/Assets/StreamingAssets/Cooking/'+$name;$paths+='unity/Assets/StreamingAssets/Cooking/'+$name+'.meta'}
$proof=@{}
foreach($relative in $paths){
    $source=Join-Path $repository $relative;$target=Join-Path $project $relative.Substring(6)
    [void](New-Item -ItemType Directory -Path (Split-Path $target -Parent) -Force)
    $expected=(Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant();Copy-Item -LiteralPath $source -Destination $target -Force
    if((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected){throw ('Cooking source staging differs: '+$relative)}
    $proof[$relative]=$expected
}
$fixture=Join-Path $project 'Assets/Editor/CookingQueryRulesValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $work 'CookingQueryReference.cs') -Destination (Join-Path $fixture 'CookingQueryReference.cs') -Force
$sourceFixture=Join-Path $PSScriptRoot 'fixtures/cooking_query_rules_validation.cs';Copy-Item -LiteralPath $sourceFixture -Destination (Join-Path $fixture 'CookingQueryRulesValidation.cs') -Force
$proof['scripts/fixtures/cooking_query_rules_validation.cs']=(Get-FileHash -LiteralPath $sourceFixture -Algorithm SHA256).Hash.ToLowerInvariant()
@{name='CookingQueryRulesValidation';includePlatforms=@('Editor');references=@('Zjcs.Official.Cooking','Zjcs.Offline.Cooking','Zjcs.Offline.Progression','Zjcs.Offline.State','Zjcs.Offline.CharacterCreation')}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $fixture 'CookingQueryRulesValidation.asmdef') -Encoding utf8
$proof|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $work 'staged-source.json') -Encoding utf8
$names=@('ZJCS_COOKING_QUERY_PROJECT','ZJCS_COOKING_QUERY_OUTPUT','ZJCS_BATTLE_INPUT_AUTOMATION');$prior=@{}
foreach($name in $names){$prior[$name]=[Environment]::GetEnvironmentVariable($name)}
try{
    $env:ZJCS_COOKING_QUERY_PROJECT=$project;$env:ZJCS_COOKING_QUERY_OUTPUT=$work;$env:ZJCS_BATTLE_INPUT_AUTOMATION='1'
    . (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
    . (Join-Path $PSScriptRoot 'assert_unity_shader_log.ps1')
    $log=Join-Path $work 'unity.log'
    $launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @('-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','CookingQueryRulesValidation.Run','-logFile',('"'+$log+'"'))
    Write-Output ('COOKING_QUERY_WORK: '+$work)
    $state=Wait-UnityOnIsolatedDesktop $launch $log 20
    Assert-UnityShaderLog -Path $log
    $result=Join-Path $work 'result.json'
    if($state.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $result)){throw ('Cooking query validation failed: '+$log)}
    if(-not (Get-Content -LiteralPath $result -Raw|ConvertFrom-Json).success){throw ('Cooking query validation failed: '+$result)}
    Get-Content -LiteralPath $result
}finally{foreach($name in $names){[Environment]::SetEnvironmentVariable($name,$prior[$name])}}
