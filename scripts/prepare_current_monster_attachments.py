"""Stage and install existing monster attachments after battle-model validation."""
import argparse
import copy
import hashlib
import json
import os
import subprocess
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource

GENERATOR = 'scripts/prepare_partner_native_battle_attachments.py'
INVENTORY = 'unity/Assets/Official/Combat/NativeMonsters/inventory.json'
DATA = 'unity/Assets/Official/Combat/NativeMonsters/Resources/Combat/NativeMonsters/attachments.json'
LOADER = 'unity/Assets/Game/Runtime/Offline/ProfessionUI/PartnerNativeBattleAttachments.cs'
HISTORY = 'assets/reference/battle-animation/monster-attachments-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-monster-attachments-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def workspace(path):
    path = path.resolve()
    assert path.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((path / '.zjcs-validation.json').read_bytes())
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    return path


def clean(paths):
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT)
                .decode().split('\0'))
    for path in paths: assert path not in dirty, path


def stage(work):
    work = workspace(work)
    clean((INVENTORY, DATA, DATA + '.meta', LOADER, HISTORY, GENERATOR))
    assert not (ROOT / RECEIPT).exists()
    inventory_raw, old_raw, loader_raw, history_raw, generator_raw = [(ROOT / p).read_bytes()
        for p in (INVENTORY, DATA, LOADER, HISTORY, GENERATOR)]
    inventory, old, history = json.loads(inventory_raw), json.loads(old_raw), json.loads(history_raw)
    assert old['manifest'] == history['manifest'] == inventory['manifest'] == '884_156692'
    assert history['output']['sha256'] == sha(old_raw)
    data_meta = sha((ROOT / (DATA + '.meta')).read_bytes())
    ids = {row['entityId'] for row in old['partners']}
    assert len(ids) == len(old['partners']) == 71
    selected = copy.deepcopy(inventory)
    selected['models'] = [row for row in selected['models'] if row['entityId'] in ids]
    assert {row['entityId'] for row in selected['models']} == ids
    selection = work / 'existing-monster-selection.json'
    selection.write_text(json.dumps(selected, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    source = generator_raw.decode('utf-8-sig')
    changes = {
        "if apk.version != selected['manifest']:": "if apk.version != '911_156995':",
        "                row['components'].append(dict(type=component.type.name, sourceKey=key(component)))\n                continue":
            "                entry = dict(type=component.type.name, sourceKey=key(component))\n"
            "                if component.type.name == 'SortingGroup':\n"
            "                    entry.update(fields=component.read_typetree(), references={})\n"
            "                    objects.append(dict(source=apk.provenance(component), object_sha256=hashlib.sha256(component.get_raw_data()).hexdigest(), fields=entry['fields']))\n"
            "                row['components'].append(entry)\n                continue",
    }
    for before, after in changes.items():
        assert source.count(before) == 1, before
        source = source.replace(before, after)
    os.environ['PATH'] = 'D:/Tool/Unity/Editor/Data/NetCoreRuntime' + os.pathsep + os.environ.get('PATH', '')
    namespace = {'__file__': str(ROOT / GENERATOR), '__name__': 'current_monster_attachments'}
    exec(compile(source, str(ROOT / GENERATOR), 'exec'), namespace)
    namespace['build'](work, monsters=True, inventory=selection)
    payload = (work / 'monster-native-attachments.json').read_bytes()
    proof = json.loads((work / 'monster-native-attachments-source-manifest.json').read_bytes())
    current = json.loads(payload)
    assert proof['manifest'] == current['manifest'] == '911_156995'
    stripped = copy.deepcopy(current['partners'])
    groups = [(row, node, component) for row in stripped for node in row['nodes']
              for component in node['components'] if component['type'] == 'SortingGroup']
    assert len(groups) == 1 and groups[0][0]['entityId'] == 3803 and groups[0][1]['name'] == 'MonsterModel_3803'
    component = groups[0][2]
    assert set(component) == {'type', 'sourceKey', 'fields', 'references'}
    del component['fields'], component['references']
    assert stripped == old['partners']
    source_info = OfficialSource()
    assert source_info.version == '911_156995'
    for path, raw in ((INVENTORY, inventory_raw), (DATA, old_raw), (LOADER, loader_raw),
                      (HISTORY, history_raw), (GENERATOR, generator_raw)):
        assert (ROOT / path).read_bytes() == raw, path
    assert sha((ROOT / (DATA + '.meta')).read_bytes()) == data_meta
    proof.update(apk_sha256=source_info.apk_sha256, format_changed=True, installed=False,
                 selection={'path': INVENTORY, 'sha256': sha(inventory_raw), 'entity_ids': sorted(ids)},
                 generator={'path': GENERATOR, 'sha256': sha(generator_raw)},
                 binding_tool={'path': Path(__file__).relative_to(ROOT).as_posix(),
                               'sha256': sha(Path(__file__).read_bytes())},
                 history={'path': HISTORY, 'sha256': sha(history_raw)},
                 loader={'path': LOADER, 'sha256': sha(loader_raw)},
                 previous_sha256=sha(old_raw), output_sha256=sha(payload), meta_sha256=data_meta)
    (work / 'plan.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Staged existing monster attachment graphs including the original 3803 sorting group.')


def install(work, test_work, result):
    work, test_work, result = workspace(work), workspace(test_work), result.resolve()
    assert result.is_relative_to(test_work)
    clean((INVENTORY, DATA, DATA + '.meta', LOADER, HISTORY, GENERATOR))
    assert not (ROOT / RECEIPT).exists()
    plan = json.loads((work / 'plan.json').read_bytes())
    assert plan['manifest'] == '911_156995' and plan['format_changed'] and not plan['installed']
    assert sha(Path(__file__).read_bytes()) == plan['binding_tool']['sha256']
    for key in ('selection', 'history', 'generator', 'loader'):
        row = plan[key]
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256'], row['path']
    assert sha((ROOT / DATA).read_bytes()) == plan['previous_sha256']
    assert sha((ROOT / (DATA + '.meta')).read_bytes()) == plan['meta_sha256']
    payload = (work / 'monster-native-attachments.json').read_bytes()
    assert sha(payload) == plan['output_sha256']
    assert (test_work / 'source' / DATA).read_bytes() == payload
    assert sha((test_work / 'source' / LOADER).read_bytes()) == plan['loader']['sha256']
    assert json.loads((result / 'native-hit-result.json').read_bytes())['passed'] is True
    assert (result / 'monster-3803-native-sorting.png').is_file()
    log = (result / 'editor.log').read_text(encoding='utf-8', errors='replace')
    assert 'Current 3803 native sorting group, actual battle rendering and restoration passed.' in log
    plan['installed'] = True
    plan['operation'] = 'Install the existing monster attachment graphs and original 3803 sorting fields after actual battle-model rendering and cleanup validation.'
    plan['output'] = {'path': DATA, 'sha256': sha(payload)}
    (ROOT / DATA).write_bytes(payload)
    (ROOT / RECEIPT).write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Installed verified current monster attachment graphs.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--test-work', type=Path)
    parser.add_argument('--result', type=Path)
    args = parser.parse_args()
    if args.test_work:
        assert args.result
        install(args.work, args.test_work, args.result)
    else:
        assert not args.result
        stage(args.work)
