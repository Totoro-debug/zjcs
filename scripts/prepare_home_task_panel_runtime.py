"""Migrate the fixed-source native task pagination controllers, preserving their original execution order."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_apk import Apk, ROOT
from prepare_home_income_item_details import write_generated

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/HomeTaskUI'
RECEIPT = ROOT / 'assets/reference/home-task-panel-runtime-source-manifest.json'
NAMES = ('IPanelAnchor', 'ITaskPartialList', 'TaskTab', 'BaseTaskSubPanel',
         'TaskSubPanelForUsually', 'TaskSubPanelForDelegateTask', 'TaskPanel')
PREFIX = '''// Fixed official task panel; state and window operations remain explicit host services.
using System;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using TabItem = Zjcs.Official.WorldUI.WorldTabItem;
using TabGroup = Zjcs.Official.WorldUI.WorldTabGroup;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
namespace Zjcs.Official.HomeTaskUI
{
'''


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def first_argument(text):
    depth, quoted, escaped = 0, False, False
    for index, char in enumerate(text):
        if escaped:
            escaped = False
        elif quoted and char == '\\':
            escaped = True
        elif char == '"':
            quoted = not quoted
        elif not quoted:
            if char in '([{':
                depth += 1
            elif char in ')]}':
                depth -= 1
            elif char == ',' and depth == 0:
                return text[:index]
    raise ValueError('Review the original diagnostic argument: ' + text)


def diagnostics(text):
    pattern = re.compile(r'(?P<indent>[\t ]+)(?:GLogger(?:Error|Warn)InterpolatedStringHandler )?message = new GLogger(?P<level>Error|Warn)InterpolatedStringHandler\([^\n]+\);\s*if \(enabled\)\s*\{(?P<body>.*?)\}\s*Log.(?P=level)\(ref message, [^\n]+\);', re.S)

    def convert(match):
        parts = []
        for line in match['body'].splitlines():
            line = line.strip()
            if not line:
                continue
            found = re.fullmatch(r'message.Append(Literal|Formatted)\((.*)\);', line)
            if found is None:
                raise ValueError('Review the original task diagnostic: ' + line)
            parts.append(found[2] if found[1] == 'Literal' else first_argument(found[2]))
        return match['indent'] + 'Debug.Log' + ('Warning' if match['level'] == 'Warn' else 'Error') + '(string.Concat(new object[] { ' + ', '.join(parts) + ' }));'

    result = pattern.sub(convert, text)
    result = re.sub(r'^\s*GLoggerErrorInterpolatedStringHandler message;\n', '\n', result, flags=re.M)
    result = re.sub(r'^\s*bool enabled;\n', '\n', result, flags=re.M)
    if 'GLogger' in result or 'Log.Error' in result:
        raise ValueError('An original task diagnostic remains unbound')
    return result


def migrate(name, text):
    text = re.sub(r'^using (?:Common|Framework(?:\.Logging(?:\.InterpolatedStringHandler)?)?|UnityEngine.UI.Ext);\n', '', text, flags=re.M)
    text = re.sub(r'^\s*//IL_[^\n]*\n', '', text, flags=re.M)
    text = re.sub(r'^\[UIWindow\([^\n]+\)\]\n', '', text, flags=re.M)
    if name in ('TaskPanel', 'BaseTaskSubPanel'):
        text = text.replace('\n{\n', '\n{\n\tpublic IHomeTaskPanelServices Services { get; set; }\n', 1)
    text = text.replace('StateSwitcher<', 'WorldStateSwitcher<')
    text = diagnostics(text)
    for before, after in (
        ('MeManager.MainPlayer.IsFunctionLimit(FunctionType.Task, (int)taskType)', 'Services.IsTaskFunctionLimited(taskType)'),
        ('MeManager.MainPlayer.IsFunctionLimit(FunctionType.Task, (int)it)', 'Services.IsTaskFunctionLimited(it)'),
        ('MeManager.MainPlayer.TaskManager.GetByTaskType(taskType2)?.Count ?? 0', 'Services.TaskCount(taskType2)'),
        ('MeManager.MainPlayer.TaskRecord.GetTaskRemainCompleteCount(TaskType.Delegate)', 'Services.DelegateRemainingCount'),
        ('Parsers.GameSettings.TaskSettings.DelegateTaskInitCompleteCount', 'Services.DelegateInitialCount'),
        ('MeManager.MainPlayer', 'Services.Player'),
        ('taskData.TaskState == TaskState.Received', 'Services.IsReceived(taskData)'),
        ('LanguageUtils.GetEnumName(currentTab)', 'Services.TaskTypeTitleKey(currentTab)'),
        ('((Component)this).gameObject.GetFullName()', 'Services.GetFullName(gameObject)'),
        ('JsonUtils.ToJson(mSelectedTypes)', 'Services.DescribeTaskTypes(mSelectedTypes)'),
    ):
        text = text.replace(before, after)
    if name == 'TaskSubPanelForDelegateTask':
        text, count = re.subn(r'WindowManager.Instance.Popup\(\(RuleDialog tip\) =>\s*\{\s*tip.SetRule\("CommissionTaskRule"\);\s*\}\);',
                             'Services.ShowRule("CommissionTaskRule");', text)
        if count != 1:
            raise ValueError('Review the original commission rule action')
    if re.search(r'\b(?:MeManager|Parsers|WindowManager|LanguageUtils|JsonUtils|FunctionType|TaskState|UIWindow)\b', text):
        raise ValueError('An original task dependency remains unbound: ' + name)
    return (PREFIX + text + '}\n').encode('utf-8')


def build():
    with Apk.current() as apk:
        if apk.version != current_version():
            raise ValueError('Review native task controllers before changing the fixed source')
        code = apk.source.prepared_path / 'official-code'
        sources = [code / 'client-source' / (name + '.cs') for name in NAMES]
        sources += [code / 'common-source/Common/TaskType.cs',
                    code / 'framework-firstpass-source/Framework/GAction.cs',
                    code / 'client-source/UnityEngine.UI.Ext/TabGroup.cs',
                    code / 'client-source/UnityEngine.UI.Ext/TabItem.cs',
                    code / 'client-source/PanelTitle.cs']
        inputs = apk.source.verify_code_files(sources)
        outputs = {}
        for name in NAMES:
            path = DEST / (name + '.cs')
            outputs[path.relative_to(ROOT).as_posix()] = migrate(name, (code / 'client-source' / (name + '.cs')).read_text('utf-8-sig'))
        path = DEST / 'TaskType.cs'
        outputs[path.relative_to(ROOT).as_posix()] = ((code / 'common-source/Common/TaskType.cs').read_text('utf-8-sig')
            .replace('namespace Common;', 'namespace Zjcs.Official.HomeTaskUI\n{') + '}\n').encode('utf-8')
        for name in list(outputs):
            outputs[name + '.meta'] = ('fileFormatVersion: 2\nguid: ' + hashlib.md5(('zjcs:home-task-panel-runtime:' + name).encode()).hexdigest() + '\n').encode()
        for name in ('scripts/prepare_home_task_panel_runtime.py', 'scripts/official_source.py', 'scripts/official_apk.py',
                     'unity/Assets/Game/Runtime/Official/HomeTaskUI/IHomeTaskPanelServices.cs',
                     'unity/Assets/Game/Runtime/Official/HomeTaskUI/IHomeTaskPanelServices.cs.meta'):
            inputs[name] = sha((ROOT / name).read_bytes())
        shared = ['Official/WorldUI/WorldTabGroup.cs', 'Official/WorldUI/WorldTabItem.cs',
                  'Official/WorldUI/WorldStateSwitcher.cs', 'Official/WorldUI/WorldMultiLanguageText.cs',
                  'Official/ProfessionUI/PanelTitle.cs', 'Official/ProfessionUI/GAction.cs', 'Official/ProfessionUI/UIBase.cs']
        for name in shared:
            path = ROOT / 'unity/Assets/Game/Runtime' / name
            inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        receipt = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256, inputs=inputs,
            outputs={name: sha(raw) for name, raw in outputs.items()},
            scope='Original native task tab routing, subpanel visibility/count state and commission-rule action. Explicit task/function/profile/window services; full native prefab binding, lists and building acceptance remain separate work.')
        return outputs, (json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    outputs, receipt = build()
    if args.check:
        for name, raw in outputs.items():
            if (ROOT / name).read_bytes() != raw:
                raise ValueError('The native task runtime differs: ' + name)
        if RECEIPT.read_bytes() != receipt:
            raise ValueError('The native task runtime provenance differs')
    else:
        for name, raw in outputs.items():
            write_generated(ROOT / name, raw)
        write_generated(RECEIPT, receipt)
    print('HOME_TASK_PANEL_RUNTIME_VERIFIED')
