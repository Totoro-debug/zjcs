param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$AssetHead='HEAD',
    [switch]$Formula,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe',
    [string]$Python='D:/miniconda3/envs/comm/python.exe'
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if(@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'"|Where-Object {$_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))}).Count){throw 'Do not stage into a running source project.'}
$work=Join-Path $repository ('output/validation/cooking-detail-native-'+[guid]::NewGuid().ToString('N'))
[void](New-Item -ItemType Directory -Path $work)
@{format=1;repository=$repository;ownerPid=$PID}|ConvertTo-Json|Set-Content (Join-Path $work '.zjcs-validation.json') -Encoding utf8
$stageArguments=@('--project',$project,'--output',$work,'--asset-head',$AssetHead)
if($Formula){$stageArguments+='--formula'}
& $Python (Join-Path $PSScriptRoot 'prepare_cooking_detail_native_validation.py') @stageArguments
if($LASTEXITCODE -ne 0){throw 'Cooking detail native staging failed.'}
$names=@('ZJCS_VALIDATION_DIR','ZJCS_COOKING_DETAIL_OUTPUT','ZJCS_BATTLE_INPUT_AUTOMATION','ZJCS_COOKING_FORMULA_NATIVE');$prior=@{}
foreach($name in $names){$prior[$name]=[Environment]::GetEnvironmentVariable($name)}
try{
    $env:ZJCS_VALIDATION_DIR=Split-Path $project -Parent
    $env:ZJCS_COOKING_DETAIL_OUTPUT=$work;$env:ZJCS_BATTLE_INPUT_AUTOMATION='1'
    $env:ZJCS_COOKING_FORMULA_NATIVE=if($Formula){'1'}else{'0'}
    . (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
    . (Join-Path $PSScriptRoot 'assert_unity_shader_log.ps1')
    $log=Join-Path $work 'unity.log'
    $launch=Start-UnityOnIsolatedDesktop -Workspace (Split-Path $project -Parent) -Editor $Editor -ArgumentList @('-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','HomeCurrencyWindowsNativeValidation.Run','-logFile',('"'+$log+'"'))
    Write-Output ('COOKING_DETAIL_NATIVE_WORK: '+$work)
    $state=Wait-UnityOnIsolatedDesktop $launch $log 20
    Assert-UnityShaderLog -Path $log
    $result=Join-Path $work 'result.json'
    $marker=if($Formula){'COOKING_FORMULA_NATIVE_PASSED:'}else{'COOKING_DETAIL_NATIVE_PASSED:'}
    if($state.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $result) -or -not (Select-String -LiteralPath $log -SimpleMatch $marker)){throw ('Original cooking detail validation failed: '+$log)}
    if(-not (Get-Content -LiteralPath $result -Raw|ConvertFrom-Json).success){throw ('Original cooking detail validation failed: '+$result)}
    Get-Content -LiteralPath $result
}finally{foreach($name in $names){[Environment]::SetEnvironmentVariable($name,$prior[$name])}}
