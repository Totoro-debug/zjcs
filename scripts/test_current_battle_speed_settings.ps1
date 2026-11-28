$ErrorActionPreference='Stop'
if (-not $env:ZJCS_VALIDATION_DIR) { throw 'Set ZJCS_VALIDATION_DIR to this owned workspace.' }
$speedRepo=Split-Path -Parent $PSScriptRoot
$speedWork=[IO.Path]::GetFullPath($env:ZJCS_VALIDATION_DIR)
$speedMarker=Get-Content (Join-Path $speedWork '.zjcs-validation.json') -Raw | ConvertFrom-Json
if ((Split-Path -Parent $speedWork) -ne (Join-Path $speedRepo 'output/validation') -or [IO.Path]::GetFullPath($speedMarker.repository) -ne [IO.Path]::GetFullPath($speedRepo)) { throw 'Use an owned validation workspace.' }
@{passed=$false;cases=0} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $speedWork 'speed-settings-result.json') -Encoding utf8
$speedInputs=@(
    (Join-Path $speedRepo 'unity/Assets/Game/Runtime/Official/Combat/FightBattleSpeedSettings.cs'),
    (Join-Path $speedWork 'OfficialSpeedReference.cs'),
    (Join-Path $speedWork 'SourceCurrentSpeedData.cs'),
    (Join-Path $PSScriptRoot 'fixtures/current_battle_speed_settings_checks.cs'))
Add-Type -Path $speedInputs
$speedCases=[CurrentBattleSpeedSettingsChecks]::Run()
@{passed=$true;cases=$speedCases} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $speedWork 'speed-settings-result.json') -Encoding utf8
Write-Output "Current speed selectors match unmodified official source in $speedCases differential cases."
