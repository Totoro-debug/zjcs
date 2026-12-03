[CmdletBinding(DefaultParameterSetName='Editor')]
param(
    [Parameter(Mandatory,ParameterSetName='Editor')][string]$ProjectPath,
    [Parameter(Mandatory,ParameterSetName='Player')][string]$Player,
    [string]$Editor = 'D:/Tool/Unity/Editor/Unity.exe',
    [ValidateRange(1,180)][int]$TimeoutMinutes = 30,
    [string]$DetailsFromSave,
    [switch]$IncomeDetails,
    [switch]$IncomeSources,
    [switch]$KeepOutput
)
$ErrorActionPreference = 'Stop'
if ($IncomeDetails -and -not $DetailsFromSave) { throw 'Income details require an existing isolated validation save.' }
if ($IncomeSources -and (-not $DetailsFromSave -or $IncomeDetails)) { throw 'Income sources require an isolated validation save and their own verification scope.' }
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
. (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
. (Join-Path $PSScriptRoot 'windows_player_snapshot.ps1')
$work = New-ZjcsValidationWorkspace -Name 'cart-runtime'
if ($DetailsFromSave) {
    $inputSave = [IO.Path]::GetFullPath($DetailsFromSave).TrimEnd('\','/')
    $validationRoot = (Get-ZjcsValidationRoot).TrimEnd('\','/')
    if (-not $inputSave.StartsWith($validationRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Cart probes only accept an isolated validation save.'
    }
    $saveAncestor = [IO.DirectoryInfo]::new($inputSave)
    while ($saveAncestor -and -not $saveAncestor.FullName.Equals($validationRoot, [StringComparison]::OrdinalIgnoreCase)) {
        if ($saveAncestor.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked validation saves are forbidden.' }
        $saveAncestor = $saveAncestor.Parent
    }
    Assert-ZjcsValidationTree $inputSave
    $sourceFiles = @(Get-ChildItem -LiteralPath $inputSave -Recurse -File -Force)
    $hashes = @{}
    foreach ($file in $sourceFiles) { $hashes[$file.FullName.Substring($inputSave.Length)] = (Get-FileHash -LiteralPath $file.FullName).Hash }
    $probeSave = Join-Path $work 'input-saves'
    Copy-Item -LiteralPath $inputSave -Destination $probeSave -Recurse -Force
    Assert-ZjcsValidationTree $inputSave
    $currentFiles = @(Get-ChildItem -LiteralPath $inputSave -Recurse -File -Force)
    if ($currentFiles.Count -ne $hashes.Count) { throw 'The input validation save changed during snapshot preparation.' }
    foreach ($file in $currentFiles) {
        $relative = $file.FullName.Substring($inputSave.Length)
        if (-not $hashes.ContainsKey($relative) -or (Get-FileHash -LiteralPath $file.FullName).Hash -ne $hashes[$relative] -or
            (Get-FileHash -LiteralPath ($probeSave + $relative)).Hash -ne $hashes[$relative]) {
            throw 'The input validation save changed during snapshot preparation.'
        }
    }
    $DetailsFromSave = $probeSave
}
if ($PSCmdlet.ParameterSetName -eq 'Editor') {
    $project = [IO.Path]::GetFullPath($ProjectPath)
    . (Join-Path $PSScriptRoot 'assert_home_validation_project.ps1')
    Assert-HomeValidationProject -Repository $repository -Project $project
    if (@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | Where-Object {
        $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($project.Replace('\','/'))
    }).Count) { throw 'The validation project is already running.' }
    if (-not (Test-Path -LiteralPath (Join-Path $project 'Assets/Game/Validation/HomeCart/HomeCartRuntimeValidation.cs'))) {
        throw 'Prepare the current independent source project before cart verification.'
    }
    $executable = $Editor
} else {
    $executable = Resolve-ZjcsWindowsPlayerSnapshot -PlayerPath $Player -Workspace $work -Repository $repository
}
$memory = Get-CimInstance Win32_OperatingSystem
if ($memory.FreePhysicalMemory -lt 4MB -or $memory.FreeVirtualMemory -lt 8MB) {
    throw 'Not enough available memory to start Unity verification.'
}
$names = @('ZJCS_CART_PROJECT','ZJCS_VALIDATION_DIR','ZJCS_REPOSITORY_ROOT','ZJCS_BATTLE_INPUT_AUTOMATION','ZJCS_CART_PROBE_SAVE_ROOT','ZJCS_HOME_CART_TIMEOUT_SECONDS','ZJCS_HOME_INCOME_DETAIL_ONLY','ZJCS_HOME_INCOME_SOURCES_ONLY')
$previous = @{}
foreach ($name in $names) { $previous[$name] = [Environment]::GetEnvironmentVariable($name) }
function Wait-CartValidationProcess($Process, [string]$Log, [string]$CompletionPath) {
    $timer = [Diagnostics.Stopwatch]::StartNew()
    $completionTimer = $null
    while (-not $Process.WaitForExit(10000)) {
        if ((Get-CimInstance Win32_OperatingSystem).FreeVirtualMemory -lt 2MB) {
            Stop-Process -Id $Process.Id
            throw "Cart validation stopped to preserve host memory: $Log"
        }
        if (-not $completionTimer -and $CompletionPath -and (Test-Path -LiteralPath $CompletionPath)) {
            $completionTimer = [Diagnostics.Stopwatch]::StartNew()
        }
        # A completed run still must exit successfully; allow bounded editor cleanup.
        $timedOut = $timer.Elapsed.TotalMinutes -gt $TimeoutMinutes -and
            (-not $completionTimer -or $completionTimer.Elapsed.TotalSeconds -gt 120)
        if ($timedOut -or ((Test-Path -LiteralPath $Log) -and
            (Select-String -LiteralPath $Log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet))) {
            Stop-Process -Id $Process.Id
            throw "Cart validation stopped after timeout or compiler failure: $Log"
        }
    }
    $Process.Refresh()
}
try {
    $env:ZJCS_CART_PROJECT = $project
    $env:ZJCS_VALIDATION_DIR = $work
    $env:ZJCS_REPOSITORY_ROOT = $repository
    $env:ZJCS_BATTLE_INPUT_AUTOMATION = '1'
    $env:ZJCS_CART_PROBE_SAVE_ROOT = $DetailsFromSave
    $env:ZJCS_HOME_INCOME_DETAIL_ONLY = if ($IncomeDetails) { '1' } else { '' }
    $env:ZJCS_HOME_INCOME_SOURCES_ONLY = if ($IncomeSources) { '1' } else { '' }
    $env:ZJCS_HOME_CART_TIMEOUT_SECONDS = [string]($TimeoutMinutes * 60)
    if ($PSCmdlet.ParameterSetName -eq 'Editor') {
        $importLog = Join-Path $work 'import.log'
        $process = Start-UnityOnInternalDisplay -Editor $executable -ArgumentList @(
            '-batchmode','-nographics','-quit','-muteAudio','-job-worker-count','2','-gc-helper-count','2',
            '-projectPath',('"'+$project+'"'),'-executeMethod','HomeCartRuntimeValidation.Import',
            '-logFile',('"'+$importLog+'"'))
        $process.PriorityClass = 'BelowNormal'
        Write-Output "Cart import PID=$($process.Id): $work"
        Wait-CartValidationProcess $process $importLog
        if ($process.ExitCode -ne 0 -or -not (Select-String -LiteralPath $importLog -SimpleMatch 'HOME_CART_IMPORT_PASSED' -Quiet)) {
            throw "Cart import failed: $importLog"
        }
    }
    $log = Join-Path $work 'runtime.log'
    $arguments = @('-muteAudio','-force-d3d11','-job-worker-count','2','-gc-helper-count','2','-logFile',('"'+$log+'"'))
    if ($PSCmdlet.ParameterSetName -eq 'Editor') {
        $arguments += @('-projectPath',('"'+$project+'"'),'-executeMethod','HomeCartRuntimeValidation.Run')
    } else {
        $arguments += @('-screen-fullscreen','0','-screen-width','675','-screen-height','1463',
            '--zjcs-validate-home-cart',('"'+$work+'"'))
    }
    $process = Start-UnityOnInternalDisplay -Editor $executable -ArgumentList $arguments
    $process.PriorityClass = 'BelowNormal'
    Write-Output "Cart $($PSCmdlet.ParameterSetName) PID=$($process.Id): $work"
    $resultPath = Join-Path $work 'cart-result.json'
    Wait-CartValidationProcess $process $log $resultPath
    if (-not (Test-Path -LiteralPath $resultPath)) { throw "Cart verification produced no result: $log" }
    $result = Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
    if ($process.ExitCode -ne 0 -or -not $result.passed) { throw "Cart verification failed: $($result.error) ($work)" }
    $frames = @(
        '00-cart-ready.png',
        '01-cart-4206-normal.png',
        '02-cart-4266-maidcafe.png',
        '03-cart-4266-snow.png',
        '04-cart-dialog-before-unlock.png',
        '05-cart-item-detail.png',
        '06-cart-levelup-1x.png',
        '07-cart-output-addition.png',
        '08-cart-blessing-rule.png',
        '09-cart-levelup-10x.png',
        '10-cart-rule-dialog.png',
        '11-cart-award-panel.png',
        '12-cart-scene-collect-award.png',
        '13-cart-all-resources-unlocked.png')
    if ($DetailsFromSave) { $frames = @('probe-cart-detail.png','probe-cart-addition.png','13-cart-all-resources-unlocked.png') }
    if ($IncomeDetails -or $IncomeSources) {
        $frames = @('income-xp-award.png','income-cart-award.png','income-cart-detail.png',
            'income-cart-detail-50400.png','income-cart-detail-50501.png',
            'income-cart-detail-50600.png','income-cart-detail-50700.png')
    }
    $expectedScope = if ($IncomeSources) { 'income-sources' } elseif ($IncomeDetails) { 'income-details' } elseif ($DetailsFromSave) { 'details' } else { 'all' }
    if ($result.scope -ne $expectedScope) { throw "Unexpected Cart validation scope: $($result.scope)" }
    foreach ($frame in $frames) {
        if (-not (Test-Path -LiteralPath (Join-Path $work $frame))) { throw "Missing rendered cart frame: $frame" }
    }
    $label = if ($IncomeSources) { "HOME_INCOME_ITEM_SOURCES_PASSED" } elseif ($IncomeDetails) { "HOME_INCOME_ITEM_DETAILS_PASSED" } elseif ($DetailsFromSave) { "HOME_CART_DETAILS_PASSED" } else { "HOME_CART_RUNTIME_PASSED" }
    Write-Output "${label}: $($result.checks) checks; $work"
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $previous[$name]) }
    # Retain rendered frames for inspection; cleanup is restricted to the owning session.
}
