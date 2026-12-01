"""Finalize current staged weapon prefabs, preserve local identities, and install compatible formats."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re

from bind_current_materials import sha
from official_apk import ROOT
from prepare_current_partner_native import documents
from replace_current_shader_supplements import encode


RECEIPT = 'assets/reference/current-weapon-prefabs-source-manifest.json'
CATALOG = 'unity/Assets/Game/Resources/Combat/Weapons/native-prefabs.json'


def shape(value):
    if isinstance(value, dict):
        return {k: shape(v) for k, v in value.items()}
    return 'array' if isinstance(value, list) else 'scalar'


def schemas(raw):
    result = set()
    for document in documents(raw.decode('utf-8-sig').replace('\r\n', '\n')).values():
        kind, data = next(iter(document.items()))
        script = data.get('m_Script', {}).get('guid', '')
        result.add((kind, script, json.dumps(shape(data), sort_keys=True, separators=(',', ':'))))
    return result


def install(work):
    assert not (ROOT / RECEIPT).exists()
    stage = json.loads((work / 'prefab-plan.json').read_bytes())
    assert len(stage['roots']) == 390 and len(stage['outputs']) == 780
    loader_path = 'assets/reference/current-weapon-loader-assets-source-manifest.json'
    loader_raw = (ROOT / loader_path).read_bytes()
    loaders = json.loads(loader_raw)
    assert loaders['manifest'] == stage['manifest']
    choices = {}
    for pending in stage['pending_dependencies']:
        matches = [row for row in loaders['loaders'].values()
            if row['source']['bundle'] == pending['source']['bundle']
            and row['source']['path_id'] == pending['source']['path_id']
            and row['object_sha256'] == pending['object_sha256']]
        assert len(matches) == 1, pending
        pid = pending['source']['path_id']
        assert pid not in choices or choices[pid] == matches[0]['pointer']
        choices[pid] = matches[0]['pointer']
    stage['resolved_loader_dependencies'] = deepcopy(stage['pending_dependencies'])
    stage['pending_dependencies'] = []
    replacements = 0
    old_formats, new_formats = set(), set()
    for row in stage['outputs']:
        path = row['path']
        target = work / 'prefab-staged' / path
        raw = target.read_bytes()
        assert sha(raw) == row['sha256']
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256'], path
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256'], path
        if path.endswith('.prefab'):
            def substitute(match):
                nonlocal replacements
                pid = match[2].decode()
                assert pid in choices, (path, pid)
                pointer = choices[pid]
                replacements += 1
                return ('{fileID: ' + str(pointer['fileID']) + ', guid: ' + pointer['guid'] + ', type: ' + str(pointer['type']) + '}').encode()
            raw = re.sub(rb'\{originalCAB: ([^,}\r\n]+), originalPathID: (-?\d+)\}', substitute, raw)
            assert b'originalCAB:' not in raw and b'originalPathID:' not in raw, path
            before = (ROOT / path).read_bytes()
            old_formats.update(schemas(before))
            new_formats.update(schemas(raw))
        row['sha256'] = sha(raw)
        target.write_bytes(raw)
    assert replacements == len(stage['resolved_loader_dependencies'])
    changes = new_formats - old_formats
    (work / 'prefab-format-differences.json').write_bytes(encode([dict(kind=k, script=s, shape=json.loads(f)) for k, s, f in sorted(changes)]))
    assert not changes, 'Current prefab component layouts changed; validate the changed formats before installation'
    # The public resource paths and catalog keys stay fixed. Source version is
    # updated only after the entire existing selection is ready to install.
    raw = (ROOT / CATALOG).read_bytes()
    data = json.loads(raw)
    assert len(data['graphs']) == 390
    data['manifest'] = stage['manifest']
    payload = encode(data)
    (work / 'prefab-staged' / CATALOG).parent.mkdir(parents=True, exist_ok=True)
    (work / 'prefab-staged' / CATALOG).write_bytes(payload)
    stage['outputs'].append(dict(path=CATALOG, previous_sha256=sha(raw), sha256=sha(payload),
        meta_sha256=sha((ROOT / (CATALOG + '.meta')).read_bytes())))
    stage['inputs'].append(dict(path=loader_path, sha256=sha(loader_raw)))
    stage['finalizer'] = dict(path='scripts/install_current_weapon_prefabs.py', sha256=sha(Path(__file__).read_bytes()))
    for row in stage['inputs'] + [stage['generator'], stage['finalizer']]:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256'], row['path']
    for row in stage['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256'], row['path']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256'], row['path']
        assert sha((work / 'prefab-staged' / row['path']).read_bytes()) == row['sha256']
    for row in stage['outputs']:
        (ROOT / row['path']).write_bytes((work / 'prefab-staged' / row['path']).read_bytes())
    stage['format_comparison'] = dict(existing_component_schemas=len(old_formats), current_component_schemas=len(new_formats),
        changed_schemas=0, policy='Component class/script and complete serialized field layout match an existing component schema; arrays and scalar contents may change. Direct replacement without runtime validation.')
    (ROOT / RECEIPT).write_bytes(encode(stage))
    print('Installed current weapon prefabs:', len(stage['roots']), 'files:', len(stage['outputs']),
        'resolved loader references:', replacements, 'changed component formats:', len(changes), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    work = args.work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    install(work)
