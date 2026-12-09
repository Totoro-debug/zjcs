param([Parameter(Mandatory)][string]$ProjectPath,[Parameter(Mandatory)][string]$Staging,[string]$Editor='D:/Tool/Unity/Editor/Unity.exe')
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
. (Join-Path $PSScriptRoot 'assert_unity_shader_log.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project -RequireRuntimeInputs
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object { $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/')) }).Count) { throw 'Do not stage into a running Unity project.' }
& python -B (Join-Path $PSScriptRoot 'prepare_gem_item_icon_controls.py') --check
if($LASTEXITCODE -ne 0){throw 'Gem icon source differs'}
$proof=Get-Content -LiteralPath (Join-Path $Staging 'gem-item-icon/source-manifest.json') -Raw | ConvertFrom-Json
$inputs=@{}
foreach($row in $proof.outputs){
    $source=Join-Path $repository $row.staged.path
    if((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash -ne $row.staged.sha256){throw 'Staged native gem bytes differ'}
    $relative=$row.path.Substring(6)
    $target=Join-Path $project $relative
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    Copy-Item -LiteralPath $source -Destination $target -Force
    $inputs[$relative]=$row.staged.sha256
}
foreach($name in @('ItemIconGem.cs','IGemItemIconServices.cs')){
    foreach($suffix in @('','.meta')){
        $relative='Assets/Game/Runtime/Official/ProfessionUI/'+$name+$suffix
        $source=Join-Path $repository ('unity/'+$relative)
        Copy-Item -LiteralPath $source -Destination (Join-Path $project $relative) -Force
        $inputs[$relative]=(Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
    }
}
$fixture=Join-Path $project 'Assets/Editor/GemItemIconValidation'
if(Test-Path -LiteralPath $fixture){throw 'Preserve the previous gem icon fixture before reuse'}
[void](New-Item -ItemType Directory -Path $fixture)
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/gem_item_icon_validation.cs') -Destination (Join-Path $fixture 'GemItemIconValidation.cs')
$references=@(Get-ChildItem -LiteralPath (Join-Path $project 'Assets/Game/Runtime') -Recurse -Filter '*.asmdef' -File | ForEach-Object { (Get-Content -LiteralPath $_.FullName -Raw | ConvertFrom-Json).name })
$references+=@('Zjcs.Validation.HomeCommon','Unity.ugui','Unity.TextMeshPro')
@{name='GemItemIconValidation';includePlatforms=@('Editor');references=@($references | Select-Object -Unique)} | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath (Join-Path $fixture 'GemItemIconValidation.asmdef') -Encoding utf8
foreach($file in Get-ChildItem -LiteralPath $fixture -Recurse -File){$inputs[$file.FullName.Substring($project.Length+1).Replace('\','/')]=(Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash}
$work=New-ZjcsValidationWorkspace -Name 'gem-item-icon-runtime'
$inputs | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $work 'source-inputs.json') -Encoding utf8
$prior=[Environment]::GetEnvironmentVariable('ZJCS_GEM_ICON_PROJECT')
try{
    $env:ZJCS_GEM_ICON_PROJECT=$project
    $log=Join-Path $work 'unity.log'
    $launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @('-muteAudio','-force-d3d11','-job-worker-count','2','-gc-helper-count','2','-projectPath',('"'+$project+'"'),'-executeMethod','GemItemIconValidation.Run','-logFile',('"'+$log+'"'))
    Write-Output ('Native gem icon verification: '+$work)
    $state=Wait-UnityOnIsolatedDesktop $launch $log -TimeoutMinutes 25
    Assert-UnityShaderLog -Path $log
    Assert-HomeValidationProject -Repository $repository -Project $project -RequireRuntimeInputs
    foreach($relative in $inputs.Keys){if((Get-FileHash -LiteralPath (Join-Path $project $relative) -Algorithm SHA256).Hash -ne $inputs[$relative]){throw ('Validated gem icon input changed: '+$relative)}}
    $result=Get-Content -LiteralPath (Join-Path $work 'result.json') -Raw | ConvertFrom-Json
    if($state.ExitCode -ne 0 -or -not $result.passed){throw ('Native gem icon verification failed: '+$result.error+' '+$work)}
    Write-Output ('GEM_ITEM_ICON_PASSED: '+$result.checks+' checks; '+$work)
}finally{[Environment]::SetEnvironmentVariable('ZJCS_GEM_ICON_PROJECT',$prior)}
