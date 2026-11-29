function Get-FightCombatSources {
    param([string]$SourceRoot = '')
    if (-not $SourceRoot) { $SourceRoot = Split-Path -Parent $PSScriptRoot }
    $combatRuntime = Join-Path $SourceRoot 'unity/Assets/Game/Runtime'
    Get-ChildItem -LiteralPath @((Join-Path $combatRuntime 'Official/Combat'),
        (Join-Path $combatRuntime 'Offline/Combat')) -Filter '*.cs' -File |
        Select-Object -ExpandProperty FullName
}
