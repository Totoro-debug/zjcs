param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe',
    [ValidateRange(1,120)][int]$TimeoutMinutes=30
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if(@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'"|Where-Object{$_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))}).Count){throw 'Stop the validation editor before staging.'}
$receipt=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-condition-notices-source-manifest.json') -Raw|ConvertFrom-Json
$files=@($receipt.outputs.PSObject.Properties.Name)
$files+=@('unity/Assets/Game/Runtime/Offline/HomeUI/OfflineHomeNoticeFactory.cs','unity/Assets/Game/Runtime/Offline/HomeUI/OfflineHomeNoticeFactory.cs.meta',
    'unity/Assets/Game/Runtime/Offline/HomeUI/Zjcs.Offline.HomeUI.asmdef','unity/Assets/Game/Runtime/Presentation/Home/HomeFeatureRuntime.cs',
    'unity/Assets/Game/Runtime/Presentation/Home/HomeFeatureRuntime.Cart.cs','unity/Assets/Game/Runtime/Presentation/Home/HomeFeatureRuntime.NativeStorage.cs',
    'unity/Assets/Game/Runtime/Presentation/Home/OfflineHomeCartServices.cs','unity/Assets/Game/Runtime/Presentation/Home/OfflineHomeCartWindows.cs')
$bed=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/home-bed-native-source-manifest.json') -Raw|ConvertFrom-Json
foreach($entry in $bed.outputs.PSObject.Properties){
    if((Get-FileHash -LiteralPath (Join-Path $repository $entry.Name) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value){throw ('Changed original native notice dependency: '+$entry.Name)}
}
$files+=@($bed.outputs.PSObject.Properties.Name)
$files+=@(Get-ChildItem -LiteralPath (Join-Path $repository 'unity/Assets/TextMesh Pro') -Recurse -File|ForEach-Object{$_.FullName.Substring($repository.Length+1).Replace('\','/')})
$files+=@('unity/Assets/TextMesh Pro.meta')
$files+=@(Get-ChildItem -LiteralPath (Join-Path $repository 'unity/Assets/Game/Runtime/Official/World/NativeWater/Shaders') -Recurse -File|ForEach-Object{$_.FullName.Substring($repository.Length+1).Replace('\','/')})
$files+=@('unity/Assets/Game/Runtime/Official/World/NativeWater/Shaders.meta')
$files+=@(
    'unity/Assets/Official/Partners/UI/Card/TextMesh Pro/Assets/Fonts & Materials/FZY4K SDF - dynamic_0.asset',
    'unity/Assets/Official/Partners/UI/Card/TextMesh Pro/Assets/Fonts & Materials/FZY4K SDF - dynamic_0.asset.meta',
    'unity/Assets/Official/Partners/UI/Card/TextMesh Pro/Assets/Fonts & Materials/FZY4K SDF Material_2.mat',
    'unity/Assets/Official/Partners/UI/Card/TextMesh Pro/Assets/Fonts & Materials/FZY4K SDF Material_2.mat.meta',
    'unity/Assets/Official/Partners/UI/Card/Converted/f2e1ff40e17239bc.shader',
    'unity/Assets/Official/Partners/UI/Card/Converted/f2e1ff40e17239bc.shader.meta',
    'unity/Assets/Official/Partners/UI/Card/Converted/ac573a40fda4c096.asset',
    'unity/Assets/Official/Partners/UI/Card/Converted/ac573a40fda4c096.asset.meta')
$hashes=@{}
$committedAtlas='unity/Assets/Official/Partners/UI/Card/Converted/ac573a40fda4c096.asset'
$fontRevision=(& git -C $repository rev-parse HEAD).Trim()
foreach($relative in $files){
    if(-not $relative.StartsWith('unity/')){throw 'Unexpected native notice runtime output.'}
    $source=Join-Path $repository $relative
    if($relative -eq $committedAtlas){
        $target=Join-Path $project $relative.Substring(6)
        & python -c 'import pathlib,subprocess,sys; p=pathlib.Path(sys.argv[4]); p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(subprocess.check_output(["git","-C",sys.argv[1],"show",sys.argv[2]+":"+sys.argv[3]]))' $repository $fontRevision $relative $target
        if($LASTEXITCODE -ne 0){throw 'Failed to restore the committed native font atlas.'}
        $hashes[$relative]=(Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash
        continue
    }
    $hashes[$relative]=(Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
    $target=Join-Path $project $relative.Substring(6)
    if(-not (Test-Path -LiteralPath $target) -or (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -ne $hashes[$relative]){
        [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force);Copy-Item -LiteralPath $source -Destination $target -Force
    }
}
foreach($obsolete in @('Assets/Game/Runtime/Presentation/Home/HomeFurnitureConditionNotice.cs','Assets/Game/Runtime/Presentation/Home/HomeFurnitureConditionNotice.cs.meta')){
    $legacy=Join-Path $project $obsolete
    if(Test-Path -LiteralPath $legacy){Remove-Item -LiteralPath $legacy}
}
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_isolated_desktop.ps1')
$work=New-ZjcsValidationWorkspace -Name 'home-condition-notices'
$fixture=Join-Path $project 'Assets/Editor/HomeConditionNoticesValidation'
[void](New-Item -ItemType Directory -Path $fixture -Force)
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/home_condition_notices_validation.cs') -Destination (Join-Path $fixture 'HomeConditionNoticesValidation.cs') -Force
@{output=$work;rules=(Join-Path $repository 'unity/Assets/Official/Home/home-rules-current.json');notices=(Join-Path $repository 'unity/Assets/Game/Resources/Home/home-condition-notices.json')}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $fixture 'source.json') -Encoding utf8
@{name='HomeConditionNoticesValidation';includePlatforms=@('Editor');references=@('Zjcs.Offline.Home','Zjcs.Offline.HomeUI','Zjcs.Offline.HomeNativeAssets',
    'Zjcs.Official.HomeConditionNotices','Zjcs.Official.HomeConditions','Zjcs.Official.HomeFurniture','Zjcs.Official.HomeUI','Zjcs.Official.Partners',
    'Zjcs.Official.WorldUI','Zjcs.Official.ProfessionUI','Zjcs.Presentation.Home','Zjcs.Official.World.MainlineMiniMapHud',
    'Zjcs.Official.World.NativeLabelUI','Zjcs.Official.World.NativeMap13Labels',
    'Zjcs.Offline.ProfessionUI',
    'Unity.TextMeshPro','Unity.Newtonsoft.Json')}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $fixture 'HomeConditionNoticesValidation.asmdef') -Encoding utf8
$log=Join-Path $work 'unity.log'
$launch=Start-UnityOnIsolatedDesktop -Workspace $work -Editor $Editor -ArgumentList @('-batchmode','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
    '-force-d3d11','-screen-width','608','-screen-height','1080','-projectPath',('"'+$project+'"'),'-executeMethod','HomeConditionNoticesValidation.Run','-logFile',('"'+$log+'"'))
Write-Output ('Original condition-notice log: '+$log)
$state=Wait-UnityOnIsolatedDesktop $launch $log -TimeoutMinutes $TimeoutMinutes
foreach($relative in $files){if((Get-FileHash -LiteralPath (Join-Path $project $relative.Substring(6)) -Algorithm SHA256).Hash -ne $hashes[$relative]){throw ('Validated source changed: '+$relative)}}
if($state.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -Pattern '^HOME_CONDITION_NOTICES_PASSED:' -Quiet)){throw ('Original native condition notices failed: '+$log)}
Write-Output 'HOME_CONDITION_NOTICES_PASSED'
