$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'validation_workspace.ps1')
$root = Split-Path -Parent $PSScriptRoot
Invoke-ZjcsValidation -Name 'skills-equipment-selection-rules' -ScriptBlock {
    param($workspace)
    $reference = Join-Path $workspace 'equipment-selection-reference.cs'
    & D:/miniconda3/envs/comm/python.exe -B (Join-Path $PSScriptRoot 'prepare_battle_equipment_selection_reference.py') --output $reference
    if ($LASTEXITCODE -ne 0) { throw 'Original equipment selection reference preparation failed.' }
    $runtime = Join-Path $root 'unity/Assets/Game/Runtime'
    Add-Type -Path @(
        (Join-Path $runtime 'Offline/Equipment/OfficialEquipmentJson.cs'),
        (Join-Path $runtime 'Offline/Equipment/OfficialEquipmentCatalog.cs'),
        (Join-Path $runtime 'Offline/Equipment/OfficialEquipmentCatalog.TermReplacement.cs'),
        (Join-Path $runtime 'Offline/Equipment/OfflineEquipmentProfile.cs'),
        (Join-Path $runtime 'Official/HomeExperienceRules/Rank.cs'),
        (Join-Path $runtime 'Official/HomeNoBlessRules/EquipResonanceInfo.cs'),
        (Join-Path $runtime 'Official/HomeNoBlessRules/EquipResonanceInfoParser.cs'),
        (Join-Path $runtime 'Offline/Progression/OfflineEquipmentPropSource.cs'),
        (Join-Path $runtime 'Offline/Progression/OfflineEquipmentPropSource.Values.cs'),
        (Join-Path $runtime 'Offline/Progression/OfflineEquipmentPropSource.ItemScore.cs'),
        (Join-Path $runtime 'Offline/Progression/OfflineEquipmentPropSource.BattleTerms.cs'),
        $reference, (Join-Path $PSScriptRoot 'fixtures/battle_equipment_selection.cs'),
        (Join-Path $PSScriptRoot 'fixtures/equipment_property_values.cs'))
    $payload = [IO.File]::ReadAllText(
        (Join-Path $root 'unity/Assets/Official/Equipment/Runtime/equipment-runtime-rules.json'))
    [EquipmentSelectionChecks]::Run($payload)
    [EquipmentPropertyValuesChecks]::Run($payload)
    $unversioned = $payload -replace '"manifest"\s*:\s*"[^"]*"\s*,', ''
    [EquipmentSelectionChecks]::Run($unversioned)
}
