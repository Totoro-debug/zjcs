"""Pin the original delegate-detail controller and explicit shared service boundary."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import OfficialSource, ROOT

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/HomeDelegateTaskDetailUI'
RECEIPT = ROOT / 'assets/reference/home-delegate-task-detail-runtime-source-manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    inputs = source.verify_code_files([code / relative for relative in (
        'client-source/DelegateTaskDetailDialog.cs',
        'client-source/DelegateTaskConditionItem.cs',
        'client-source/UIUtils.cs', 'client-source/EUIInstantiateFlag.cs',
        'client-source/NpcUtils.cs', 'common-source/Common/ICondition.cs',
        'common-source/Common/PlayerTaskDataUtils.cs')])
    metadata = {}
    for path in [DEST, *sorted(DEST.glob('*.cs')), *sorted(DEST.glob('*.asmdef'))]:
        name = path.relative_to(ROOT).as_posix()
        raw = 'fileFormatVersion: 2\nguid: ' + hashlib.md5(('zjcs:home-delegate-task-detail:' + name).encode()).hexdigest() + '\n'
        if path == DEST:
            raw += 'folderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n'
        metadata[Path(str(path) + '.meta')] = raw.encode('utf8')
    for path in (Path(__file__), ROOT / 'scripts/official_source.py', ROOT / 'official-source.json',
                 ROOT / 'unity/Assets/Game/Runtime/Official/HomeTaskUI/HomeTaskServices.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Official/HomeTaskUI/TaskGoal.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/ProfessionImageResourceBridge.cs',
                 ROOT / 'assets/reference/partner-gift-controller-source-manifest.json',
                 ROOT / 'unity/Assets/Game/Runtime/Official/PartnersUI/GiftController/NpcFriendshipLevelContent.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    outputs = {path.relative_to(ROOT).as_posix(): sha(path) for pattern in ('*.cs', '*.asmdef') for path in DEST.glob(pattern)}
    outputs.update({path.relative_to(ROOT).as_posix(): hashlib.sha256(raw).hexdigest() for path, raw in metadata.items()})
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        scope='Original delegate-detail controller refresh order, status precedence, task goals, NPC friendship preview, '
              'reward display and success-only close callbacks. Existing task goals and partner friendship controls are reused. '
              'NPC model loading, actual reward/profile operations and native window resources remain host bindings; '
              'this controller port does not generate rewards or complete building/Player acceptance.')
    return metadata, (json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    metadata, raw = build()
    if args.check:
        for path, expected in metadata.items():
            if path.read_bytes() != expected: raise ValueError('Delegate detail metadata changed: ' + str(path))
        if RECEIPT.read_bytes() != raw: raise ValueError('Delegate detail source bindings changed')
    else:
        for path, data in metadata.items(): path.write_bytes(data)
        RECEIPT.write_bytes(raw)
    print('HOME_DELEGATE_TASK_DETAIL_RUNTIME_VERIFIED')
