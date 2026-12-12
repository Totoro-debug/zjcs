"""Port the original delegate list state filter, comparer and first-entry sequence."""
from official_source import current_version
import argparse
import hashlib
import json
import re
from official_apk import Apk, ROOT
from prepare_home_income_item_details import write_generated
from prepare_home_task_panel_runtime import PREFIX

DEST = 'unity/Assets/Game/Runtime/Official/HomeTaskUI/'
RECEIPT = ROOT / 'assets/reference/home-delegate-task-list-runtime-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    with Apk.current() as apk:
        if apk.version != current_version():
            raise ValueError('Review delegate lists before changing the selected source')
        code = apk.source.prepared_path / 'official-code'
        path = code / 'client-source/TaskPartialListForDelegateTask.cs'
        inputs = apk.source.verify_code_files([path, code / 'common-source/Common/PlayerTaskComparer.cs'])
        text = path.read_text('utf-8-sig')
        text = re.sub(r'^using (?:Common|Framework);\n', '', text, flags=re.M)
        text = text.replace('task.TaskState != TaskState.Received', '!DelegateServices.IsReceived(task)')
        text = text.replace('Singleton<PlayerTaskComparer>.Instance.DelegateTaskComparer(MeManager.MainPlayer, a, b)',
                            'DelegateServices.CompareDelegateTasks(a, b)')
        text = text.replace('\n{\n', '\n{\n    private IHomeDelegateTaskListServices DelegateServices => (IHomeDelegateTaskListServices)Services;\n', 1)
        if re.search(r'\b(?:TaskState|Singleton|MeManager|Parsers)\b', text):
            raise ValueError('An original delegate list dependency remains unbound')
        outputs = {DEST + 'TaskPartialListForDelegateTask.cs':
            (PREFIX + 'using Zjcs.Official.PartnersUI;\n' + text + '}\n').encode('utf-8')}
        for name in list(outputs):
            outputs[name + '.meta'] = ('fileFormatVersion: 2\nguid: ' + hashlib.md5(('zjcs:home-delegate-task-list-runtime:' + name).encode()).hexdigest() + '\n').encode()
        for name in ('scripts/prepare_home_delegate_task_list_runtime.py', 'scripts/prepare_home_task_panel_runtime.py',
                     'scripts/official_source.py', DEST + 'IHomeDelegateTaskListServices.cs',
                     DEST + 'IHomeDelegateTaskListServices.cs.meta', DEST + 'TaskPartialList.cs',
                     DEST + 'TaskListLiteItemForDelegateTask.cs',
                     'unity/Assets/Game/Runtime/Official/PartnersUI/ListItemShowSequence.cs'):
            inputs[name] = sha((ROOT / name).read_bytes())
        receipt = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256, inputs=inputs,
            outputs={name: sha(raw) for name, raw in outputs.items()},
            scope='Original delegate list filters received instances after shared visibility/sorting, uses the distinct delegate comparer and binds entrance sequence only during first refresh after enable. Pool return clears queued entrance and row targets. Actual profile/prefab bindings remain separate work.')
        return outputs, (json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    outputs, receipt = build()
    if args.check:
        for name, raw in outputs.items():
            if (ROOT / name).read_bytes() != raw:
                raise ValueError('The original delegate list differs: ' + name)
        if RECEIPT.read_bytes() != receipt:
            raise ValueError('The delegate list provenance differs')
    else:
        for name, raw in outputs.items():
            write_generated(ROOT / name, raw)
        write_generated(RECEIPT, receipt)
    print('HOME_DELEGATE_TASK_LIST_RUNTIME_VERIFIED')
