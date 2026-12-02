"""Pin the two original gift tabs' adapter to actual profile reward transactions."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from official_source import ROOT, OfficialSource
from prepare_partner_input_dialog import metadata

RECEIPT = ROOT / 'assets/reference/treasure-gift-panel-source-manifest.json'
RUNTIME = ROOT / 'unity/Assets/Game/Runtime/Offline/TreasureUI/OfflineTreasureAchievementPanelSource.cs'


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    inputs = source.verify_code_files([code / relative for relative in (
        'client-source/AchievementContentHandler.cs', 'client-source/AchievementPanelWithTypes.cs',
        'common-source/Common/AchievementTaskTreasureStarCount.cs',
        'common-source/Common/AchievementTaskTreasureTimeSandCostItem.cs',
        'common-source/Common/BlackboardDataType.cs', 'common-source/Common/BlackboardDataKey.cs',
        'common-source/Common/BlackboardDataKeyTreasureTimeSandCostItem.cs',
        'common-source/Common/AchievementDataKey.cs')])
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    shared_path = ROOT / 'assets/reference/pet-score-reward-source-manifest.json'
    shared = json.loads(shared_path.read_bytes())
    if shared['manifest'] != source.version:
        raise ValueError('The shared regular achievement configuration belongs to another source')
    configuration = {name: value for name, value in shared['outputs'].items()
                     if name.startswith('unity/Assets/Game/Resources/PetGacha/score-reward-ui.json')}
    if len(configuration) != 2 or any(sha(ROOT / name) != value for name, value in configuration.items()):
        raise ValueError('Verify the existing original regular achievement configuration')
    native_path = ROOT / 'assets/reference/treasure-window-native-source-manifest.json'
    native = json.loads(native_path.read_bytes())
    prefab = ROOT / 'unity/Assets/Game/Resources/Treasure/NativeWindow/TreasurePanel.prefab'
    if native['manifest'] != source.version or native['outputs'].get(prefab.relative_to(ROOT).as_posix()) != sha(prefab):
        raise ValueError('Verify the existing original whole treasure window')
    native_keys = [int(value) for value in re.findall(r"ParamItem: \{AchievementType: (\d+), JsonParam: ''\}", prefab.read_text('utf8'))]
    if set(native_keys) != {0, 15, 71} or len(native_keys) != 3:
        raise ValueError('Review the original treasure achievement tabs and their key parameters')
    for path in (Path(__file__), shared_path, native_path, prefab,
                 ROOT / 'assets/reference/treasure-gift-runtime-source-manifest.json',
                 ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/AchievementPanelData.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Official/TreasurePanelUI/ITreasureWindowServices.cs',
                 ROOT / 'scripts/test_treasure_gifts_runtime.ps1',
                 ROOT / 'scripts/fixtures/treasure_gift_panel_source_validation.cs',
                 ROOT / 'docs/city-and-home/functions/relics.md'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    metadata(RUNTIME)
    outputs = {path.relative_to(ROOT).as_posix(): sha(path) for path in (RUNTIME, Path(str(RUNTIME) + '.meta'))}
    return (json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=outputs, shared_configuration=configuration, native_tab_keys=native_keys,
        scope='Original treasure-star and strengthening-sands keys, text keys, lazy group readers, live counters and durable claim callbacks for the shared regular achievement panel. Availability and icon ownership are explicit parent services. This is the UI data adapter; the workbench entrance and actual native page rendering remain separate validation scopes.'),
        ensure_ascii=False, indent=2) + '\n').encode('utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true'); args = parser.parse_args(); raw = build()
    if args.check:
        if RECEIPT.read_bytes() != raw: raise ValueError('Treasure gift panel source provenance changed')
    else: RECEIPT.write_bytes(raw)
    print('TREASURE_GIFT_PANEL_SOURCE_VERIFIED')
