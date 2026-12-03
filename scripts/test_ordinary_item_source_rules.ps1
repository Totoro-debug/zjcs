param(
    [Parameter(Mandatory)][string]$SourceWork,
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Python='D:/miniconda3/envs/comm/python.exe',
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe'
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$work=[IO.Path]::GetFullPath($SourceWork)
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if(-not $work.StartsWith((Join-Path $repository 'output/validation')+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase) -or
    -not (Test-Path -LiteralPath (Join-Path $work '.zjcs-validation.json'))){throw 'Use an owned validation directory.'}
if(@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count){throw 'Do not stage into a running source project.'}
& $Python (Join-Path $PSScriptRoot 'prepare_ordinary_item_source_rules.py') --check
if($LASTEXITCODE -ne 0){throw 'Original ordinary-source rules differ.'}
& $Python (Join-Path $PSScriptRoot 'prepare_ordinary_item_source_reference.py') --work $work
if($LASTEXITCODE -ne 0){throw 'Original ordinary-source reference preparation failed.'}
$inputs=@{}
$folder=Join-Path $repository 'unity/Assets/Game/Runtime/Official/ItemSources'
foreach($file in Get-ChildItem -LiteralPath $folder -File){
    $relative=$file.FullName.Substring($repository.Length+1).Replace('\','/')
    $hash=(Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    $target=Join-Path $project $relative.Substring(6)
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    Copy-Item -LiteralPath $file.FullName -Destination $target -Force
    if((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $hash){throw 'Source changed while staging.'}
    $inputs[$relative]=$hash
}
$fixture=Join-Path $project 'Assets/Editor/OrdinarySourceRulesValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $work 'OriginalOrdinaryItemSourceRules.cs') -Destination $fixture -Force
$test=Join-Path $PSScriptRoot 'fixtures/ordinary_item_source_rules_validation.cs'
Copy-Item -LiteralPath $test -Destination (Join-Path $fixture 'OrdinaryItemSourceRulesValidation.cs') -Force
$inputs['scripts/fixtures/ordinary_item_source_rules_validation.cs']=(Get-FileHash -LiteralPath $test -Algorithm SHA256).Hash.ToLowerInvariant()
@{name='Zjcs.Validation.OrdinarySourceRules';includePlatforms=@('Editor');references=@('Zjcs.Official.ItemSources')} |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $fixture 'OrdinarySourceRulesValidation.asmdef') -Encoding utf8
$inputs|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $work 'staged-source.json') -Encoding utf8
$previous=$env:ZJCS_ORDINARY_SOURCE_RULES_OUTPUT
try{
    $env:ZJCS_ORDINARY_SOURCE_RULES_OUTPUT=$work
    $log=Join-Path $work ('unity-'+[guid]::NewGuid().ToString('N')+'.log')
    $log|Set-Content -LiteralPath (Join-Path $work 'current-unity-log.txt') -Encoding utf8
    $result=Join-Path $work 'ordinary-source-rules-result.json'
    if(Test-Path -LiteralPath $result){Remove-Item -LiteralPath $result}
    $process=Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
        '-batchmode','-nographics','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','Zjcs.Validation.OrdinarySources.OrdinaryItemSourceRulesValidation.Run','-logFile',('"'+$log+'"'))
    $process.PriorityClass='BelowNormal'
}finally{$env:ZJCS_ORDINARY_SOURCE_RULES_OUTPUT=$previous}
Write-Output ('Ordinary source rules PID '+$process.Id)
$deadline=[DateTime]::UtcNow.AddMinutes(15)
while(-not $process.WaitForExit(10000)){
    (Get-Item -LiteralPath $work).LastWriteTime=Get-Date
    if([DateTime]::UtcNow -gt $deadline -or ((Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -Pattern 'error CS[0-9]+:|Assembly has duplicate references:' -Quiet))){
        Stop-Process -Id $process.Id
        throw ('Ordinary source rules compile failed: '+$log)
    }
}
$process.Refresh()
if($process.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $result) -or -not (Select-String -LiteralPath $log -SimpleMatch 'ORDINARY_SOURCE_RULES_RUNTIME_PASSED:' -Quiet)){
    throw ('Ordinary source rules verification failed: '+$log)
}
Write-Output 'ORDINARY_SOURCE_RULES_RUNTIME_PASSED'
