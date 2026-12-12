"""Port the original task list row, its button/status lifecycle and standard row controller."""
from official_source import current_version
import argparse
import hashlib
import json
import re
from pathlib import Path

from official_apk import Apk, ROOT
from prepare_home_income_item_details import write_generated
from prepare_home_task_panel_runtime import PREFIX
from prepare_home_auto_increase_runtime import method

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/HomeTaskUI'
RECEIPT = ROOT / 'assets/reference/home-task-row-runtime-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def replace_method(text, signature, replacement):
    original = method(text, signature)
    if text.count(original) != 1:
        raise ValueError('An original task method is ambiguous: ' + signature)
    return text.replace(original, replacement)


def migrate_base(text):
    text = re.sub(r'^using (?:Common|Framework(?:\.DependencyInjection)?);\n', '', text, flags=re.M)
    text = re.sub(r'^\s*//IL_[^\n]*\n', '', text, flags=re.M)
    text = text.replace('\n{\n', '\n{\n\tpublic IHomeTaskRowServices Services { get; set; }\n', 1)
    text = text.replace('StateSwitcher<', 'WorldStateSwitcher<')
    text = re.sub(r'\bObject\b', 'UnityEngine.Object', text)
    text = text.replace('protected TaskInfo mTaskInfo;', 'protected IHomeTaskRowInfo mTaskInfo;')
    text = text.replace('private ConditionHandlerRegistration mConditionRegistration;', 'private IDisposable mConditionRegistration;')
    text = re.sub(r'\[Inject\]\n\tprivate ([^\n]+) (\w+) \{ get; set; \}',
                  lambda found: 'private ' + found[1] + ' ' + found[2] + ' => Services.' + found[2] + ';', text)
    for old, new in (
        ('MeManager.MainPlayer.OnAddFinishedTask', 'Services.OnFinishedTaskAdded'),
        ('MeManager.MainPlayer', 'Services.Player'),
        ('MeManager.ConditionHandler.Subscribe', 'Services.SubscribeCondition'),
        ('LanguageUtils.GetTaskTitleKey', 'Services.GetTaskTitleKey'),
        ('mTaskInfo = task.Info;', 'mTaskInfo = Services.Info(task);'),
        ('MyData.IsFinishState()', 'Services.IsFinished(MyData)'),
        ('MyData.CanContinueMoreTask(Services.Player)', 'Services.CanContinue(MyData)'),
        ('MyData.CanHandIn(Services.Player)', 'Services.CanHandIn(MyData)'),
        ('MyData.GetProgress(Services.Player)', 'Services.Progress(MyData)'),
        ('Parsers.GameSettings.TaskSettings.CanBePinnedTaskTypes.Contains(mTaskInfo.TaskType)', 'Services.CanBePinned(mTaskInfo.TaskType)'),
        ('MyData.InitRewardIconWithProbability(ItemIconManager, myAwardSlot, myItemIcons, ignoreAwardId)', 'Services.PopulateRewardIcons(MyData, myAwardSlot, myItemIcons, ignoreAwardId)'),
        ('MyData.TryCheckPreviewConditionLimit(Services.Player, out var isLimited)', 'Services.TryPreviewLimit(MyData, out var isLimited)'),
        ('MyData.GetTaskConditionLimitDesc(Services.Player)', 'Services.PreviewLimitDescription(MyData)'),
        ('MyData.Pinned', 'MyData.DataWrap.Pinned'),
        ('if (MyData.Info().FinishCondition is ITaskJumpable taskJumpable)', 'if (Services.TryJumpKey(MyData, out string originalJumpKey))'),
        ('key = taskJumpable.GetJumpKey(MyData);', 'key = originalJumpKey;'),
    ):
        text = text.replace(old, new)
    text = replace_method(text, 'protected virtual void OnJumpBtnClick()', '''\tprotected virtual void OnJumpBtnClick()
    {
        if (CanBeClick()) Services.Navigate(MyData, OnNavigateResultHandle);
    }
''')
    text = replace_method(text, 'private void OnNavigateResultHandle(NavigateResult result)', '''\tprivate void OnNavigateResultHandle(int retCode)
    {
        if (retCode == 11 || retCode == 311) Services.CloseParent(gameObject);
    }
''')
    text = replace_method(text, 'private void OnPinClick(bool isOn)', '''\tprivate void OnPinClick(bool isOn)
    {
        if (!CanBeClick() || MyData == null || MyData.DataWrap.Pinned == isOn) return;
        if (!isOn)
            Services.CancelPinTasks(new List<long> { MyData.TaskId }, false,
                () => Services.SystemMessage("task_cancel_pin_tip"));
        else
            Services.PinTask(MyData.TaskId, true, () => Services.SystemMessage("task_pin_tip"));
    }
''')
    text = replace_method(text, 'protected void OnClickHandInBtn()', '''\tprotected void OnClickHandInBtn()
    {
        if (!CanBeClick()) return;
        var info = Services.Info(MyData);
        if (!Services.IsHandInCondition(info.FinishCondition)) return;
        if (info.IsUnlimit || info.CompletedTimes > 1) Services.OpenHandInDialog(MyData);
        else Services.HandIn(MyData);
    }
''')
    text = replace_method(text, 'private void OnTimeout()', '''\tprivate void OnTimeout()
    {
        Services.RefreshLimitTimeTask(mTaskId, false);
        mCountdown.Hide();
    }
''')
    if re.search(r'\b(?:MeManager|Parsers|Inject|WindowManager|ServiceProxyBase|ConditionHandlerRegistration|ITaskJumpable|ITaskHandIn|LanguageManager|BroadcastManager|NavigateResult)\b', text):
        raise ValueError('An original task row dependency remains unbound')
    return (PREFIX + 'using Zjcs.Official.ActivityBattleUI;\n' + text + '}\n').encode('utf-8')


