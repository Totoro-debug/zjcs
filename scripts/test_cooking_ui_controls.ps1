param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$NativeWork='',
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe',
    [string]$Python='D:/miniconda3/envs/comm/python.exe'
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$currentSource=(Get-Content -LiteralPath (Join-Path $repository 'official-source.json') -Raw|ConvertFrom-Json).active
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if(@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'"|Where-Object {$_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))}).Count){throw 'Do not stage into a running source project.'}
& $Python (Join-Path $PSScriptRoot 'prepare_cooking_ui_controls.py') --check
if($LASTEXITCODE -ne 0){throw 'Original cooking controller provenance differs.'}
& $Python (Join-Path $PSScriptRoot 'prepare_cooking_view_services.py') --check
if($LASTEXITCODE -ne 0){throw 'Original cooking service contracts differ.'}
$validationRoot=[IO.Path]::GetFullPath((Join-Path $repository 'output/validation'))
$installed=-not $NativeWork
if($installed){
    $receipt=Join-Path $repository 'assets/reference/cooking-native-assets-source-manifest.json'
}else{
    $native=[IO.Path]::GetFullPath($NativeWork)
    if((Split-Path $native -Parent) -ne $validationRoot){throw 'Use the owned cooking native stage.'}
    $receipt=Join-Path $native 'source-manifest.json'
}
$record=Get-Content -LiteralPath $receipt -Raw|ConvertFrom-Json
if($record.manifest -ne $currentSource){throw 'Use the fixed-source cooking native resources.'}
& $Python (Join-Path $PSScriptRoot 'verify_home_native_inputs.py') $receipt
if($LASTEXITCODE -ne 0){throw 'Original cooking native inputs differ.'}
$work=Join-Path $validationRoot ('cooking-ui-controls-'+[guid]::NewGuid().ToString('N'))
[void](New-Item -ItemType Directory -Path $work)
@{format=1;repository=$repository;ownerPid=$PID}|ConvertTo-Json|Set-Content (Join-Path $work '.zjcs-validation.json') -Encoding utf8
$proof=@{}
$paths=@('unity/Assets/Game/Runtime/Official/CookingUI.meta')
$paths+=Get-ChildItem -LiteralPath (Join-Path $repository 'unity/Assets/Game/Runtime/Official/CookingUI') -File|ForEach-Object {$_.FullName.Substring($repository.Length+1).Replace('\','/')}
$paths+='unity/Assets/Game/Runtime/Offline/CookingUI.meta'
$paths+=Get-ChildItem -LiteralPath (Join-Path $repository 'unity/Assets/Game/Runtime/Offline/CookingUI') -File|ForEach-Object {$_.FullName.Substring($repository.Length+1).Replace('\','/')}
foreach($relative in @('ProfessionUI/ProfessionItemIconReuse.cs','EquipmentUI/LoopScrollRecyclable.cs','EquipmentUI/ILoopScrollItemRecyclable.cs')){
    $paths+='unity/Assets/Game/Runtime/Official/'+$relative;$paths+='unity/Assets/Game/Runtime/Official/'+$relative+'.meta'
}
foreach($relative in $paths){
    $source=Join-Path $repository $relative;$target=Join-Path $project $relative.Substring(6)
    [void](New-Item -ItemType Directory -Path (Split-Path $target -Parent) -Force)
    $expected=(Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant()
    Copy-Item -LiteralPath $source -Destination $target -Force
    if((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected){throw ('Cooking control staging differs: '+$relative)}
    $proof[$relative]=$expected
}
foreach($relative in @('Offline/ProfessionUI/OfflineNativeInventoryView.cs','Offline/ProfessionUI/OfflineNativeInventoryView.cs.meta',
    'Offline/ProfessionUI/OfflineInactiveUiFactory.cs','Offline/ProfessionUI/OfflineInactiveUiFactory.cs.meta',
    'Offline/Cooking/OfflineCookingService.cs','Offline/Cooking/OfflineCookingService.cs.meta')){
    $key='unity/Assets/Game/Runtime/'+$relative;$source=Join-Path $repository $key;$target=Join-Path $project ('Assets/Game/Runtime/'+$relative)
    Copy-Item -LiteralPath $source -Destination $target -Force
    $expected=(Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant()
    if((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected){throw ('Shared cooking inventory stage differs: '+$relative)}
    $proof[$key]=$expected
}
$entries=if($installed){$record.outputs.PSObject.Properties}else{$record.staged_outputs.PSObject.Properties}
foreach($entry in $entries){
    if($installed){
        if(-not $entry.Name.StartsWith('unity/Assets/')){throw 'Installed cooking asset escapes Assets.'}
        $source=Join-Path $repository $entry.Name;$target=Join-Path $project $entry.Name.Substring(6)
    }else{
        $source=Join-Path (Join-Path $repository $record.staged) $entry.Name
        $target=Join-Path (Join-Path $project 'Assets/Game/Resources/Cooking/Native') $entry.Name
    }
    if((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value){throw ('Cooking native stage differs: '+$entry.Name)}
    [void](New-Item -ItemType Directory -Path (Split-Path $target -Parent) -Force)
    if((Test-Path -LiteralPath $target) -and (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value){throw ('Preserve another native cooking asset: '+$target)}
    Copy-Item -LiteralPath $source -Destination $target -Force
    if((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value){throw ('Cooking native installation differs: '+$entry.Name)}
}
$fixture=Join-Path $project 'Assets/Editor/CookingUIControlsValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
$sourceFixture=Join-Path $PSScriptRoot 'fixtures/cooking_ui_controls_validation.cs'
Copy-Item -LiteralPath $sourceFixture -Destination (Join-Path $fixture 'CookingUIControlsValidation.cs') -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/cooking_view_services_validation.cs') -Destination (Join-Path $fixture 'CookingViewServicesValidation.cs') -Force
$proof['scripts/fixtures/cooking_view_services_validation.cs']=(Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'fixtures/cooking_view_services_validation.cs') -Algorithm SHA256).Hash.ToLowerInvariant()
$proof['scripts/fixtures/cooking_ui_controls_validation.cs']=(Get-FileHash -LiteralPath $sourceFixture -Algorithm SHA256).Hash.ToLowerInvariant()
@{name='CookingUIControlsValidation';includePlatforms=@('Editor');references=@('Zjcs.Offline.CharacterCreation','Zjcs.Offline.State','Zjcs.Offline.Progression','Zjcs.Official.ItemMergeUI','Zjcs.Official.TreasurePanelData','Zjcs.Official.CookingUI','Zjcs.Official.ItemDetailUI','Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI','Zjcs.Official.HomeCountControlsUI','Zjcs.Offline.CookingUI','Zjcs.Offline.Cooking','Zjcs.Offline.ItemMergeUI','Zjcs.Offline.ProfessionUI','Unity.ugui','Unity.TextMeshPro')}|ConvertTo-Json|Set-Content (Join-Path $fixture 'CookingUIControlsValidation.asmdef') -Encoding utf8
$proof|ConvertTo-Json|Set-Content (Join-Path $work 'staged-source.json') -Encoding utf8
$names=@('ZJCS_COOKING_UI_PROJECT','ZJCS_COOKING_UI_OUTPUT','ZJCS_BATTLE_INPUT_AUTOMATION');$prior=@{}
foreach($name in $names){$prior[$name]=[Environment]::GetEnvironmentVariable($name)}
try{
    $env:ZJCS_COOKING_UI_PROJECT=$project;$env:ZJCS_COOKING_UI_OUTPUT=$work;$env:ZJCS_BATTLE_INPUT_AUTOMATION='1'
    . (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
    . (Join-Path $PSScriptRoot 'assert_unity_shader_log.ps1')
    $log=Join-Path $work 'unity.log'
    $launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @('-batchmode','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod','CookingUIControlsValidation.Run','-logFile',('"'+$log+'"'))
    Write-Output ('COOKING_UI_CONTROLS_WORK: '+$work)
    $state=Wait-UnityOnIsolatedDesktop $launch $log 20
    Assert-UnityShaderLog -Path $log
    $result=Join-Path $work 'result.json'
    if($state.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $result)){throw ('Original cooking control validation failed: '+$log)}
    if(-not (Get-Content -LiteralPath $result -Raw|ConvertFrom-Json).success){throw ('Original cooking control validation failed: '+$result)}
    Get-Content -LiteralPath $result
}finally{foreach($name in $names){[Environment]::SetEnvironmentVariable($name,$prior[$name])}}
