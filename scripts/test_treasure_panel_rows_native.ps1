param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [ValidateSet('Rows','Data','Locale','Set','Element','Tab')][string]$Scope='Rows',
    [switch]$IncludeWindowImport,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe',
    [string]$Python='D:/miniconda3/envs/comm/python.exe'
)
$ErrorActionPreference='Stop'
if($IncludeWindowImport -and $Scope -ne 'Tab'){throw 'Whole-window import checks extend the element-page regression scope.'}
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if(@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'"|Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count){throw 'Do not stage into a running source project.'}
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
$work=New-ZjcsValidationWorkspace -Name ('treasure-panel-'+$Scope.ToLowerInvariant())
$stageLog=Join-Path $work 'stage.log'
$stageError=Join-Path $work 'stage.err'
$stageArguments=@('-NoLogo','-NoProfile','-NonInteractive','-File',('"'+(Join-Path $PSScriptRoot 'test_treasure_promote_native.ps1')+'"'),
    '-ProjectPath',('"'+$project+'"'),'-PreparedWork',('"'+$work+'"'),'-StageOnly','-Editor',('"'+$Editor+'"'),'-Python',('"'+$Python+'"'))
# The large dependency receipts belong to the staging worker and are fully released before Unity starts.
$stage=Start-Process -FilePath (Join-Path $PSHOME 'pwsh.exe') -ArgumentList $stageArguments -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput $stageLog -RedirectStandardError $stageError
$stage.PriorityClass='BelowNormal'
while(-not $stage.WaitForExit(10000)){(Get-Item -LiteralPath $work).LastWriteTime=Get-Date}
$stage.Refresh()
if($stage.ExitCode -ne 0){throw ('Original dependency staging failed: '+$stageError)}
Get-Content -LiteralPath $stageLog -Tail 3 | Write-Output
& $Python (Join-Path $PSScriptRoot 'prepare_treasure_panel_controls.py') --check
if($LASTEXITCODE -ne 0){throw 'Original treasure row controllers differ.'}
& $Python (Join-Path $PSScriptRoot 'prepare_item_filter_list.py') --check
if($LASTEXITCODE -ne 0){throw 'Original layered-list dependencies differ.'}
$wanted=@{}
$receipts=@('treasure-panel-controls','treasure-panel-native','item-filter-list','multi-loop-scroll')
if($Scope -ne 'Rows'){
    & $Python (Join-Path $PSScriptRoot 'prepare_treasure_panel_data.py') --check
    if($LASTEXITCODE -ne 0){throw 'Original treasure list data differs.'}
    $receipts+='treasure-panel-data'
}
if($Scope -in @('Element','Tab')){
    & $Python (Join-Path $PSScriptRoot 'prepare_treasure_element_list.py') --check
    if($LASTEXITCODE -ne 0){throw 'Original element-list operations differ.'}
    $receipts+='treasure-element-list'
}
if($Scope -eq 'Tab'){
    & $Python (Join-Path $PSScriptRoot 'prepare_treasure_element_tab.py') --check
    if($LASTEXITCODE -ne 0){throw 'Original element page differs.'}
    $receipts+=@('treasure-element-tab','treasure-element-native','treasure-slots')
    if($IncludeWindowImport){
        & $Python (Join-Path $PSScriptRoot 'prepare_treasure_window.py') --check
        if($LASTEXITCODE -ne 0){throw 'Original window controllers differ.'}
        $receipts+=@('treasure-window','treasure-window-native')
    }
    $relative='unity/Assets/Game/Runtime/Offline/TreasureUI/Zjcs.Offline.TreasureUI.asmdef'
    $wanted[$relative]=(Get-FileHash -LiteralPath (Join-Path $repository $relative) -Algorithm SHA256).Hash.ToLowerInvariant()
}
foreach($name in $receipts){
    $receipt=Get-Content -LiteralPath (Join-Path $repository ('assets/reference/'+$name+'-source-manifest.json')) -Raw|ConvertFrom-Json
    foreach($groupName in @('outputs','reused','shared_core')){
        $group=$receipt.$groupName
        if($null -ne $group){foreach($entry in $group.PSObject.Properties){
            if($entry.Name.StartsWith('unity/')){$wanted[$entry.Name]=$entry.Value}
        }}
    }
}
$native=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/treasure-panel-native-source-manifest.json') -Raw|ConvertFrom-Json
foreach($script in $native.native_scripts.PSObject.Properties){
    # The receipt records conversion-time bindings; current verified controller outputs take precedence.
    foreach($suffix in @('','.meta')){
        $relative=$script.Value.path+$suffix
        if(-not $wanted.ContainsKey($relative)){$wanted[$relative]=(Get-FileHash -LiteralPath (Join-Path $repository $relative) -Algorithm SHA256).Hash.ToLowerInvariant()}
    }
}
if($Scope -eq 'Tab'){
    $elementNative=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/treasure-element-native-source-manifest.json') -Raw|ConvertFrom-Json
    foreach($script in $elementNative.native_scripts.PSObject.Properties){foreach($suffix in @('','.meta')){
        $relative=$script.Value.path+$suffix
        if(-not $wanted.ContainsKey($relative)){$wanted[$relative]=(Get-FileHash -LiteralPath (Join-Path $repository $relative) -Algorithm SHA256).Hash.ToLowerInvariant()}
    }}
    if($IncludeWindowImport){
        $windowNative=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/treasure-window-native-source-manifest.json') -Raw|ConvertFrom-Json
        foreach($script in $windowNative.native_scripts.PSObject.Properties){foreach($suffix in @('','.meta')){
            $relative=$script.Value.path+$suffix
            if(-not $wanted.ContainsKey($relative)){$wanted[$relative]=(Get-FileHash -LiteralPath (Join-Path $repository $relative) -Algorithm SHA256).Hash.ToLowerInvariant()}
        }}
    }
}
if($Scope -in @('Set','Element','Tab')){
    $stems=@('Offline/TreasureUI/OfflineTreasureSetServices','Offline/TreasureUI/OfflineTreasurePieceServices','Official/TreasurePromoteUI/ITreasurePieceServices')
    if($Scope -in @('Element','Tab')){$stems+='Offline/TreasureUI/OfflineTreasureElementListServices'}
    if($Scope -eq 'Tab'){$stems+=@('Offline/TreasureUI/OfflineTreasureElementTabServices','Offline/TreasureUI/OfflineTreasurePanelBinding','Offline/TreasureUI/OfflineTreasureSlotsPanel','Official/HomeHudUI/HomeHudResourceScope')}
    if($IncludeWindowImport){$stems+=@('Offline/TreasureUI/OfflineTreasureWindowServices','Offline/TreasureUI/OfflineTreasureWindowView')}
    foreach($stem in $stems){
        foreach($suffix in @('.cs','.cs.meta')){
            $relative='unity/Assets/Game/Runtime/'+$stem+$suffix
            $wanted[$relative]=(Get-FileHash -LiteralPath (Join-Path $repository $relative) -Algorithm SHA256).Hash.ToLowerInvariant()
        }
    }
}
foreach($entry in $wanted.GetEnumerator()){
    $source=Join-Path $repository $entry.Key
    $target=[IO.Path]::GetFullPath((Join-Path $project $entry.Key.Substring(6)))
    if(-not $target.StartsWith($project+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)){throw 'Row input escapes isolated project.'}
    if((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value){throw ('Original row input changed: '+$entry.Key)}
    [void](New-Item -ItemType Directory -Path (Split-Path $target) -Force)
    Copy-Item -LiteralPath $source -Destination $target -Force
    if((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value){throw 'Row input changed while staging.'}
}
$wanted|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $work 'row-source-inputs.json') -Encoding utf8
$fixtureArguments=@('--project',$project,'--work',$work)
if($Scope -eq 'Data'){$fixtureArguments+='--data'}
if($Scope -eq 'Locale'){$fixtureArguments+='--locale'}
if($Scope -in @('Set','Element','Tab')){
    if($Scope -eq 'Element'){$fixtureArguments+='--element'}
    if($Scope -eq 'Tab'){$fixtureArguments+='--tab'}
    if($IncludeWindowImport){$fixtureArguments+='--window-import'}
    & $Python (Join-Path $PSScriptRoot 'prepare_treasure_set_validation.py') @fixtureArguments
}else{
    & $Python (Join-Path $PSScriptRoot 'prepare_treasure_panel_validation.py') @fixtureArguments
}
if($LASTEXITCODE -ne 0){throw 'Original row fixture preparation failed.'}
$wanted=$null;$native=$null;$elementNative=$null;$windowNative=$null;$receipt=$null;$entry=$null;$script=$null
[GC]::Collect([GC]::MaxGeneration,[GCCollectionMode]::Forced,$true,$true)
[GC]::WaitForPendingFinalizers()
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
$names=@('ZJCS_TREASURE_PROMOTE_PROJECT','ZJCS_TREASURE_PROMOTE_OUTPUT','ZJCS_VALIDATION_DIR','ZJCS_REPOSITORY_ROOT','ZJCS_BATTLE_INPUT_AUTOMATION')
$previous=@{};foreach($name in $names){$previous[$name]=[Environment]::GetEnvironmentVariable($name)}
try{
    $env:ZJCS_TREASURE_PROMOTE_PROJECT=$project;$env:ZJCS_TREASURE_PROMOTE_OUTPUT=$work
    $env:ZJCS_VALIDATION_DIR=$work;$env:ZJCS_REPOSITORY_ROOT=$repository;$env:ZJCS_BATTLE_INPUT_AUTOMATION='1'
    foreach($phase in @('Import','Run')){
        $memory=Get-CimInstance Win32_OperatingSystem
        $requiredVirtual=if($Scope -in @('Element','Tab')){8MB}elseif($Scope -eq 'Set'){6MB}elseif($phase -eq 'Run' -and $Scope -ne 'Locale'){14MB}else{8MB}
        $requiredPhysical=if($Scope -in @('Set','Element','Tab')){3MB}else{4MB}
        if($memory.FreePhysicalMemory -lt $requiredPhysical -or $memory.FreeVirtualMemory -lt $requiredVirtual){throw 'Not enough available memory for independent row verification.'}
        $log=Join-Path $work ($phase.ToLowerInvariant()+'.log')
        $arguments=@('-noaudio','-force-d3d11','-job-worker-count','2','-gc-helper-count','2','-projectPath',('"'+$project+'"'),
            '-executeMethod',('TreasurePanelRowsNativeValidation.'+$phase),'-logFile',('"'+$log+'"'))
        if($phase -eq 'Import'){$arguments=@('-batchmode','-nographics','-quit')+$arguments}
        $process=Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList $arguments
        $process.PriorityClass='BelowNormal'
        Write-Output ('Treasure row '+$phase+' PID '+$process.Id+', output: '+$work)
        $timer=[Diagnostics.Stopwatch]::StartNew()
        while(-not $process.WaitForExit(10000)){
            (Get-Item -LiteralPath $work).LastWriteTime=Get-Date
            (Get-Item -LiteralPath (Split-Path $project)).LastWriteTime=Get-Date
            $process.Refresh()
            $maximumPrivate=if($Scope -in @('Element','Tab')){8GB}else{6GB}
            if($Scope -in @('Set','Element','Tab') -and $process.PrivateMemorySize64 -gt $maximumPrivate){Stop-Process -Id $process.Id;throw 'Native list verification exceeded its bounded memory scope.'}
            if($timer.Elapsed.TotalMinutes -gt 25 -or ((Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet))){
                Stop-Process -Id $process.Id;throw ('Native row validation stopped: '+$log)
            }
        }
        $process.Refresh()
        $kind=$Scope.ToUpperInvariant()
        $marker=if($phase -eq 'Import'){'TREASURE_PANEL_'+$kind+'_IMPORT_PASSED'}else{'TREASURE_PANEL_'+$kind+'_NATIVE_PASSED'}
        if($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch $marker -Quiet)){throw ('Native row '+$phase+' failed: '+$log)}
    }
    Write-Output ('TREASURE_PANEL_'+$Scope.ToUpperInvariant()+'_PASSED: '+$work)
}finally{foreach($name in $names){[Environment]::SetEnvironmentVariable($name,$previous[$name])}}
