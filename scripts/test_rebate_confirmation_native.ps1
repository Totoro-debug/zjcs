param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor='D:/Tool/Unity/Editor/Unity.exe',
    [ValidatePattern('^[A-Za-z]+$')][string]$Feature='Confirmation'
)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$project=[IO.Path]::GetFullPath($ProjectPath)
$work=[IO.Path]::GetDirectoryName([IO.Path]::GetDirectoryName($project))
if ($project -ne (Join-Path $work 'source/unity') -or -not (Test-Path -LiteralPath (Join-Path $work 'committed-source-snapshot.json'))) {
    throw 'Use the owned complete independent source project.'
}
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
$fixtureScript='prepare_rebate_'+$Feature.ToLowerInvariant()+'_native_validation.py'
if(-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot $fixtureScript) -PathType Leaf)){throw "Unknown native rebate exercise: $Feature"}
python (Join-Path $PSScriptRoot $fixtureScript) --work $work --project $project
if ($LASTEXITCODE -ne 0) {throw 'Native fixture staging failed.'}
$previous=[Environment]::GetEnvironmentVariable('ZJCS_VALIDATION_DIR')
try {
    $env:ZJCS_VALIDATION_DIR=$work
    $prefix=if($Feature -eq 'Confirmation'){'rebate-native'}else{'rebate-'+$Feature.ToLowerInvariant()}
    $log=Join-Path $work ($prefix+'-'+[guid]::NewGuid().ToString('N')+'.log')
    $resultPath=Join-Path $work ($prefix+'-result.json')
    if(Test-Path -LiteralPath $resultPath){Remove-Item -LiteralPath $resultPath}
    $process=Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @('-projectPath',('"'+$project+'"'),
        '-force-d3d11','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-screen-width','608','-screen-height','1080',
        '-executeMethod','HomeCurrencyWindowsNativeValidation.Run','-logFile',('"'+$log+'"'))
    $process.PriorityClass='BelowNormal'
    Write-Output "Native rebate $Feature PID=$($process.Id): $work"
    $timer=[Diagnostics.Stopwatch]::StartNew()
    while(-not $process.WaitForExit(10000)) {
        if($timer.Elapsed.TotalMinutes -gt 20 -or
           ((Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors|Assembly has duplicate references' -Quiet))) {
            Stop-Process -Id $process.Id
            throw "Native confirmation stopped after timeout or compiler failure: $log"
        }
    }
    $process.Refresh()
    if(-not (Test-Path -LiteralPath $resultPath)){throw "Native confirmation produced no result: $log"}
    $result=Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
    if($process.ExitCode -ne 0 -or -not $result.passed){throw "Native confirmation failed: $log"}
    Write-Output "REBATE_$($Feature.ToUpperInvariant())_NATIVE_PASSED: $($result.checks) checks; $work"
} finally {
    [Environment]::SetEnvironmentVariable('ZJCS_VALIDATION_DIR',$previous)
}
