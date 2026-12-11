"""Reinstall the existing prop catalog with current native renderer profiles."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import struct

import yaml

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from install_current_map13_flag_data import clean_yaml
from install_current_map13_prop_assets import PackedInts
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from official_source import OfficialSource
from prepare_current_partner_native import documents, pointer
from refresh_current_battle_bgm_assets import Dumper


CATALOG = 'unity/Assets/Game/Resources/Map13/Native/Skeletons/catalog.asset'
ASSETS = 'assets/reference/official-map/current-map13-prop-data-assets-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-map13-prop-catalog-source-manifest.json'
SCRIPT = 'unity/Assets/Game/Runtime/Offline/World/NativeMap13Skeletons/NativeMap13SkeletonCatalog.cs'


def guid(raw):
    return re.search(rb'(?m)^guid: ([a-f0-9]{32})', raw)[1].decode()


def stage(work, removal_path):
    assert work.parent == (ROOT / 'output/validation').resolve()
    work.mkdir(exist_ok=True)
    assert not (ROOT / RECEIPT).exists()
    assert not (ROOT / CATALOG).exists() and not (ROOT / (CATALOG + '.meta')).exists()
    source = OfficialSource()
    removal = json.loads(removal_path.read_bytes())
    assert removal['manifest'] == source.version
    row, = [r for r in removal['removal'] if r['path'] == CATALOG and r['kind'] == 'obsolete_payload']
    old = historical(removal['head'], CATALOG)
    if sha(old) != row['sha256']:
        old = old.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    assert sha(old) == row['sha256']
    meta = clean_yaml(historical(removal['head'], CATALOG + '.meta'))
    old_text = old.decode('utf-8-sig').replace('\r\n', '\n')
    comparison = re.sub(r'(?m)^(\s+layer(?:Mix|Blend)Modes: )([a-f0-9]+)$', lambda m: m[1] + "'" + m[2] + "'", old_text)
    docs = documents(comparison)
    local_id, = docs
    value = docs[local_id]['MonoBehaviour']
    inputs, outputs, sources = {}, [], []

    def read(path):
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw), path
        inputs[path] = sha(raw)
        return raw

    read(SCRIPT)
    read('unity/Assets/Game/Runtime/Offline/World/NativeMap13Skeletons/NativeMap13SkeletonData.cs')
    assert value['m_Script'] == dict(fileID=11500000, guid=guid(read(SCRIPT + '.meta')), type=3)
    assets = json.loads(read(ASSETS))
    assert assets['manifest'] == source.version and assets['apk_sha256'] == source.apk_sha256
    model_sources = {}
    assert len(value['models']) == 27 and len(value['renderers']) == 57
    for binding in value['models']:
        path = 'unity/Assets/Game/Resources/Map13/Native/Skeletons/' + binding['key'] + '.asset'
        row, = [r for r in assets['outputs'] if r['path'] == path]
        raw, asset_meta = read(path), read(path + '.meta')
        assert sha(raw) == row['sha256'] and sha(asset_meta) == row['meta_sha256']
        assert binding['data'] == dict(fileID=11400000, guid=guid(asset_meta), type=2)
        model = json.loads(read(row['model']['receipt']))
        item, = [r for r in model['outputs'] if r['path'] == row['model']['path']]
        model_sources[binding['key']] = item['source']
    history = json.loads(historical(removal['head'], 'assets/reference/official-map/map13-native-entity-input-source-manifest.json'))
    # Historical CAB names locate the same existing renderer selection only;
    # actual payload and settings below come exclusively from current inputs.
    bundles = {r['serialized_file'].lower(): r['source'] for r in history['serialized_files']}
    schema = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        read(union['path'])
        current_bundles = {}
        for profile in value['renderers']:
            bundle = bundles[profile['cab'].lower()]
            if bundle not in current_bundles:
                current_bundles[bundle] = {str(o.path_id): o for o in apk.objects(bundle)}
            obj = current_bundles[bundle][str(profile['path_id'])]
            assert obj.type.name == 'MonoBehaviour'
            script = obj.read(check_read=False).m_Script.read()
            assert '.'.join(filter(None, [script.m_Namespace, script.m_ClassName])) == profile['managed_type']
            fields = schema.read(obj)
            native_model = pointer(fields['skeletonDataAsset'], obj)
            origin = apk.provenance(native_model)
            model = model_sources[profile['model']]
            assert (origin['bundle'], origin['path_id']) == (model['bundle'], model['path_id'])
            previous = profile['fields']
            selected = {}
            for key in previous:
                assert key in fields
                native = fields[key]
                if key == 'translator':
                    selected[key] = deepcopy(previous[key])
                    for subkey in previous[key]:
                        part = native[subkey]
                        if subkey in ('layerMixModes', 'layerBlendModes'):
                            packed = struct.pack('<' + 'i' * len(part), *part).hex() if part else None
                            assert previous[key][subkey] == packed
                            selected[key][subkey] = PackedInts(packed) if packed else None
                        else:
                            selected[key][subkey] = int(part)
                elif isinstance(native, str) and native == '' and previous[key] is None:
                    selected[key] = None
                elif type(previous[key]) is int and type(native) in (int, bool):
                    selected[key] = int(native)
                else:
                    selected[key] = native
            profile['fields'] = selected
            sources.append(dict(model=profile['model'], source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                current_fields=fields, local_fields=selected))
    payload = (f'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &{local_id}\n' +
        yaml.dump(dict(MonoBehaviour=value), Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()
    from install_current_weapon_prefabs import schemas
    assert schemas(comparison.encode()) == schemas(payload)
    outputs.append(dict(path=CATALOG, sha256=sha(payload), meta_sha256=sha(meta),
        format='Same twenty-seven-model and fifty-seven-profile catalog layout; direct replacement'))
    staged = {CATALOG: payload, CATALOG + '.meta': meta}
    staged[RECEIPT] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256, native_inputs=union,
        inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], outputs=outputs, renderer_sources=sources,
        operation='Rebuild only the existing prop loading catalog from twenty-seven current Unity data assets and the actual current native fields of its fifty-seven selected renderers. Resolve each current renderer SkeletonDataAsset to the installed current model; retain local catalog keys, GUIDs, managed identities and packed enum arrays. No unused renderer is added'))
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs, outputs={p: sha(raw) for p, raw in staged.items()})))
    print(json.dumps(dict(catalogs=1, renderers=len(sources), work=str(work))))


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
