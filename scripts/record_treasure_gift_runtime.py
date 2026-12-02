"""Pin local treasure gift progress and atomic sequential reward claims."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import ROOT, OfficialSource
from prepare_partner_input_dialog import metadata

RECEIPT = ROOT / 'assets/reference/treasure-gift-runtime-source-manifest.json'
MODULE = ROOT / 'unity/Assets/Game/Runtime/Offline/Progression'
NAMES = ('OfflineAchievementGroupProgress', 'OfflineTreasureGiftService', 'OfflineTreasureGiftCatalog', 'OfflineCharacterPropertyProgress')


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    inputs = source.verify_code_files([code / 'common-source/Common' / name for name in (
        'Player.cs', 'PlayerAchievement.cs', 'AchievementRecordData.cs', 'PlayerAchievementRecordDataWrap.cs',
        'AchievementTaskTreasureStarCount.cs', 'AchievementTaskTreasureTimeSandCostItem.cs')])
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    for path in (Path(__file__), ROOT / 'assets/reference/achievement-segments-source-manifest.json',
        ROOT / 'assets/reference/achievement-reward-records-source-manifest.json',
        ROOT / 'unity/Assets/Game/Runtime/Offline/Progression/OfflineTreasureSlotService.Levels.cs',
        ROOT / 'unity/Assets/Game/Runtime/Offline/Progression/OfflineInventoryOperations.cs',
        ROOT / 'scripts/fixtures/treasure_gifts_validation.cs', ROOT / 'scripts/test_treasure_gifts_runtime.ps1',
        ROOT / 'docs/city-and-home/functions/relics.md'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    outputs = {}
    for name in NAMES:
        path = MODULE / (name + '.cs'); metadata(path)
        for value in (path, Path(str(path) + '.meta')): outputs[value.relative_to(ROOT).as_posix()] = sha(value)
    return (json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        scope='Actual owned treasure star and confirmed strengthening-sands counters; original generated gift thresholds and sequential reward-record rules. Queries are read-only. Inventory awards, group checkpoints and request receipts commit together; notifications follow the durable save. Native achievement UI and the workbench entrance remain separate owners.'), ensure_ascii=False, indent=2) + '\n').encode('utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true'); args = parser.parse_args(); raw = build()
    if args.check:
        if RECEIPT.read_bytes() != raw: raise ValueError('Treasure gift runtime provenance changed')
    else: RECEIPT.write_bytes(raw)
    print('TREASURE_GIFT_RUNTIME_VERIFIED')
