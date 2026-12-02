"""Pin the shared native task item pools and actual saved delegate reward display."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import ROOT, OfficialSource
from prepare_partner_input_dialog import metadata

RECEIPT = ROOT / 'assets/reference/home-task-item-runtime-source-manifest.json'
MODULE = ROOT / 'unity/Assets/Game/Runtime/Offline/HomeTaskUI'


def build():
    source = OfficialSource()
    inputs = source.verify_code_files([source.prepared_path / 'official-code' / name for name in (
        'client-source/ItemIconManager.cs', 'client-source/TaskDataUtils.cs', 'client-source/UIUtils.cs',
        'client-source/ItemIconItemPiece.cs', 'client-source/AwardUtils.cs',
        'common-source/Common/PlayerTaskDataUtils.cs', 'common-source/RewardPreviewItemComparer.cs')])
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    for path in (Path(__file__), ROOT / 'assets/reference/home-delegate-task-item-assets-source-manifest.json',
        ROOT / 'assets/reference/home-task-reward-images-source-manifest.json',
        ROOT / 'unity/Assets/Game/Runtime/Offline/HomeTaskUI/OfflineHomeTaskItemAssets.cs',
        ROOT / 'unity/Assets/Game/Runtime/Offline/HomeTaskUI/OfflineHomeDelegateTaskPlayer.cs',
        ROOT / 'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskStatus.cs',
        ROOT / 'scripts/fixtures/home_delegate_task_items_validation.cs',
        ROOT / 'scripts/fixtures/home_delegate_task_rows_profile_validation.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    outputs = {}
    for name in ('OfflineHomeTaskRewardIcons', 'OfflineHomeDelegateTaskRewardPresenter'):
        path = MODULE / (name + '.cs')
        metadata(path)
        for value in (path, Path(str(path) + '.meta')): outputs[value.relative_to(ROOT).as_posix()] = sha(value)
    return (json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        scope='Shared native task default/piece icon pools retain original prefab selection, transforms, fonts, attachment resources, pointer sounds and owner lifetime. Legacy mainline selection remains explicit; delegate icons read current item definitions and saved ordinary rewards, preserving original sorting/filtering. This does not generate or settle rewards or bind the formal task entrance.'), ensure_ascii=False, indent=2) + '\n').encode('utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    raw = build()
    if args.check:
        if RECEIPT.read_bytes() != raw: raise ValueError('Native task item runtime provenance changed')
    else: RECEIPT.write_bytes(raw)
    print('HOME_TASK_ITEM_RUNTIME_VERIFIED')
