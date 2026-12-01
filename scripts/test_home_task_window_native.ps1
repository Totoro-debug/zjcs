param(
    [Parameter(Mandatory)][string]$ProjectPath,
    [ValidateSet('TaskPanel','DelegateDetail')][string]$Window = 'TaskPanel',
    [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe',
    [ValidateRange(1,60)][int]$TimeoutMinutes = 20
)
$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
$project = [IO.Path]::GetFullPath($ProjectPath)
Assert-HomeValidationProject -Repository $repository -Project $project
if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
    $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
}).Count) { throw 'The validation project is already running.' }
$detail = $Window -eq 'DelegateDetail'
$work = New-ZjcsValidationWorkspace -Name $(if ($detail) { 'home-delegate-task-detail-import' } else { 'home-task-window-import' })
$manifestName = if ($detail) { 'home-delegate-task-detail-native-source-manifest.json' } else { 'home-task-window-native-source-manifest.json' }
$method = if ($detail) { 'HomeDelegateTaskDetailNativeValidation.Import' } else { 'HomeTaskWindowNativeValidation.Import' }
$marker = if ($detail) { 'HOME_DELEGATE_TASK_DETAIL_NATIVE_IMPORT_PASSED' } else { 'HOME_TASK_WINDOW_NATIVE_IMPORT_PASSED' }
$source = Join-Path $repository ('assets/reference/' + $manifestName)
Copy-Item -LiteralPath $source -Destination (Join-Path $work 'import-source-manifest.json')
$fixtures = @{ 'home_task_window_native_validation.cs' = 'HomeTaskWindowNativeValidation.cs' }
if ($detail) { $fixtures['home_delegate_task_detail_native_validation.cs'] = 'HomeDelegateTaskDetailNativeValidation.cs' }
foreach ($entry in $fixtures.GetEnumerator()) {
    $fixture = Join-Path $PSScriptRoot ('fixtures/' + $entry.Key)
    $target = Join-Path $project ('Assets/Editor/' + $entry.Value)
    if ((Test-Path -LiteralPath $target) -and (Get-FileHash -LiteralPath $target).Hash -ne (Get-FileHash -LiteralPath $fixture).Hash) {
        throw 'Preserve the different existing native task validation fixture.'
    }
    New-Item -ItemType Directory -Path (Split-Path $target -Parent) -Force | Out-Null
    Copy-Item -LiteralPath $fixture -Destination $target
}
$previousProject = $env:ZJCS_CART_PROJECT
$previousWork = $env:ZJCS_TASK_WINDOW_VALIDATION_ROOT
try {
    $env:ZJCS_CART_PROJECT = $project
    $env:ZJCS_TASK_WINDOW_VALIDATION_ROOT = $work
    $log = Join-Path $work 'import.log'
    $process = Start-UnityOnInternalDisplay -Editor $Editor -ArgumentList @(
        '-batchmode','-nographics','-quit','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
        '-projectPath',('"'+$project+'"'),'-executeMethod',$method,
        '-logFile',('"'+$log+'"'))
    $process.PriorityClass = 'BelowNormal'
    Write-Output "Original task window import PID=$($process.Id): $work"
    $deadline = [DateTime]::UtcNow.AddMinutes($TimeoutMinutes)
    while (-not $process.WaitForExit(10000)) {
        if ([DateTime]::UtcNow -ge $deadline -or (Get-CimInstance Win32_OperatingSystem).FreeVirtualMemory -lt 2MB) {
            Stop-Process -Id $process.Id -Force
            throw "Stopped the owned native-task import: timeout or low available virtual memory ($log)."
        }
    }
    if ($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch $marker -Quiet)) {
        Get-Content -LiteralPath $log -Tail 60
        throw "Original task window import failed: $log"
    }
    Select-String -LiteralPath $log -SimpleMatch $marker | ForEach-Object { $_.Line }
} finally {
    $env:ZJCS_CART_PROJECT = $previousProject
    $env:ZJCS_TASK_WINDOW_VALIDATION_ROOT = $previousWork
}
