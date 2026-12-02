"""Pin the original delegate-detail controller and explicit shared service boundary."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import OfficialSource, ROOT

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/HomeDelegateTaskDetailUI'
WINDOWS = ROOT / 'unity/Assets/Game/Runtime/Offline/HomeTaskWindowUI'
RECEIPT = ROOT / 'assets/reference/home-delegate-task-detail-runtime-source-manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    inputs = source.verify_code_files([code / relative for relative in (
        'client-source/DelegateTaskDetailDialog.cs',
        'client-source/DelegateTaskConditionItem.cs',
        'client-source/TaskPanel.cs', 'client-source/BaseTaskSubPanel.cs',
        'client-source/TaskPartialList.cs', 'client-source/TaskListLiteItemForHonorTitleTask.cs',
        'client-source/ActivityPiggyBankStarEffectContent.cs', 'common-source/Common/RandomUtils.cs',
        'client-source/UIUtils.cs', 'client-source/EUIInstantiateFlag.cs',
        'client-source/NpcUtils.cs', 'common-source/Common/ICondition.cs',
        'common-source/Common/PlayerTaskDataUtils.cs')])
    metadata = {}
    for path in [p for folder in (DEST, WINDOWS) for p in (folder, *sorted(folder.glob('*.cs')), *sorted(folder.glob('*.asmdef')))]:
        name = path.relative_to(ROOT).as_posix()
        raw = 'fileFormatVersion: 2\nguid: ' + hashlib.md5(('zjcs:home-delegate-task-detail:' + name).encode()).hexdigest() + '\n'
        if path in (DEST, WINDOWS):
            raw += 'folderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n'
        metadata[Path(str(path) + '.meta')] = raw.encode('utf8')
    for path in (Path(__file__), ROOT / 'scripts/official_source.py', ROOT / 'official-source.json',
                 ROOT / 'unity/Assets/Game/Runtime/Official/HomeTaskUI/HomeTaskServices.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Official/HomeTaskUI/TaskGoal.cs',
                 ROOT / 'assets/reference/home-task-cost-runtime-source-manifest.json',
                 ROOT / 'unity/Assets/Game/Runtime/Official/HomeHudUI/HomeHudResourceScope.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Official/HomeHudUI/ResourceAssetProxy.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/ProfessionImageResourceBridge.cs',
                 ROOT / 'assets/reference/partner-gift-controller-source-manifest.json',
                 ROOT / 'unity/Assets/Game/Runtime/Official/PartnersUI/GiftController/NpcFriendshipLevelContent.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Offline/HomeCurrencyUI/OfflineHomeCurrencyWindows.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Offline/PartnersUI/OfflinePartnerDetailPresentationServices.cs',
                 ROOT / 'assets/reference/current-npc-initial-animations-source-manifest.json',
                 ROOT / 'assets/reference/current-partner-region-images-source-manifest.json',
                 ROOT / 'scripts/fixtures/home_delegate_task_detail_runtime_validation.cs',
                 ROOT / 'scripts/fixtures/home_delegate_task_detail_profile_validation.cs',
                 ROOT / 'scripts/fixtures/home_task_window_runtime_validation.cs',
                 ROOT / 'scripts/fixtures/home_delegate_task_rows_profile_validation.cs',
                 ROOT / 'scripts/fixtures/home_delegate_task_items_validation.cs',
                 ROOT / 'assets/reference/home-delegate-task-item-assets-source-manifest.json',
                 ROOT / 'assets/reference/home-task-item-runtime-source-manifest.json',
                 ROOT / 'assets/reference/home-delegate-task-row-assets-source-manifest.json',
                 ROOT / 'assets/reference/home-task-window-native-source-manifest.json',
                 ROOT / 'scripts/prepare_home_delegate_task_detail_validation.py',
                 ROOT / 'scripts/test_home_delegate_task_detail_runtime.ps1'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    outputs = {path.relative_to(ROOT).as_posix(): sha(path) for folder in (DEST, WINDOWS)
               for pattern in ('*.cs', '*.asmdef') for path in folder.glob(pattern)}
    outputs.update({path.relative_to(ROOT).as_posix(): hashlib.sha256(raw).hexdigest() for path, raw in metadata.items()})
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        scope='Original delegate-detail controller refresh order, status precedence, task goals, NPC friendship preview, '
              'reward display and success-only close callbacks. Existing task goals and partner friendship controls are reused. '
              'Native popup ownership binds task/cost controls and window-scoped state-sprite resources before activation; '
              'state-sprite handles remain through closing animation and release on destruction. NPC figures reuse formal model loading, '
              'KeepScale transforms and current animation overrides, holding assets before instantiation. '
              'The full native TaskPanel binds all sections and pooled row controls before activation; '
              'its commission-scroll catalog/player registrations live through closing and release with the window. '
              'Actual reward/profile/navigation operations and production entry remain host bindings; '
              'this port does not generate rewards or complete building/Player acceptance.')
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
