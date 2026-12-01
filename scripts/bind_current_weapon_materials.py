"""Bind existing weapon material fields and resolved dependencies to the current source."""
import argparse
from collections import defaultdict
from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess

import yaml

from bind_current_material_fields import compare
from bind_current_materials import sha
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from replace_current_shader_supplements import encode


HISTORICAL = (
    'assets/reference/profession-ui/weapon-texture-loader-source-manifest.json',
    'assets/reference/battle-animation/weapon-high-textures-source-manifest.json',
)
DESTINATION = 'assets/reference/current-weapon-materials-source-manifest.json'
EDITOR = dict(serializedVersion=8, m_ObjectHideFlags=0,
    m_CorrespondingSourceObject={'fileID': 0}, m_PrefabInstance={'fileID': 0},
    m_PrefabAsset={'fileID': 0}, m_Parent={'fileID': 0},
    m_ModifiedSerializedProperties=0, m_LockedProperties=None)


def material(raw):
    text = re.sub(r'^%[^\n]*\n', '', raw.decode('utf-8-sig'), flags=re.M)
    assert re.findall(r'^--- !u!21 &([0-9]+)', text, re.M) == ['2100000']
    text = re.sub(r'^--- !u!21 &2100000[^\n]*', '---', text, flags=re.M)
    document = yaml.load(text, Loader=getattr(yaml, 'CSafeLoader', yaml.SafeLoader))
    assert set(document) == {'Material'}
    result = document['Material']
    # Compare through the same known editor defaults without changing the
    # installed spelling or adding fields to the actual material file.
    for key, value in EDITOR.items():
        if key in result:
            assert result[key] == value, ('Unexpected material editor field', key)
        else:
            result[key] = deepcopy(value)
    for key in ('m_TexEnvs', 'm_Ints', 'm_Floats', 'm_Colors'):
        items = result['m_SavedProperties'][key]
        if isinstance(items, list) and items and isinstance(items[0], dict):
            assert all(len(item) == 1 for item in items)
            values = {k: v for item in items for k, v in item.items()}
            assert len(values) == len(items), 'Duplicate material property'
            result['m_SavedProperties'][key] = values
    return result


def bind(work):
    destination = ROOT / DESTINATION
    assert not destination.exists(), destination
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    texture_path = cache / 'all-assets/windows-textures/source-manifest.json'
    texture_raw = texture_path.read_bytes()
    textures = json.loads(texture_raw)
    assert textures['manifest'] == source.version and textures['completed']
    bank = defaultdict(list)
    for row in textures['textures']:
        if row['source']['input'].startswith('inputs/DefaultPackage/'):
            bank[str(row['source']['path_id'])].append(row)
    inputs = {texture_path.relative_to(ROOT).as_posix(): sha(texture_raw)}
    histories, guids, conflicts = {}, {}, set()
    targets = {}
    for receipt in HISTORICAL:
        raw = (ROOT / receipt).read_bytes()
        document = json.loads(raw)
        inputs[receipt] = sha(raw)
        histories[receipt] = document
        expected = {r['path']: r['sha256'] for r in document['outputs']}
        for kind in ('textures', 'shaders'):
            for row in document[kind]:
                output = row.get('output', {})
                if not output.get('path'):
                    continue
                path = output['path'] + '.meta'
                meta = (ROOT / path).read_bytes()
                if path in expected:
                    assert sha(meta) == expected[path], path
                inputs[path] = sha(meta)
                guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
                identity = row['source']
                if kind == 'textures':
                    name = row['original_fields']['m_Name']
                    candidates = [r for r in bank[str(identity['path_id'])] if r['source']['name'] == name]
                    scoped = [r for r in candidates if Path(r['source']['input']).name == identity['bundle']]
                    if scoped:
                        candidates = scoped
                    if len(candidates) != 1:
                        continue
                    actual = candidates[0]['source']
                    identity = dict(bundle=Path(actual['input']).name, path_id=str(actual['path_id']))
                if guid in guids and (guids[guid]['source']['bundle'], str(guids[guid]['source']['path_id'])) != (identity['bundle'], str(identity['path_id'])):
                    conflicts.add(guid)
                guids[guid] = dict(source=identity, historical_receipt=receipt)
        for row in document['materials']:
            path = row['output']['path']
            if path in targets:
                assert targets[path][1]['source'] == row['source'], path
            targets[path] = (receipt, row, expected)
    for guid in conflicts:
        guids.pop(guid)
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    outputs, pending, bundles = [], [], {}
    with CurrentNativeApk(cache, source.version) as apk:
        for ordinal, (path, (receipt, row, expected)) in enumerate(sorted(targets.items()), 1):
            raw, meta = (ROOT / path).read_bytes(), (ROOT / (path + '.meta')).read_bytes()
            assert path not in dirty and path + '.meta' not in dirty, ('Concurrent material modification', path)
            assert sha(raw) == expected[path] and sha(meta) == expected[path + '.meta'], ('Historical material changed', path)
            identity = row['source']
            if identity['bundle'] not in bundles:
                bundles[identity['bundle']] = {str(o.path_id): o for o in apk.objects(identity['bundle'])}
            obj = bundles[identity['bundle']].get(str(identity['path_id']))
            if obj is None or obj.type.name != 'Material':
                pending.append(dict(path=path, reason='Current material identity requires recovery'))
                continue
            try:
                references = []
                compare(obj.read_typetree(check_read=True), material(raw), obj, apk, guids, references, 'Material')
            except (ValueError, AssertionError, KeyError) as error:
                pending.append(dict(path=path, source=apk.provenance(obj), reason=str(error)))
                continue
            outputs.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta),
                source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), references=references,
                historical_receipt=receipt, historical_object_sha256=row.get('payload_sha256')))
            if ordinal % 100 == 0:
                print('Bound existing weapon materials:', len(outputs), 'pending:', len(pending), flush=True)
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    tools = ['scripts/bind_current_weapon_materials.py', 'scripts/bind_current_material_fields.py',
             'scripts/bind_current_materials.py', 'scripts/current_native_apk.py']
    for path in tools:
        inputs[path] = sha((ROOT / path).read_bytes())
    for path, expected in inputs.items():
        assert sha((ROOT / path).read_bytes()) == expected, ('Material input changed', path)
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256'], row['path']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256'], row['path']
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], outputs=outputs, pending=pending,
        scope='Existing weapon texture-loader and high-texture material assets only. Every current native field, Float32 value and resolved Shader/Texture identity matches the installed material. Normalize known editor defaults and property-map spelling for comparison only; retain installed bytes, metadata, GUIDs and paths. No format change or runtime validation. Dependency payloads retain their own source receipts; this does not certify all weapon materials or prefabs.')
    destination.write_bytes(encode(proof))
    print('Current weapon materials:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    bind(work)
