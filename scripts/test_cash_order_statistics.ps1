param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe',
    [ValidateRange(1,180)][int]$TimeoutMinutes = 90
)
$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$project = [IO.Path]::GetFullPath($ProjectPath)
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
Assert-HomeValidationProject -Repository $repository -Project $project
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'The independent validation project is already running.' }
foreach ($name in @('OfflineCommerceSession.cs','OfflineCommerceTransaction.cs')) {
    $relative = 'Assets/Game/Runtime/Offline/Commerce/' + $name
    if ((Get-FileHash (Join-Path $project $relative)).Hash -ne (Get-FileHash (Join-Path $repository ('unity/'+$relative))).Hash) {
        throw "Stage the cash-order module in the independent source project first: $relative"
    }
}
$fixture = Join-Path $project 'Assets/Editor/CashOrderStatisticsValidation'
[void](New-Item -ItemType Directory -Force -Path $fixture)
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/cash_order_statistics_validation.cs') -Destination (Join-Path $fixture 'CashOrderStatisticsValidation.cs')
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'fixtures/cash_order_transaction_checks.cs') -Destination (Join-Path $fixture 'CashOrderTransactionChecks.cs')
@{
    name = 'Zjcs.Validation.CashOrderStatistics'; includePlatforms = @('Editor')
    references = @('Zjcs.Offline.Commerce','Zjcs.Offline.State','Zjcs.Offline.Progression','Zjcs.Offline.CharacterCreation','Zjcs.Official.PayRebate','Zjcs.Presentation.Commerce')
} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $fixture 'Zjcs.Validation.CashOrderStatistics.asmdef') -Encoding utf8
$work = New-ZjcsValidationWorkspace -Name 'cash-order-statistics'
$names = @('ZJCS_VALIDATION_DIR','ZJCS_CASH_ORDER_PROJECT')
$previous = @{}
foreach ($name in $names) { $previous[$name] = [Environment]::GetEnvironmentVariable($name) }
try {
    $env:ZJCS_VALIDATION_DIR = $work
    $env:ZJCS_CASH_ORDER_PROJECT = $project
    $log = Join-Path $work 'runtime.log'
    $process = Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @('-projectPath',('"'+$project+'"'),
        '-batchmode','-nographics','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-executeMethod','CashOrderStatisticsValidation.Run','-logFile',('"'+$log+'"'))
    $process.PriorityClass = 'BelowNormal'
    Write-Output "Cash-order runtime PID=$($process.Id): $work"
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while (-not $process.WaitForExit(10000)) {
        if ($timer.Elapsed.TotalMinutes -gt $TimeoutMinutes -or (Get-CimInstance Win32_OperatingSystem).FreeVirtualMemory -lt 2MB -or
            ((Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet))) {
            Stop-Process -Id $process.Id
            throw "Cash-order validation stopped after timeout, memory pressure or compiler failure: $log"
        }
    }
    $process.Refresh()
    $resultPath = Join-Path $work 'cash-order-result.json'
    if (-not (Test-Path -LiteralPath $resultPath)) { throw "Cash-order validation produced no result: $log" }
    $result = Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
    if ($process.ExitCode -ne 0 -or -not $result.passed) { throw "Cash-order validation failed: $($result.error) ($work)" }
    Write-Output "CASH_ORDER_STATISTICS_PASSED: $($result.checks) checks; $work"
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $previous[$name]) }
}
