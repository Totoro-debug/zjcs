param(
    [Parameter(Mandatory)][string]$SourceWork,
    [Parameter(Mandatory)][string]$ProjectPath,
    [switch]$TaskWindowOnly,
    [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe'
)
$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
$project = [IO.Path]::GetFullPath($ProjectPath)
$work = [IO.Path]::GetFullPath($SourceWork)
Assert-HomeValidationProject -Repository $repository -Project $project
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'The isolated validation project is already running.' }
python (Join-Path $PSScriptRoot 'prepare_home_delegate_task_detail_validation.py') --source-work $work --project $project
if ($LASTEXITCODE -ne 0) { throw 'Native detail fixture staging failed.' }
$previousWork = $env:ZJCS_VALIDATION_DIR
try {
    $env:ZJCS_VALIDATION_DIR = $work
    $log = Join-Path $work ('delegate-detail-runtime-' + [guid]::NewGuid().ToString('N') + '.log')
    $entry = if ($TaskWindowOnly) { 'RunTaskWindow' } else { 'RunDelegateDetail' }
    $passed = if ($TaskWindowOnly) { 'HOME_TASK_WINDOW_RUNTIME_PASSED' } else { 'HOME_DELEGATE_TASK_DETAIL_RUNTIME_PASSED' }
    $process = Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
        '-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod',('Zjcs.Validation.HomeDelegateTaskDetail.HomeCurrencyWindowsNativeValidation.'+$entry),
        '-logFile',('"'+$log+'"'))
    $process.PriorityClass = 'BelowNormal'
    Write-Output "Native delegate detail runtime PID=$($process.Id): $log"
    $deadline = [DateTime]::UtcNow.AddMinutes(15)
    while (-not $process.WaitForExit(10000)) {
        if ((Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -Pattern 'error CS[0-9]+:|Assembly has duplicate references:' -Quiet)) {
            Stop-Process -Id $process.Id -Force
            Get-Content -LiteralPath $log -Tail 25
            throw "Native detail fixture has compiler errors ($log)."
        }
        if ([DateTime]::UtcNow -ge $deadline -or (Get-CimInstance Win32_OperatingSystem).FreeVirtualMemory -lt 2MB) {
            Stop-Process -Id $process.Id -Force
            throw "Stopped the owned delegate detail runtime: timeout or low virtual memory ($log)."
        }
    }
    if ($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch $passed -Quiet)) {
        Get-Content -LiteralPath $log -Tail 45
        throw "Native delegate detail runtime failed: $log"
    }
    Select-String -LiteralPath $log -SimpleMatch $passed | ForEach-Object { $_.Line }
} finally { $env:ZJCS_VALIDATION_DIR = $previousWork }
