"""Rebuild only the existing two butterfly models and their native data carriers."""
import argparse
from collections import defaultdict
from copy import deepcopy
import json
from pathlib import Path
import re

import yaml

from bind_current_existing_font_copies import native_match, pointer as json_pointer
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from home_native_cache_verification import code_receipt_matches
from install_current_map13_flag_data import clean_yaml
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from install_current_weapon_prefabs import schemas
from inventory_resource_source_versions import records
from map14_butterfly_reference import checks
from official_source import OfficialSource
from prepare_current_partner_native import documents, pointer
from prepare_unity_map14_butterflies import model_geometry
from refresh_current_battle_bgm_assets import Dumper
from refresh_current_minimap_resource_configuration import layout


PREFIX = 'unity/Assets/Official/World/Map/14/NativeButterflies/'
TEXTS = 'assets/reference/official-map/current-butterfly-source-texts-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-map14-butterfly-models-source-manifest.json'


def stage(work, removal_path, selection_path):
    assert work.parent == (ROOT / 'output/validation').resolve() and not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    removal, selection = json.loads(removal_path.read_bytes()), json.loads(selection_path.read_bytes())
    assert removal['manifest'] == selection['manifest'] == source.version
    scope = {r['path']: r for r in removal['removal'] if r['kind'] == 'obsolete_payload'}
    covered = {r['path']: r for r in selection['covered']}
    inputs, staged, outputs, origins, material_proofs = {}, {}, [], [], []

    def read(path):
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw), path
        inputs[path] = sha(raw)
        return raw

    def previous(path):
        assert path in scope and not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
        raw = historical(removal['head'], path)
        if sha(raw) != scope[path]['sha256']:
            raw = raw.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
        assert sha(raw) == scope[path]['sha256']
        return raw

    def save(path, value):
        old = previous(path)
        a, b = defaultdict(set), defaultdict(set)
        layout(json.loads(old), a)
        layout(value, b)
        assert a == b, ('Butterfly JSON layout changed', path)
        payload = encode(value)
        meta = clean_yaml(historical(removal['head'], path + '.meta'))
        staged[path], staged[path + '.meta'] = payload, meta
        outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta),
            format='Same existing butterfly model or reference JSON layout; direct replacement'))
        return payload

    texts = json.loads(read(TEXTS))
    assert texts['manifest'] == source.version and texts['apk_sha256'] == source.apk_sha256
    checkpoint = source.prepared_path / 'native-conversion/native-export-source-manifest.json'
    checkpoint_data = json.loads(read(checkpoint.relative_to(ROOT).as_posix()))
    assert checkpoint_data['manifest'] == source.version
    code = source.prepared_path / 'code-manifest.json'
    assert code_receipt_matches(code, checkpoint_data['code_manifest_sha256'], source.version)
    read(code.relative_to(ROOT).as_posix())
    read('scripts/prepare_unity_map14_butterflies.py')
    read('scripts/map14_butterfly_reference.py')
    current_texts = {r['path']: r for r in texts['outputs']}
    old_models = json.loads(previous(PREFIX + 'models.json'))
    models, references = [], []
    typed = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert apk.native_union_identity['sha256'] == checkpoint_data['input_manifest_sha256']
        for previous_model in old_models['models']:
            name = previous_model['name']
            skeleton_path, atlas_path = PREFIX + name + '.skeleton-source.txt', PREFIX + name + '.atlas-source.txt'
            skeleton_raw, atlas_raw = read(skeleton_path), read(atlas_path)
            assert sha(skeleton_raw) == current_texts[skeleton_path]['sha256']
            assert sha(atlas_raw) == current_texts[atlas_path]['sha256']
            skeleton, atlas = json.loads(skeleton_raw), atlas_raw.decode('utf8')
            bundle = current_texts[skeleton_path]['source']['bundle']
            native, = [obj for obj in apk.objects(bundle) if obj.type.name == 'MonoBehaviour' and obj.peek_name() == name]
            fields = typed.read(native)
            assert len(fields['atlasAssets']) == 1
            native_atlas = pointer(fields['atlasAssets'][0], native)
            atlas_fields = typed.read(native_atlas)
            assert len(atlas_fields['materials']) == 1
            material = pointer(atlas_fields['materials'][0], native_atlas)
            material_path = previous_model['materialPath']
            material_raw, material_meta = read(material_path), read(material_path + '.meta')
            proof_rows = []
            for proof in covered[material_path]['proofs']:
                if proof['sha256'] not in (sha(material_raw), sha(material_raw.replace(b'\r\n', b'\n'))):
                    continue
                receipt_raw = historical(selection['head'], proof['receipt'])
                receipt = json.loads(receipt_raw)
                assert receipt['manifest'] == source.version
                assert (material_path, proof['sha256'], source.version) in {(p, h, v) for p, h, v, _, _ in records(receipt)}
                views = [json_pointer(receipt, proof['pointer'])]
                views.extend(r for r in receipt.get('sources', []) if isinstance(r, dict) and r.get('path') == material_path)
                if any(native_match(view, material, apk) for view in views):
                    proof_rows.append(dict(receipt=proof['receipt'], revision=selection['head'],
                        receipt_sha256=sha(receipt_raw), pointer=proof['pointer']))
            assert proof_rows, ('No current proof for actual butterfly material', material_path)
            material_proofs.append(dict(path=material_path, sha256=sha(material_raw), meta_sha256=sha(material_meta),
                source=apk.provenance(material), object_sha256=sha(material.get_raw_data()), proof=proof_rows[0]))
            geometry, _ = model_geometry(skeleton, atlas)
            models.append(dict(name=name, scale=fields['scale'], materialPath=material_path, **geometry))
            references.append(dict(name=name, checks=checks(skeleton, geometry, fields['scale'])))
            origins.append(dict(name=name, source=apk.provenance(native), object_sha256=sha(native.get_raw_data()), fields=fields))
    model_raw = save(PREFIX + 'models.json', dict(manifest=source.version, mapClassId=14, models=models))
    save(PREFIX + 'reference-checks.json', dict(manifest=source.version, mapClassId=14, models=references))
    model_meta = staged[PREFIX + 'models.json.meta']
    for model in models:
        path = PREFIX + model['name'] + '-data.asset'
        old = previous(path)
        docs = documents(old.decode('utf-8-sig').replace('\r\n', '\n'))
        local_id, = docs
        value = deepcopy(docs[local_id]['MonoBehaviour'])
        value['Source'] = dict(fileID=4900000, guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})', model_meta)[1].decode(), type=3)
        value['SourceSha256'] = sha(model_raw)
        assert value['ModelName'] == model['name']
        material_meta = read(model['materialPath'] + '.meta')
        assert value['Material']['guid'] == re.search(rb'(?m)^guid: ([a-f0-9]{32})', material_meta)[1].decode()
        payload = clean_yaml((f'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &{local_id}\n' +
            yaml.dump(dict(MonoBehaviour=value), Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode())
        assert schemas(old) == schemas(payload)
        meta = clean_yaml(historical(removal['head'], path + '.meta'))
        staged[path], staged[path + '.meta'] = payload, meta
        outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta),
            format='Same native butterfly data carrier layout; direct replacement'))
    staged[RECEIPT] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], originals=origins,
        materials=material_proofs, outputs=outputs,
        operation='Rebuild only the two existing butterfly models, independent affine reference samples and native data carriers from authenticated current skeleton/atlas inputs and actual native scale/material references; retain model selection, skin and animation scope, local GUIDs and data format'))
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs,
        outputs={p: sha(raw) for p, raw in staged.items()})))
    print('Staged existing butterfly model configurations:', len(outputs))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install'))
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--removal-plan', type=Path)
    parser.add_argument('--selection', type=Path)
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.work.resolve(), args.removal_plan.resolve(), args.selection.resolve())
    else:
        install(args.work.resolve())
