"""Refresh existing weapon atlas/material-index and High/Low loader carriers."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re

import yaml
from UnityPy.classes import PPtr

from bind_current_materials import sha
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents
from prepare_unity_profession_reward_sprites import Dumper
from replace_current_native_images import serialization_format
from replace_current_shader_supplements import encode


ATLAS = 'unity/Assets/Official/Combat/WeaponTextures/Bindings/atlas.asset'
ATLAS_METADATA = 'unity/Assets/Official/Combat/WeaponTextures/Bindings/atlas-original.json'
LOADERS = {
    'High': 'unity/Assets/Official/Combat/WeaponTextures/Bindings/texture-loader-high.asset',
    'Low': 'unity/Assets/Official/Combat/WeaponLowTextures/Bindings/texture-loader-low.asset',
}
RECEIPT = 'assets/reference/current-weapon-loader-assets-source-manifest.json'


def pointer(path, file_id):
    meta = (ROOT / (path + '.meta')).read_bytes()
    return dict(fileID=file_id, guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode(), type=2)


def refresh(work):
    assert not (ROOT / RECEIPT).exists()
    selected = OfficialSource()
    inputs, textures, materials = {}, {}, {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return json.loads(raw)

    primary = read('assets/reference/current-weapon-materials-source-manifest.json')
    for row in primary['outputs']:
        key = row['source']['bundle'], str(row['source']['path_id'])
        if '/Combat/WeaponTextures/' in row['path'] or key not in materials:
            materials[key] = dict(path=row['path'], sha256=row['sha256'], meta_sha256=row['meta_sha256'],
                object_sha256=row['object_sha256'])
        for reference in row['references']:
            if reference['pointer']['fileID'] != 2800000:
                continue
            source = reference['source']
            key = source['bundle'], str(source['path_id'])
            if key in textures:
                assert textures[key]['pointer'] == reference['pointer'], key
            textures[key] = dict(pointer=reference['pointer'])
    home = read('assets/reference/home-weapon-parts-source-manifest.json')
    assert home['manifest'] == selected.version
    for row in home['resources'].values():
        if row['type'] not in ('Material', 'Texture2D'):
            continue
        path = 'unity/Assets/Official/Home/WeaponParts/' + row['output']
        if path not in home['outputs'] or path + '.meta' not in home['outputs']:
            continue
        key = row['source']['bundle'], str(row['source']['path_id'])
        bank = textures if row['type'] == 'Texture2D' else materials
        bank.setdefault(key, dict(path=path, sha256=home['outputs'][path], meta_sha256=home['outputs'][path + '.meta'],
            object_sha256=row['original_sha256']))
    high = read('assets/reference/battle-animation/weapon-high-textures-source-manifest.json')
    low = read('assets/reference/battle-animation/weapon-low-textures-source-manifest.json')
    original_outputs = {r['path']: r['sha256'] for d in (high, low) for r in d['outputs']}
    for path in [ATLAS, ATLAS_METADATA, *LOADERS.values()]:
        assert sha((ROOT / path).read_bytes()) == original_outputs[path], path
        assert sha((ROOT / (path + '.meta')).read_bytes()) == original_outputs[path + '.meta'], path
    schema = CurrentSchemas()
    dependencies, output_rows, payloads = {}, [], {}
    with CurrentNativeApk(selected.prepared_path / 'native-conversion', selected.version) as apk:
        objects = {str(o.path_id): o for o in apk.objects(high['loader']['source']['bundle'])}

        def resolve(raw_pointer, owner, kind):
            obj = PPtr(**raw_pointer, assetsfile=owner.assets_file).deref()
            assert obj.type.name == kind
            source = apk.provenance(obj)
            key = source['bundle'], str(obj.path_id)
            entry = (textures if kind == 'Texture2D' else materials)[key]
            if 'pointer' in entry:
                result = deepcopy(entry['pointer'])
            else:
                path = entry['path']
                assert sha(obj.get_raw_data()) == entry['object_sha256'], path
                assert sha((ROOT / path).read_bytes()) == entry['sha256'], path
                assert sha((ROOT / (path + '.meta')).read_bytes()) == entry['meta_sha256'], path
                inputs[path] = entry['sha256']
                inputs[path + '.meta'] = entry['meta_sha256']
                result = pointer(path, 2800000 if kind == 'Texture2D' else 2100000)
            dependencies[(source['bundle'], source['path_id'], result['guid'])] = dict(source=source,
                object_sha256=sha(obj.get_raw_data()), pointer=result, type=kind)
            return result

        atlas_obj = objects[str(high['atlas']['source']['path_id'])]
        atlas_fields = schema.read(atlas_obj)
        assert atlas_obj.read(check_read=False).m_Script.read().m_ClassName == 'SpineAtlasAsset'
        atlas_doc = next(iter(documents((ROOT / ATLAS).read_text(encoding='utf-8-sig')).values()))
        atlas_doc['MonoBehaviour']['materials'] = [resolve(p, atlas_obj, 'Material') for p in atlas_fields['materials']]
        payloads[ATLAS_METADATA] = (json.dumps(atlas_fields, ensure_ascii=False, separators=(',', ':')) + '\n').encode()
        payloads[ATLAS] = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\n' +
            yaml.dump(atlas_doc, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()
        atlas_output_source = dict(source=apk.provenance(atlas_obj), object_sha256=sha(atlas_obj.get_raw_data()))
        loader_sources = {}
        for level, original in [('High', high), ('Low', low)]:
            path = LOADERS[level]
            obj = objects[str(original['loader']['source']['path_id'])]
            fields = schema.read(obj)
            assert obj.read(check_read=False).m_Script.read().m_ClassName == 'YooAssetTextureLoader'
            assert fields['atlasAsset']['m_PathID'] == atlas_obj.path_id
            assert not fields['skeletonDataAsset']['m_PathID']
            data = next(iter(documents((ROOT / path).read_text(encoding='utf-8-sig')).values()))
            target = data['MonoBehaviour']
            for key, value in fields.items():
                if key in ('m_GameObject', 'm_Script'):
                    continue
                assert key in target, (path, key)
                if key == 'atlasAsset':
                    target[key] = pointer(ATLAS, 11400000)
                elif key == 'skeletonDataAsset':
                    target[key] = dict(fileID=0)
                elif key == 'placeholderMap':
                    target[key] = [dict(deepcopy(row), placeholderTexture=resolve(row['placeholderTexture'], obj, 'Texture2D'))
                        for row in value]
                else:
                    target[key] = deepcopy(value)
            payloads[path] = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\n' +
                yaml.dump(data, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()
            loader_sources[path] = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                placeholder_count=len(fields['placeholderMap']), pointer=pointer(path, 11400000))
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    for path, raw in payloads.items():
        previous = (ROOT / path).read_bytes()
        if path.endswith('.asset'):
            assert serialization_format(previous) == serialization_format(raw), ('Loader carrier format changed', path)
        if b'\r\n' in previous:
            raw = raw.replace(b'\n', b'\r\n')
        staged = work / 'loader-staged' / path
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(raw)
        output_rows.append(dict(path=path, previous_sha256=sha(previous), sha256=sha(raw),
            meta_sha256=sha((ROOT / (path + '.meta')).read_bytes())))
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in output_rows:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    for row in output_rows:
        (ROOT / row['path']).write_bytes((work / 'loader-staged' / row['path']).read_bytes())
    result = dict(format=1, manifest=selected.version, apk_sha256=selected.apk_sha256,
        inputs=[dict(path=p, sha256=h) for p, h in inputs.items()], outputs=output_rows, atlas=atlas_output_source,
        loaders=loader_sources, dependencies=list(dependencies.values()),
        generator=dict(path='scripts/refresh_current_weapon_loader_assets.py', sha256=sha(Path(__file__).read_bytes())),
        scope='Existing atlas material-index carrier, original atlas metadata JSON and High/Low texture-loader carriers only. Preserve paths/GUIDs and serialized layouts. Populate complete current original material order, placeholder order, resolution and texture-reference GUIDs. Existing placeholder textures keep the same Unity object references as the existing materials; additional native entries reuse already installed current Home assets. No unused asset conversion or same-format runtime validation.')
    (ROOT / RECEIPT).write_bytes(encode(result))
    print('Current atlas materials:', len(atlas_fields['materials']), 'loader entries:',
        {Path(p).name: r['placeholder_count'] for p, r in loader_sources.items()}, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    work = args.work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    refresh(work)