def build():
    with Apk.current() as apk:
        if apk.version != current_version():
            raise ValueError('Review task row controls before changing the selected source')
        code = apk.source.prepared_path / 'official-code'
        sources = [code / 'client-source' / (name + '.cs') for name in ('BaseTaskListLiteItem', 'TaskListLiteItemForUsually')]
        sources += [code / 'framework-source/Framework/TransformExtensions.cs']
        inputs = apk.source.verify_code_files(sources)
        outputs = {}
        raw = (code / 'client-source/BaseTaskListLiteItem.cs').read_text('utf-8-sig')
        outputs[(DEST / 'BaseTaskListLiteItem.cs').relative_to(ROOT).as_posix()] = migrate_base(raw)
        text = (code / 'client-source/TaskListLiteItemForUsually.cs').read_text('utf-8-sig')
        text = text.replace('MeManager.MainPlayer', 'Services.Player')
        text, count = re.subn(r'WindowManager.Instance.Popup\(\(TaskDetailDialog panel\) =>\s*\{\s*panel.Init\(MyData\);\s*\}\);', 'Services.OpenTaskDetail(MyData);', text)
        if count != 1:
            raise ValueError('Review the original standard task detail action')
        outputs[(DEST / 'TaskListLiteItemForUsually.cs').relative_to(ROOT).as_posix()] = (PREFIX + text + '}\n').encode('utf-8')
        for name in list(outputs):
            outputs[name + '.meta'] = ('fileFormatVersion: 2\nguid: ' + hashlib.md5(('zjcs:home-task-row-runtime:' + name).encode()).hexdigest() + '\n').encode()
        for name in ('scripts/prepare_home_task_row_runtime.py', 'scripts/prepare_home_task_panel_runtime.py',
                     'scripts/prepare_home_auto_increase_runtime.py', 'scripts/official_source.py',
                     'unity/Assets/Game/Runtime/Official/HomeTaskUI/IHomeTaskRowServices.cs',
                     'unity/Assets/Game/Runtime/Official/HomeTaskUI/IHomeTaskRowServices.cs.meta',
                     'unity/Assets/Game/Runtime/Official/ProfessionUI/UIBase.cs',
                     'unity/Assets/Game/Runtime/Official/ProfessionUI/ProfessionUseItemTransformExtensions.cs',
                     'unity/Assets/Game/Runtime/Official/ActivityBattleUI/CountdownText.cs'):
            inputs[name] = sha((ROOT / name).read_bytes())
        receipt = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256, inputs=inputs,
            outputs={name: sha(raw) for name, raw in outputs.items()},
            scope='Original list-row state priority, preview limits, condition/event lifetime, pin feedback, navigation return handling, reward refresh, standard detail/submit and hand-in dispatch. Actual task/reward/navigation/window services and native prefab acceptance remain separate work.')
        return outputs, (json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    outputs, receipt = build()
    if args.check:
        for name, raw in outputs.items():
            if (ROOT / name).read_bytes() != raw:
                raise ValueError('The original task row differs: ' + name)
        if RECEIPT.read_bytes() != receipt:
            raise ValueError('The task row runtime provenance differs')
    else:
        for name, raw in outputs.items():
            write_generated(ROOT / name, raw)
        write_generated(RECEIPT, receipt)
    print('HOME_TASK_ROW_RUNTIME_VERIFIED')
