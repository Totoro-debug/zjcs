"""Verify the selected original reward tables and record the local cycle adapter."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource

RECEIPT = ROOT / 'assets/reference/home-random-reward-cycles-source-manifest.json'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(selection):
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Use the selected original reward source')
    current = ROOT / 'unity/Assets/Official/Home/home-rules-current.json'
    payload = ROOT / 'unity/Assets/StreamingAssets/Home/rewards.json'
    tables = json.loads(current.read_bytes())['tables']
    legacy = json.loads(payload.read_bytes())
    assert legacy['types'] == [dict(type=row['RandomRewardType'], minInterval=row['MinRefreshInterval'],
        maxInterval=row['MaxRefreshInterval'], maxCount=row['MaxCount']) for row in tables['home_random_reward_type']]
    assert legacy['groups'] == [dict(groupId=row['GroupId'], type=row['RandomRewardType'], ruleId=row['RuleId'])
        for row in tables['home_random_reward_group']]
    assert legacy['slots'] == [dict(slotId=row['SlotId'], groupIds=row['GroupIds'], furnitureLimit=row['FurnitureLimit'])
        for row in tables['home_random_reward_slot']]
    original = ROOT / '.tools/source-packages/current/official-code/common-source/Common'
    inputs = [current, payload, original / 'PlayerHomeRandomRewardData.cs',
        original / 'PlayerHomeRandomRewardDataExt.cs', original / 'RandomUtils.cs',
        original / 'HomeRandomRewardSlotInfo.cs', original / 'HomeRandomRewardTypeInfo.cs',
        original / 'EFurniture.cs', ROOT / '.tools/source-packages/current/code-manifest.json',
        ROOT / '.tools/source-packages/current/client-decompilation-manifest.json',
        ROOT / 'unity/Assets/Game/Runtime/Official/HomeActorSchedule/HomeSchedulePorts.cs']
    verified = source.verify_code_files([p for p in inputs if p.parent == original])
    runtime = ROOT / 'unity/Assets/Game/Runtime/Offline/Home'
    outputs = [runtime / name for name in ('OfflineHomeIncomeSession.cs', 'OfflineHomeRandomRewardCycles.cs',
        'OfflineHomeRandomRewardCycles.cs.meta', 'OfflineHomeProgression.cs',
        'OfflineHomeFastForwardOperations.cs', 'Zjcs.Offline.Home.asmdef')]
    bindings = ROOT / 'unity/Assets/Game/Runtime/Offline/HomeRandomRewards'
    outputs += [bindings.with_suffix('.meta'), *sorted(p for p in bindings.iterdir() if p.is_file())]
    checks = [ROOT / 'scripts' / name for name in ('prepare_home_random_reward_cycles.py',
        'test_home_random_reward_cycles.ps1', 'fixtures/home_random_reward_cycles_validation.cs',
        'test_home_random_reward_save_native.ps1', 'fixtures/home_random_reward_save_native_validation.cs',
        'assert_home_validation_project.ps1', 'validation_workspace.ps1',
        'unity_isolated_desktop.ps1', 'unity_internal_display.ps1', 'assert_unity_shader_log.ps1')]
    RECEIPT.write_text(json.dumps(dict(manifest=source.version,
        inputs={**verified, **{p.relative_to(ROOT).as_posix(): digest(p) for p in inputs}},
        outputs={p.relative_to(ROOT).as_posix(): digest(p) for p in outputs},
        validation_inputs={p.relative_to(ROOT).as_posix(): digest(p) for p in checks},
        slot_selection=selection,
        adaptations=[
            'Original per-type last-refresh/interval state initializes from the current local checkpoint.',
            'The original shared float-range port supplies the next interval; local persisted RNG replaces the unavailable server RNG.',
            'Confirmed single-player cycles generate one reward per type/period, replay offline to the original caps and retain no debt at capacity.',
            'Legacy mature rewards and receipts remain intact; the earliest pending future empty-slot deadline starts the migrated type clock.',
            'Furniture qualification reuses the actual furniture predicate, and the original fast-hang-up seconds adjustment reaches the type clock.'
        ], scope='Type-clock, local save, eligibility and original-host save binding. Production city ownership, complete scene and Windows Player remain separate.'),
        ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print('Verified selected original reward tables and recorded cycle bindings')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--slot-selection', required=True, choices=('uniform-random',))
    prepare(parser.parse_args().slot_selection)
