"""Reinstall existing prop data assets with current model data and matching curves."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import struct

import yaml

from install_current_map13_flag_data import clean_yaml
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from install_current_weapon_prefabs import schemas
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import Dumper


RECEIPT = 'assets/reference/official-map/current-map13-prop-data-assets-source-manifest.json'
MODELS = 'assets/reference/official-map/current-map13-prop-models-source-manifest.json'
DEST = 'unity/Assets/Game/Resources/Map13/Native/Skeletons/'
SCRIPT = 'unity/Assets/Game/Runtime/Offline/World/NativeMap13Skeletons/NativeMap13SkeletonData.cs'


def guid(raw):
    return re.search(rb'(?m)^guid: ([a-f0-9]{32})', raw)[1].decode()


class PackedInts(str):
    pass


Dumper.add_representer(PackedInts, lambda dumper, value: dumper.represent_scalar('tag:yaml.org,2002:str', str(value)))


def project(value, old, field=()):
    """Match the original Unity float32 projection before retaining native curves."""
    if isinstance(value, dict):
        assert isinstance(old, dict)
        assert set(old) - set(value) <= {'Curve'}, field
        assert set(value) <= set(old), field
        result = {k: project(v, old[k], field + (k,)) for k, v in value.items()}
        if 'Curve' in old:
            assert 'keys' in value
            result['Curve'] = deepcopy(old['Curve'])
        return result
    if isinstance(value, list):
        if value and all(type(v) is int for v in value) and isinstance(old, (str, int)):
            packed = struct.pack('<' + 'i' * len(value), *value).hex()
            assert str(old).lower() == packed, field
            return PackedInts(packed)
        if not value and old is None:
            return None
        assert isinstance(old, list) and len(value) == len(old), ('Data array changed', field)
        return [project(v, o, field + (str(i),)) for i, (v, o) in enumerate(zip(value, old))]
    if value == '' and old is None:
        return None
    if field[-1:] == ('path_id',) and isinstance(value,str) and str(old)==value:
        return old
    if field[-1:] == ('name',) and isinstance(value,str) and str(old)==value:
        return old
    if isinstance(value, (float, int)) and isinstance(old, (float, int)):
        if 'tracks' in field and 'keys' in field:
            assert struct.pack('<f', value) == struct.pack('<f', old), ('Current keys differ; regenerate native curves', field, value, old)
            return old
        # Geometry uses the newly generated current definition. The old C#
        # importer performed some intermediate arithmetic in single precision.
        # Different numeric contents retain the same serialized float format.
        return struct.unpack('<f', struct.pack('<f', value))[0] if isinstance(value,float) else value
    assert value == old, (field, value, old)
    return value


def stage(work, removal_path):
    assert work.parent == (ROOT / 'output/validation').resolve()
    work.mkdir(exist_ok=True)
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    removal = json.loads(removal_path.read_bytes())
    assert removal['manifest'] == source.version
    deleted = {r['path']: r for r in removal['removal']}
    inputs, outputs, staged = {}, [], {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw), path
        inputs[path] = sha(raw)
        return raw

    models = json.loads(read(MODELS))
    assert models['manifest'] == source.version and models['apk_sha256'] == source.apk_sha256
    read(SCRIPT)
    script_guid = guid(read(SCRIPT + '.meta'))
    for model in models['outputs']:
        path = DEST + Path(model['path']).stem + '.asset'
        assert deleted[path]['kind'] == 'obsolete_payload'
        assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
        old = historical(removal['head'], path)
        if sha(old) != deleted[path]['sha256']:
            old = old.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
        assert sha(old) == deleted[path]['sha256']
        meta = clean_yaml(historical(removal['head'], path + '.meta'))
        old_text = old.decode('utf-8-sig').replace('\r\n', '\n')
        # The YAML parser otherwise interprets all-digit packed arrays as
        # octal integers and discards their leading zero bytes.
        comparison_text = re.sub(r'(?m)^(\s+(?:triangles|slots): )([a-f0-9]+)$',
            lambda m: m[1] + "'" + m[2] + "'" if len(m[2]) % 8 == 0 else m[0], old_text)
        docs = documents(comparison_text)
        local_id, = docs
        value = docs[local_id]['MonoBehaviour']
        assert value['m_Script'] == dict(fileID=11500000, guid=script_guid, type=3)
        raw = read(model['path'])
        assert sha(raw) == model['sha256'] and sha(read(model['path'] + '.meta')) == model['meta_sha256']
        definition = json.loads(raw)
        previous = value['Source']
        extra = set(previous) - set(definition)
        assert extra == {'sortingLayer', 'sortingOrder', 'showOnRoundProgress', 'transforms', 'renderer'}
        # These serialized defaults were not assigned by the original local
        # ScriptableObject importer. Actual instance renderer profiles are
        # separate data, never copied into the shared skeleton's defaults.
        assert previous['sortingLayer'] == previous['sortingOrder'] == previous['showOnRoundProgress'] == 0
        assert not previous['transforms']
        renderer = previous['renderer']
        assert all(not v for k, v in renderer.items() if k != 'translator')
        assert all(not v for v in renderer['translator'].values())
        projected = project(definition, {k: previous[k] for k in definition})
        projected.update({k: deepcopy(previous[k]) for k in extra})
        value['Source'] = projected
        material_path = model['material']['path']
        assert sha(read(material_path)) == model['material']['sha256']
        material_guid = guid(read(material_path + '.meta'))
        assert value['Material'] == dict(fileID=2100000, guid=material_guid, type=2)
        payload = (f'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &{local_id}\n' +
            yaml.dump(dict(MonoBehaviour=value), Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()
        # Both spellings are Unity byte-string arrays. Compare the layout after
        # protecting them from the general YAML numeric scalar resolver.
        assert schemas(comparison_text.encode()) == schemas(payload), path
        staged[path], staged[path + '.meta'] = payload, meta
        outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta),
            model=dict(path=model['path'], sha256=model['sha256'], receipt=MODELS), material=model['material'],
            format='Same local data asset fields, complete current model values and identical float32 curve keys; direct replacement'))
    assert len(outputs) == 27
    staged[RECEIPT] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], outputs=outputs,
        operation='Reinstall only twenty-seven existing Unity prop skeleton data assets using complete current model definitions. Preserve native AnimationCurve fields only when every current animation key and curve control matches its original Unity float32 projection; retain unassigned local renderer defaults, current materials, GUIDs and packed integer arrays. Instance renderer profiles and loading catalog are separate resources'))
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs, outputs={p: sha(raw) for p, raw in staged.items()})))
    print(json.dumps(dict(assets=len(outputs), work=str(work))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--removal-plan', type=Path)
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.work.resolve(), args.removal_plan.resolve())
    else:
        install(args.work.resolve())
