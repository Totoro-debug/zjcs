"""Verify original delegate model inputs and the explicit native player projection."""
from official_source import current_version
import argparse
import hashlib
import json
from official_apk import Apk, ROOT
from prepare_home_income_item_details import write_generated

RECEIPT = ROOT / 'assets/reference/home-delegate-task-player-source-manifest.json'


def build():
    with Apk.current() as apk:
        if apk.version != current_version():
            raise ValueError('Review native task projections before changing the fixed source')
        code = apk.source.prepared_path / 'official-code'
        inputs = apk.source.verify_code_files([code / path for path in (
            'common-source/Common/TaskInfo.cs', 'common-source/Common/TaskInfoParser.cs',
            'common-source/Common/PlayerTask.cs', 'common-source/Common/PlayerTaskDataUtils.cs',
            'common-source/Common/PlayerTaskComparer.cs', 'common-source/Common/HandInItemCondition.cs',
            'common-source/Common/GameMonsterDestroyCondition.cs', 'client-source/TaskDataUtils.cs')])
        data_path = ROOT / 'unity/Assets/Game/Resources/Home/home-delegate-task-data.json'
        data = json.loads(data_path.read_bytes())
        if data['manifest'] != apk.version:
            raise ValueError('The delegate model inputs have the wrong selected source')
        for row in data['tasks']:
            if row['TaskType'] != 6 or row['DisplayCondition'] is not None or row['Duration'] != 0 \
                    or not row['AcceptMultiple'] or not row['RepeatAccept'] or row['ClaimType'] != 1 \
                    or row['IsSeries'] or row['IsUnlimit'] or row['CompletedTimes'] != 1 \
                    or row['PreviewConditionId'] != -1 or row['UseConditionLimit'] \
                    or row['FinishCondition']['_type'] not in ('HandInItemCondition', 'GameMonsterDestroyCondition'):
                raise ValueError('Review expanded delegate native model rules: ' + str(row['ClassId']))
        for path in ('scripts/prepare_home_delegate_task_player.py', 'scripts/official_source.py',
                     'unity/Assets/Game/Resources/Home/home-delegate-task-data.json',
                     'unity/Assets/Game/Runtime/Offline/HomeTaskUI/OfflineHomeDelegateTaskPlayer.cs',
                     'unity/Assets/Game/Runtime/Offline/HomeTaskUI/OfflineHomeDelegateTaskPlayer.cs.meta',
                     'assets/reference/home-delegate-task-descriptions-source-manifest.json',
                     'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskSession.cs',
                     'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskStatus.cs',
                     'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskDailyRecord.cs',
                     'unity/Assets/Game/Runtime/Official/HomeTaskUI/IHomeTaskRowServices.cs',
                     'unity/Assets/Game/Runtime/Official/HomeTaskUI/IHomeDelegateTaskListServices.cs'):
            inputs[path] = hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
        return (json.dumps(dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256, inputs=inputs,
            scope='Actual shared-ledger native task instances, original row metadata/publisher derivation, per-instance progress/readiness/reward queries, delegate comparer and coherent committed add/update/remove events. Native condition descriptions read original text, actual inventory and the committed instance directly. Negative UI identities are a local adapter encoding; saved identities are unchanged. Native navigation/reward/window/submit services and full prefab acceptance remain separate work.'),
            ensure_ascii=False, indent=2) + '\n').encode('utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    receipt = build()
    if args.check:
        if RECEIPT.read_bytes() != receipt:
            raise ValueError('Native delegate player provenance differs')
    else:
        write_generated(RECEIPT, receipt)
    print('HOME_DELEGATE_TASK_PLAYER_VERIFIED')
