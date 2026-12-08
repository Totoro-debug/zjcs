"""Stage and install current partner attachment graphs after isolated validation."""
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
DATA = 'unity/Assets/Official/Combat/NativePartnerAssets/Resources/Combat/NativePartnerAssets/attachments.json'
LOADER = 'unity/Assets/Game/Runtime/Offline/ProfessionUI/PartnerNativeBattleAttachments.cs'
HISTORY = 'assets/reference/partner-native-attachments-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-partner-attachments-source-manifest.json'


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
    clean((DATA, DATA + '.meta', LOADER, HISTORY, GENERATOR))
    assert not (ROOT / RECEIPT).exists()
    old_raw, loader_raw, history_raw, generator_raw = [(ROOT / p).read_bytes()
                                                        for p in (DATA, LOADER, HISTORY, GENERATOR)]
    old, history = json.loads(old_raw), json.loads(history_raw)
    assert old['manifest'] == history['manifest'] == '884_156692'
    assert history['output']['sha256'] == sha(old_raw)
    data_meta = sha((ROOT / (DATA + '.meta')).read_bytes())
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
    namespace = {'__file__': str(ROOT / GENERATOR), '__name__': 'current_partner_attachments'}
    exec(compile(source, str(ROOT / GENERATOR), 'exec'), namespace)
    namespace['build'](work)
    payload = (work / 'partner-native-attachments.json').read_bytes()
    proof = json.loads((work / 'partner-native-attachments-source-manifest.json').read_bytes())
    current = json.loads(payload)
    assert proof['manifest'] == current['manifest'] == '911_156995'
    assert len(current['partners']) == len(old['partners']) == 34
    stripped = copy.deepcopy(current['partners'])
    for partner in stripped:
        groups = [(node, component) for node in partner['nodes'] for component in node['components']
                  if component['type'] == 'SortingGroup']
        assert len(groups) == 1 and groups[0][0]['name'] == 'StatusContent'
        groups[0][0]['components'].remove(groups[0][1])
    assert stripped == old['partners']
    text = loader_raw.decode('utf-8-sig').replace('\r\n', '\n')
    before = '                    if (Equals(component["type"], "AttachAgent"))'
    after = '''                    if (Equals(component["type"], "SortingGroup"))
                    {
                        if (go.GetComponent<UnityEngine.Rendering.SortingGroup>())
                            throw new InvalidOperationException("Original sorting group already exists.");
                        var sorting = go.AddComponent<UnityEngine.Rendering.SortingGroup>();
                        sorting.sortingLayerID = Convert.ToInt32(fields["m_SortingLayerID"]);
                        sorting.sortingOrder = Convert.ToInt32(fields["m_SortingOrder"]);
                        sorting.sortAtRoot = Flag(fields, "m_SortAtRoot");
                        sorting.enabled = Flag(fields, "m_Enabled");
                    }
                    else if (Equals(component["type"], "AttachAgent"))'''
    assert text.count(before) == 1
    new_loader = text.replace(before, after).encode('utf-8')
    source_info = OfficialSource()
    assert source_info.version == '911_156995'
    assert (ROOT / DATA).read_bytes() == old_raw and (ROOT / LOADER).read_bytes() == loader_raw
    assert (ROOT / HISTORY).read_bytes() == history_raw and (ROOT / GENERATOR).read_bytes() == generator_raw
    assert sha((ROOT / (DATA + '.meta')).read_bytes()) == data_meta
    proof.update(apk_sha256=source_info.apk_sha256, format_changed=True, installed=False,
                 generator={'path': GENERATOR, 'sha256': sha(generator_raw)},
                 binding_tool={'path': Path(__file__).relative_to(ROOT).as_posix(),
                               'sha256': sha(Path(__file__).read_bytes())},
                 history={'path': HISTORY, 'sha256': sha(history_raw)},
                 previous_outputs={DATA: sha(old_raw), LOADER: sha(loader_raw)},
                 outputs={DATA: sha(payload), LOADER: sha(new_loader)}, meta_sha256=data_meta)
    (work / 'PartnerNativeBattleAttachments.cs').write_bytes(new_loader)
    (work / 'plan.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Staged 34 existing partner attachment graphs and their native sorting groups.')


def install(work, test_work):
    work, test_work = workspace(work), workspace(test_work)
    clean((DATA, DATA + '.meta', LOADER, HISTORY, GENERATOR))
    assert not (ROOT / RECEIPT).exists()
    plan = json.loads((work / 'plan.json').read_bytes())
    assert plan['manifest'] == '911_156995' and plan['format_changed'] and not plan['installed']
    assert sha(Path(__file__).read_bytes()) == plan['binding_tool']['sha256']
    for path, digest in plan['previous_outputs'].items(): assert sha((ROOT / path).read_bytes()) == digest, path
    assert sha((ROOT / HISTORY).read_bytes()) == plan['history']['sha256']
    assert sha((ROOT / GENERATOR).read_bytes()) == plan['generator']['sha256']
    assert sha((ROOT / (DATA + '.meta')).read_bytes()) == plan['meta_sha256']
    selection = plan['selection']
    assert sha((ROOT / selection['path']).read_bytes()) == selection['sha256']
    project = test_work / 'native-battle-unity'
    payload = (work / 'partner-native-attachments.json').read_bytes()
    loader = (work / 'PartnerNativeBattleAttachments.cs').read_bytes()
    assert sha(payload) == plan['outputs'][DATA] and sha(loader) == plan['outputs'][LOADER]
    assert (project / ('Assets/' + DATA.removeprefix('unity/Assets/'))).read_bytes() == payload
    assert (project / ('Assets/' + LOADER.removeprefix('unity/Assets/'))).read_bytes() == loader
    log = (test_work / 'editor.log').read_text(encoding='utf-8', errors='replace')
    assert 'PARTNER_NATIVE_ATTACHMENTS_PASSED' in log
    assert len(list(test_work.glob('attachments-*.png'))) == 34
    plan['installed'] = True
    plan['operation'] = 'Install existing partner attachment graphs and native status sorting groups after isolated actor, animation and visual validation.'
    plan['output'] = {'path': DATA, 'sha256': sha(payload)}
    (ROOT / DATA).write_bytes(payload)
    (ROOT / LOADER).write_bytes(loader)
    (ROOT / RECEIPT).write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Installed verified current partner attachment graphs.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--test-work', type=Path)
    args = parser.parse_args()
    if args.test_work: install(args.work, args.test_work)
    else: stage(args.work)
