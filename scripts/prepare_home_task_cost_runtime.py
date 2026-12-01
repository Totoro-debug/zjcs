"""Port the original delegate completion-cost control with explicit profile queries."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_source import OfficialSource, ROOT
from prepare_home_income_item_details import write_generated

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/HomeTaskCostUI'
RECEIPT = ROOT / 'assets/reference/home-task-cost-runtime-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    source = OfficialSource()
    original = source.prepared_path / 'official-code/client-source/TaskCostAppointItem.cs'
    inputs = source.verify_code_files([original])
    text = original.read_text('utf-8-sig').replace('using Common;\n', '')
    text = text.replace('public class TaskCostAppointItem : MonoBehaviour\n{',
        'public class TaskCostAppointItem : MonoBehaviour\n{\n\tpublic IHomeTaskCostServices Services { get; set; }')
    for old, new in (
        ('StateSwitcher<', 'Zjcs.Official.WorldUI.WorldStateSwitcher<'),
        ('MeManager.MainPlayer.TaskRecord.GetTaskRemainCompleteCount', 'Services.GetTaskRemainCompleteCount'),
        ('MeManager.MainPlayer.HasItem', 'Services.HasItem'),
        ('MeManager.MainPlayer', 'Services.Player'),
        ('Parsers.GameSettings.TaskSettings.DelegateTaskAddCountItemId', 'Services.DelegateTaskAddCountItemId'),
        ('itemData.Id', 'itemData.Info.ClassId'),
    ):
        text = text.replace(old, new)
    if re.search(r'\b(?:MeManager|Parsers)\b', text):
        raise ValueError('An original task-cost dependency remains unbound')
    text = ('// Fixed official completion-cost view; the host supplies committed daily/inventory state.\n'
        'using Zjcs.Official.HomeTaskUI;\nusing Zjcs.Official.HomeCurrencyWindowsUI;\n'
        'namespace Zjcs.Official.HomeTaskCostUI\n{\n' + text + '}\n')
    outputs = {(DEST / 'TaskCostAppointItem.cs').relative_to(ROOT).as_posix(): text.encode('utf8')}
    assembly = dict(name='Zjcs.Official.HomeTaskCostUI', references=[
        'Zjcs.Official.HomeTaskUI', 'Zjcs.Official.HomeCurrencyWindowsUI',
        'Zjcs.Official.WorldUI', 'Zjcs.Official.ProfessionUI'])
    outputs[(DEST / 'Zjcs.Official.HomeTaskCostUI.asmdef').relative_to(ROOT).as_posix()] = (
        json.dumps(assembly, indent=2) + '\n').encode('utf8')
    adapter = DEST / 'IHomeTaskCostServices.cs'
    inputs[adapter.relative_to(ROOT).as_posix()] = sha(adapter.read_bytes())
    for path in [DEST] + [ROOT / name for name in outputs] + [adapter]:
        name = path.relative_to(ROOT).as_posix()
        raw = 'fileFormatVersion: 2\nguid: ' + hashlib.md5(('zjcs:home-task-cost:' + name).encode()).hexdigest() + '\n'
        if path == DEST:
            raw += 'folderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n'
        outputs[name + '.meta'] = raw.encode('utf8')
    for path in (Path(__file__), ROOT / 'scripts/official_source.py',
                 ROOT / 'unity/Assets/Game/Runtime/Official/HomeTaskUI/HomeTaskServices.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Official/HomeCurrencyWindowsUI/PlayerCostMoneyContent.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs={name: sha(raw) for name, raw in outputs.items()},
        scope='Original task completion cost state, free-count/scroll branches and inventory-event lifecycle. '
        'Existing native PlayerCostMoneyContent is reused. The view does not mutate daily counts or inventory; '
        'actual window ownership, submit transaction and building acceptance remain required.')
    return outputs, (json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    outputs, receipt = build()
    if args.check:
        for name, raw in outputs.items():
            if (ROOT / name).read_bytes() != raw:
                raise ValueError('Original task-cost output differs: ' + name)
        if RECEIPT.read_bytes() != receipt:
            raise ValueError('Original task-cost provenance differs')
    else:
        for name, raw in outputs.items():
            write_generated(ROOT / name, raw)
        write_generated(RECEIPT, receipt)
    print('HOME_TASK_COST_RUNTIME_VERIFIED')
