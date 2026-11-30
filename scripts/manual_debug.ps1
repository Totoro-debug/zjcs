param(
    [ValidateSet('start', 'stop', 'install')][string]$Action = 'start'
)
$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$logDirectory = Join-Path $repository 'output/manual-debug'
New-Item -ItemType Directory -Path $logDirectory -Force | Out-Null
$launchMutex = $null
$acquired = $false
try {
    if ($Action -eq 'install') {
        $shell = New-Object -ComObject WScript.Shell
        $desktop = [Environment]::GetFolderPath('DesktopDirectory')
        $shortcut = $shell.CreateShortcut((Join-Path $desktop '杖剑传说－手动调试.lnk'))
        $shortcut.TargetPath = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
        $shortcut.Arguments = '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "' + $PSCommandPath + '"'
        $shortcut.WorkingDirectory = $repository
        $shortcut.WindowStyle = 7
        $shortcut.Description = '启动当前工作区游戏，无需构建或发布；使用独立的编辑器存档。'
        $shortcut.IconLocation = 'D:\Desktop\ZjcsGame\Zjcs.exe,0'
        $shortcut.Save()
        return
    }
    $config = Get-Content -LiteralPath (Join-Path $repository 'unity-tools.json') -Raw | ConvertFrom-Json
    $project = [IO.Path]::GetFullPath((Join-Path $repository $config.projectPath))
    $hash = [Security.Cryptography.SHA256]::Create()
    try { $key = [BitConverter]::ToString($hash.ComputeHash([Text.Encoding]::UTF8.GetBytes($project.ToUpperInvariant()))).Replace('-', '') }
    finally { $hash.Dispose() }
    $launchMutex = [Threading.Mutex]::new($false, ('Local\Zjcs.ManualDebug.' + $key))
    try { $acquired = $launchMutex.WaitOne(30000) }
    catch [Threading.AbandonedMutexException] { $acquired = $true }
    if (-not $acquired) { throw 'Another manual debug launch is still in progress.' }
    $pattern = '(?i)-projectPath\s+"?' + [regex]::Escape($project.Replace('\','/')) + '(?:\s|"|$)'
    $existing = @(Get-CimInstance Win32_Process -Filter "Name = 'Unity.exe'" | Where-Object {
        $_.CommandLine -and $_.CommandLine.Replace('\','/') -match $pattern
    })
    if ($existing | Where-Object { $_.CommandLine -match '(?i)(^|\s)-batchmode(\s|$)' }) {
        throw 'The workspace is running a batch validation. Retry after that process exits.'
    }
    if ($Action -eq 'stop' -and -not $existing.Count) { return }
    $editor = $config.editorExecutable
    if (-not [IO.Path]::IsPathRooted($editor)) { $editor = Join-Path $repository $editor }
    if (-not (Test-Path -LiteralPath $editor -PathType Leaf)) { throw "Unity Editor is missing: $editor" }
    if (-not (Get-Item -LiteralPath $editor).VersionInfo.ProductVersion.StartsWith($config.editorVersion + '_')) {
        throw 'Unity Editor version does not match unity-tools.json.'
    }
    if ($env:ZJCS_VALIDATION_DIR) {
        . (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
        $null = Get-UnityInternalDisplay
    }
    $request = Join-Path $project 'Library/ZjcsManualDebug.request'
    New-Item -ItemType Directory -Path (Split-Path $request) -Force | Out-Null
    # Atomic replacement avoids exposing a partially written command to the editor.
    $temporary = $request + '.' + [guid]::NewGuid().ToString('N') + '.tmp'
    [IO.File]::WriteAllText($temporary, $Action)
    Move-Item -LiteralPath $temporary -Destination $request -Force
    if ($existing.Count) { return }
    $arguments = @(
        '-projectPath', ('"' + $project + '"'),
        '-logFile', ('"' + (Join-Path $logDirectory 'Editor.log') + '"')
    )
    if ($env:ZJCS_VALIDATION_DIR) {
        $arguments += '-muteAudio'
        $null = Start-UnityOnInternalDisplay -Editor $editor -ArgumentList $arguments
    } else {
        # User-operated sessions use Unity's saved window layout on any monitor.
        $arguments += '--zjcs-manual-debug'
        Start-Process -FilePath $editor -ArgumentList $arguments -WindowStyle Normal | Out-Null
    }
} catch {
    $_ | Out-String | Set-Content -LiteralPath (Join-Path $logDirectory 'launcher-error.log') -Encoding utf8
    throw
} finally {
    if ($acquired) { $launchMutex.ReleaseMutex() }
    if ($launchMutex) { $launchMutex.Dispose() }
}
