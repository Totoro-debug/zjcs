#!/usr/bin/env python3
"""Pair staged current NPC resources with their existing Unity loading adapters."""
from official_source import current_version
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import struct
import subprocess

import yaml

from refresh_current_npc_fighter_resources import PREFIX, RECEIPT
from bind_current_minimap_prefab_graphs import sha


ROOT = Path(__file__).resolve().parents[1]
CATALOG = 'unity/Assets/Game/Resources/Combat/OfficialBattleModelCatalog.asset'
SHADER = '1e8a610c9e01c3648bac42585e5fc676'


def guid(raw):
    return re.search(rb'(?m)^guid: ([a-f0-9]{32})', raw)[1].decode()


def document(raw):
    text = raw.decode('utf-8-sig')
    text = re.sub(r'(?m)^%[^\n]*\n|^--- !u!\d+ &\d+[^\n]*\n', '', text)
    return yaml.safe_load(text)


def equivalent(a, b, path=()):
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(equivalent(a[k], b[k], path + (k,)) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(equivalent(x, y, path) for x, y in zip(a, b))
    if path[-1:] == ('name',):
        return str(a) == str(b)  # Unity string fields can be bare numeric YAML scalars.
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b or struct.pack('<f', a) == struct.pack('<f', b)
    return a == b


class Dumper(yaml.SafeDumper):
    pass


def mapping(dumper, value):
    flow = set(value) in ({'fileID', 'guid', 'type'}, {'fileID'}, {'x', 'y', 'z'}, {'x', 'y', 'z', 'w'})
    return dumper.represent_mapping('tag:yaml.org,2002:map', value.items(), flow_style=flow)


Dumper.add_representer(dict, mapping)


def stage(work):
    plan_raw = (work / 'npc-fighter-plan.json').read_bytes()
    plan = json.loads(plan_raw)
    assert plan['manifest'] == json.loads((ROOT / 'official-source.json').read_bytes())['active'] == current_version()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    outputs, partial, inputs = deepcopy(plan['outputs']), [], dict(plan['inputs'])
    known = {r['path']: r for r in outputs}

    def read(path):
        assert path not in dirty, ('Concurrent adapter modification', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def metadata(path):
        if path in known and known[path]['previous_sha256'] is None:
            raw = (work / 'staged' / (path + '.meta')).read_bytes()
            assert sha(raw) == known[path]['meta_sha256']
            return raw
        return read(path + '.meta')

    def output(path, payload, previous, meta, **provenance):
        assert path not in known
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        row = dict(path=path, previous_sha256=sha(previous) if previous is not None else None,
            sha256=sha(payload), meta_sha256=sha(meta), **provenance)
        if previous is None:
            assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
            (work / 'staged' / (path + '.meta')).write_bytes(meta)
        else:
            inputs.pop(path, None)
        outputs.append(row)
        known[path] = row

    materials = {}
    for fighter in plan['fighters']:
        for page in fighter['pages']:
            path = PREFIX + Path(page['file']).stem + '.mat'
            if path in materials:
                continue
            texture_guid = guid(metadata(PREFIX + page['file']))
            if (ROOT / path).exists():
                raw, meta = read(path), metadata(path)
                previous, dependency = raw, None
            else:
                template = PREFIX + 'npc_8401.mat'
                raw, meta = read(template), metadata(template)
                old_guid = guid(meta)
                identity = sha(('zjcs-current-npc-fighter-dependency:' + path).encode())[:32]
                meta = meta.replace(old_guid.encode(), identity.encode())
                raw, count = re.subn(rb'(?m)^  m_Name: [^\r\n]+', b'  m_Name: ' + Path(path).stem.encode(), raw)
                assert count == 1
                raw, count = re.subn(rb'(m_Texture: \{fileID: 2800000, guid: )[a-f0-9]{32}',
                    lambda m: m[1] + texture_guid.encode(), raw)
                assert count == 1
                previous = None
                dependency = dict(template=template, reason='Material for a current atlas page required by existing NPC selections')
            value = document(raw)['Material']
            assert value['serializedVersion'] == 8 and value['m_Shader']['guid'] == SHADER
            assert value['m_Name'] == Path(path).stem
            assert '_STRAIGHT_ALPHA_INPUT' in value['m_ValidKeywords']
            assert next(r['_StraightAlphaInput'] for r in value['m_SavedProperties']['m_Floats'] if '_StraightAlphaInput' in r) == 1
            main, = [r['_MainTex'] for r in value['m_SavedProperties']['m_TexEnvs'] if '_MainTex' in r]
            assert main['m_Texture'] == dict(fileID=2800000, guid=texture_guid, type=3)
            output(path, raw, previous, meta, required_dependency=dependency,
                current_texture=PREFIX + page['file'],
                format='Existing Windows Spine Skeleton shader, straight-alpha material adapter and Unity Material serializedVersion 8 retained')
            materials[path] = guid(meta)

    for fighter in plan['fighters']:
        stem = fighter['stem']
        path = PREFIX + stem + '_Atlas.asset'
        raw, meta = read(path), metadata(path)
        before = document(raw)['MonoBehaviour']
        assert before['textureLoadingMode'] == 0 and before['onDemandTextureLoader'] == {'fileID': 0}
        assert before['atlasFile'] == dict(fileID=4900000, guid=guid(metadata(PREFIX + stem + '.atlas.txt')), type=3)
        desired = [dict(fileID=2100000, guid=materials[PREFIX + Path(p['file']).stem + '.mat'], type=2) for p in fighter['pages']]
        payload = raw
        if before['materials'] != desired:
            newline = '\r\n' if b'\r\n' in raw else '\n'
            block = '  materials:' + newline + ''.join('  - {fileID: 2100000, guid: ' + p['guid'] + ', type: 2}' + newline for p in desired)
            payload, count = re.subn(rb'(?ms)^  materials:\r?\n.*\Z', block.encode(), raw)
            assert count == 1
        after = document(payload)['MonoBehaviour']
        assert after == dict(before, materials=desired)
        output(path, payload, raw, meta, fighter_id=fighter['classId'],
            current_native_graph=known[PREFIX + stem + '.atlas.txt']['current_native_graph'],
            format='Existing Unity Spine atlas loader fields, script and local GUID retained; material array follows current actual atlas page order')
        path = PREFIX + stem + '_SkeletonData.asset'
        raw, meta = read(path), metadata(path)
        value = document(raw)['MonoBehaviour']
        assert value['atlasAssets'] == [dict(fileID=11400000, guid=guid(metadata(PREFIX + stem + '_Atlas.asset')), type=2)]
        assert value['skeletonJSON'] == dict(fileID=4900000, guid=guid(metadata(PREFIX + stem + '.skel.bytes')), type=3)
        assert value['skeletonDataModifiers'] == value['fromAnimation'] == value['toAnimation'] == value['duration'] == []
        assert value['defaultMix'] == 0 and value['controller'] == {'fileID': 0}
        assert equivalent(value['scale'], fighter['scale'])
        output(path, raw, raw, meta, fighter_id=fighter['classId'],
            current_native_graph=known[PREFIX + stem + '.skel.bytes']['current_native_graph'],
            format='Existing offline baked Spine loader adapter: scale matches current float32; native lazy modifier/Mecanim/defaultMix stay in their existing runtime adaptation rather than replacing loader policy')

    raw = read(CATALOG)
    whole = document(raw)['MonoBehaviour']
    before = whole['partnerNpcBindings']
    assert len(before) == len(plan['fighters']) == 51
    desired = []
    for old, fighter in zip(before, plan['fighters']):
        assert old['key'] == 'body_' + str(fighter['classId'])
        row = dict(old, skin=fighter['skins'][0], skins=fighter['skins'], animations=fighter['animations'],
            modelTransforms=fighter['modelTransforms'],
            skeleton=dict(fileID=11400000, guid=guid(metadata(PREFIX + fighter['stem'] + '_SkeletonData.asset')), type=2))
        assert row.keys() == old.keys() and row['monsterId'] == 0 and row['scale'] == 1
        desired.append(row)
    payload = raw
    if not equivalent(before, desired):
        text = yaml.dump({'partnerNpcBindings': desired}, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=150)
        block = ''.join('  ' + line + '\n' for line in text.splitlines()).encode()
        if b'\r\n' in raw:
            block = block.replace(b'\n', b'\r\n')
        payload, count = re.subn(rb'(?ms)^  partnerNpcBindings:\r?\n.*?(?=^  [A-Za-z]\w*:|\Z)', lambda _: block, raw)
        assert count == 1
    assert equivalent(document(payload)['MonoBehaviour'], dict(whole, partnerNpcBindings=desired))
    (work / 'staged' / CATALOG).parent.mkdir(parents=True, exist_ok=True)
    (work / 'staged' / CATALOG).write_bytes(payload)
    partial.append(dict(installed_path=CATALOG, previous_sha256=sha(raw), installed_sha256=sha(payload),
        meta_sha256=sha(metadata(CATALOG)), field='partnerNpcBindings',
        scope='Only existing NPC fallback entries, actual selected skins, transforms, aliases and skeleton loading identities; other battle model catalog fields retain independent source ownership'))
    inputs.pop(CATALOG)
    inputs['scripts/install_current_npc_fighter_resources.py'] = sha(Path(__file__).read_bytes())
    receipt = {k: v for k, v in plan.items() if k not in ('outputs', 'inputs', 'reassembly', 'operation')}
    receipt.update(inputs=inputs, outputs=outputs, partial_consumers=partial,
        reassembly={k: {n: v for n, v in r.items() if n not in ('atlas_data', 'signature')} for k, r in plan['reassembly'].items()},
        operation='Replace only installed NPC fallback fighter selections and their actual required current dependencies. Original current skin/timeline bytes reassembled in the existing Spine 4.2.28 format; PNG channel formats, local paths/GUIDs and existing Windows loading/material policies retained. Atlas page dimensions and material references are synchronized. No unused model or atlas page is added. Same formats: no runtime validation required. Historical input receipts are preserved.')
    (work / 'npc-fighter-install-plan.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('Paired current NPC resources:', len(outputs), 'changed:', sum(r['sha256'] != r['previous_sha256'] for r in outputs),
        'catalog changed:', sha(raw) != sha(payload), flush=True)


def install(work):
    target = ROOT / RECEIPT
    assert not target.exists()
    raw = (work / 'npc-fighter-install-plan.json').read_bytes()
    plan = json.loads(raw)
    for path, digest in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in plan['outputs'] + plan['partial_consumers']:
        path = row.get('path', row.get('installed_path'))
        if row['previous_sha256'] is None:
            assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
            assert sha((work / 'staged' / (path + '.meta')).read_bytes()) == row['meta_sha256']
        else:
            assert sha((ROOT / path).read_bytes()) == row['previous_sha256'], path
            assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256'], path
        assert sha((work / 'staged' / path).read_bytes()) == row.get('sha256', row.get('installed_sha256')), path
    for row in plan['outputs'] + plan['partial_consumers']:
        path = row.get('path', row.get('installed_path'))
        (ROOT / path).write_bytes((work / 'staged' / path).read_bytes())
        if row['previous_sha256'] is None:
            (ROOT / (path + '.meta')).write_bytes((work / 'staged' / (path + '.meta')).read_bytes())
    target.write_bytes(raw)
    print('Installed current NPC fighter resource graph:', len(plan['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    work = args.work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    install(work) if args.install else stage(work)
