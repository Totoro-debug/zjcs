"""Port the original task list data source and pooled-cell callbacks for the fixed native UI."""
from official_source import current_version
import argparse
import hashlib
import json
import re
from pathlib import Path

from official_apk import Apk, ROOT
from prepare_home_income_item_details import write_generated
from prepare_home_task_panel_runtime import PREFIX, diagnostics

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/HomeTaskUI'
RECEIPT = ROOT / 'assets/reference/home-task-list-runtime-source-manifest.json'
NAMES = ('TaskPartialList', 'TaskPartialListPrefabSource', 'TaskItemInfo', 'TaskItemType',
         'LoopScrollFuncInfo', 'ITaskListTitleItem', 'ITaskListLiteItem')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    with Apk.current() as apk:
        if apk.version != current_version():
            raise ValueError('Review task list behavior before changing the fixed source')
        code = apk.source.prepared_path / 'official-code'
        inputs = apk.source.verify_code_files([code / 'client-source' / (name + '.cs') for name in NAMES]
            + [code / 'common-source/Common/MathUtils.cs'])
        outputs = {}
        for name in NAMES:
            text = (code / 'client-source' / (name + '.cs')).read_text('utf-8-sig')
            text = re.sub(r'^using (?:Common|Framework(?:\.Logging(?:\.InterpolatedStringHandler)?)?);\n', '', text, flags=re.M)
            if name == 'TaskPartialList':
                text = text.replace('\n{\n', '\n{\n\tpublic IHomeTaskListServices Services { get; set; }\n', 1)
                text = text.replace('StateSwitcher<', 'WorldStateSwitcher<')
                text = text.replace('MeManager.MainPlayer.TaskManager', 'Services.Tasks')
                text = text.replace('foreach (KeyValuePair<long, PlayerTask> item in Services.Tasks)', 'foreach (PlayerTask item in Services.Tasks)')
                text = text.replace('PlayerTask value = item.Value;', 'PlayerTask value = item;')
                text = text.replace('taskInfo.TaskType != taskType', 'Services.TaskTypeOf(task) != taskType')
                text = text.replace('MeManager.MainPlayer', 'Services.Player')
                text = text.replace('Singleton<PlayerTaskComparer>.Instance.DefaultComparer(Services.Player, a, b)', 'Services.CompareTasks(a, b)')
                text = text.replace('MathUtils.Clamp(posValue, 0f, 1f)', 'Math.Max(0f, Math.Min(1f, posValue))')
                text = diagnostics(text)
            if re.search(r'\b(?:MeManager|Parsers|Singleton|MathUtils|GLogger\w*)\b', text):
                raise ValueError('An original task list dependency remains unbound: ' + name)
            path = DEST / (name + '.cs')
            outputs[path.relative_to(ROOT).as_posix()] = (PREFIX + text + '}\n').encode('utf-8')
        for name in list(outputs):
            outputs[name + '.meta'] = ('fileFormatVersion: 2\nguid: ' + hashlib.md5(('zjcs:home-task-list-runtime:' + name).encode()).hexdigest() + '\n').encode()
        for name in ('scripts/prepare_home_task_list_runtime.py', 'scripts/prepare_home_task_panel_runtime.py',
                     'scripts/official_source.py', 'scripts/official_apk.py',
                     'unity/Assets/Game/Runtime/Official/HomeTaskUI/IHomeTaskListServices.cs',
                     'unity/Assets/Game/Runtime/Official/HomeTaskUI/IHomeTaskListServices.cs.meta',
                     'unity/Assets/Game/Runtime/Official/HomeTaskUI/ITaskPartialList.cs'):
            inputs[name] = sha((ROOT / name).read_bytes())
        for name in ('LoopScrollRectBase', 'LoopScrollRectMulti', 'LoopVerticalScrollRectMulti', 'LoopScrollMultiPrefabSource'):
            path = ROOT / 'unity/Assets/Game/Runtime/Official/WorldUI/LoopScroll' / (name + '.cs')
            inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        receipt = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256, inputs=inputs,
            outputs={name: sha(raw) for name, raw in outputs.items()},
            scope='Original task type/display filtering, sort dispatch, grouped rows, scroll reset/restore and typed pooled-cell callbacks. Actual task sources/comparers and row prefabs remain host bindings; no native building acceptance.')
        return outputs, (json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    outputs, receipt = build()
    if args.check:
        for name, raw in outputs.items():
            if (ROOT / name).read_bytes() != raw:
                raise ValueError('The original task list runtime differs: ' + name)
        if RECEIPT.read_bytes() != receipt:
            raise ValueError('The task list runtime provenance differs')
    else:
        for name, raw in outputs.items():
            write_generated(ROOT / name, raw)
        write_generated(RECEIPT, receipt)
    print('HOME_TASK_LIST_RUNTIME_VERIFIED')
