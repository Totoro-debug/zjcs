param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe',
    [string]$Python='D:/miniconda3/envs/comm/python.exe'
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$project=[IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if(@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'"|Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count){throw 'Do not stage into a running source project.'}
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
$work=New-ZjcsValidationWorkspace -Name treasure-panel-rows
& (Join-Path $PSScriptRoot 'test_treasure_promote_native.ps1') -ProjectPath $project -PreparedWork $work -StageOnly -Editor $Editor -Python $Python
& $Python (Join-Path $PSScriptRoot 'prepare_treasure_panel_controls.py') --check
if($LASTEXITCODE -ne 0){throw 'Original treasure row controllers differ.'}
$wanted=@{}
foreach($name in @('treasure-panel-controls','treasure-panel-native')){
    $receipt=Get-Content -LiteralPath (Join-Path $repository ('assets/reference/'+$name+'-source-manifest.json')) -Raw|ConvertFrom-Json
    foreach($entry in $receipt.outputs.PSObject.Properties){
        if($entry.Name.StartsWith('unity/')){$wanted[$entry.Name]=$entry.Value}
    }
}
$native=Get-Content -LiteralPath (Join-Path $repository 'assets/reference/treasure-panel-native-source-manifest.json') -Raw|ConvertFrom-Json
foreach($script in $native.native_scripts.PSObject.Properties){
    $wanted[$script.Value.path]=$script.Value.sha256
    $wanted[$script.Value.path+'.meta']=$script.Value.meta_sha256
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
& $Python (Join-Path $PSScriptRoot 'prepare_treasure_panel_validation.py') --project $project --work $work
if($LASTEXITCODE -ne 0){throw 'Original row fixture preparation failed.'}
$memory=Get-CimInstance Win32_OperatingSystem
if($memory.FreePhysicalMemory -lt 4MB -or $memory.FreeVirtualMemory -lt 8MB){throw 'Not enough available memory for independent row verification.'}
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
$names=@('ZJCS_TREASURE_PROMOTE_PROJECT','ZJCS_TREASURE_PROMOTE_OUTPUT','ZJCS_VALIDATION_DIR','ZJCS_REPOSITORY_ROOT','ZJCS_BATTLE_INPUT_AUTOMATION')
$previous=@{};foreach($name in $names){$previous[$name]=[Environment]::GetEnvironmentVariable($name)}
try{
    $env:ZJCS_TREASURE_PROMOTE_PROJECT=$project;$env:ZJCS_TREASURE_PROMOTE_OUTPUT=$work
    $env:ZJCS_VALIDATION_DIR=$work;$env:ZJCS_REPOSITORY_ROOT=$repository;$env:ZJCS_BATTLE_INPUT_AUTOMATION='1'
    foreach($phase in @('Import','Run')){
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
            if($timer.Elapsed.TotalMinutes -gt 25 -or ((Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet))){
                Stop-Process -Id $process.Id;throw ('Native row validation stopped: '+$log)
            }
        }
        $process.Refresh()
        $marker=if($phase -eq 'Import'){'TREASURE_PANEL_ROWS_IMPORT_PASSED'}else{'TREASURE_PANEL_ROWS_NATIVE_PASSED'}
        if($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch $marker -Quiet)){throw ('Native row '+$phase+' failed: '+$log)}
    }
    Write-Output ('TREASURE_PANEL_ROWS_PASSED: '+$work)
}finally{foreach($name in $names){[Environment]::SetEnvironmentVariable($name,$previous[$name])}}
