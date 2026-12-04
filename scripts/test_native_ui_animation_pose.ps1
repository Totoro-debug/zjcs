param([Parameter(Mandatory)][string]$ProjectPath,[string]$Editor='D:/Tool/Unity/Editor/Unity.exe')
$ErrorActionPreference='Stop'
$project=[IO.Path]::GetFullPath($ProjectPath)
$work=[IO.Path]::GetDirectoryName([IO.Path]::GetDirectoryName($project))
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
python (Join-Path $PSScriptRoot 'prepare_native_ui_animation_pose_validation.py') --work $work --project $project
if($LASTEXITCODE -ne 0){throw 'Pose fixture staging failed'}
if(@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count){throw 'Independent project already running'}
$previousDir=[Environment]::GetEnvironmentVariable('ZJCS_VALIDATION_DIR')
$previousProject=[Environment]::GetEnvironmentVariable('ZJCS_POSE_PROJECT')
try {
    $env:ZJCS_VALIDATION_DIR=$work
    $env:ZJCS_POSE_PROJECT=$project
    $log=Join-Path $work ('native-ui-pose-'+[guid]::NewGuid().ToString('N')+'.log')
    $resultPath=Join-Path $work 'native-ui-pose-result.json'
    if(Test-Path -LiteralPath $resultPath){Remove-Item -LiteralPath $resultPath}
    $process=Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @('-projectPath',('"'+$project+'"'),
        '-batchmode','-nographics','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-executeMethod','NativeUiAnimationPoseValidation.Run','-logFile',('"'+$log+'"'))
    $process.PriorityClass='BelowNormal'
    Write-Output "Native pose PID=$($process.Id): $log"
    $timer=[Diagnostics.Stopwatch]::StartNew()
    while(-not $process.WaitForExit(10000)) {
        if($timer.Elapsed.TotalMinutes -gt 15 -or ((Test-Path -LiteralPath $log) -and
            (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet))) {
            Stop-Process -Id $process.Id
            throw "Pose validation timeout or compiler failure: $log"
        }
    }
    $process.Refresh()
    if(-not (Test-Path -LiteralPath $resultPath)){throw "No pose result: $log"}
    $result=Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
    if($process.ExitCode -ne 0 -or -not $result.passed){throw "Pose validation failed: $($result.error) ($log)"}
    Write-Output "NATIVE_UI_POSE_PASSED: $($result.checks) checks"
} finally {
    [Environment]::SetEnvironmentVariable('ZJCS_VALIDATION_DIR',$previousDir)
    [Environment]::SetEnvironmentVariable('ZJCS_POSE_PROJECT',$previousProject)
}
