"""Rebuild only the twenty-seven existing planar prop model definitions."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

from bind_current_existing_font_copies import native_match, pointer as json_pointer
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from install_current_map13_flag_data import clean_yaml
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from inventory_resource_source_versions import records
from official_source import OfficialSource
from prepare_current_partner_native import pointer
from prepare_unity_map13_native_skeleton_models import convert
from refresh_current_minimap_resource_configuration import layout


RECEIPT = 'assets/reference/official-map/current-map13-prop-models-source-manifest.json'
TEXTS = 'assets/reference/official-map/current-map13-identical-skeleton-texts-source-manifest.json'
PREFIX = 'unity/Assets/Official/World/Map/13/NativeSkeletonModels/'


def stage(work, removal_path, selection_path):
    assert work.parent == (ROOT / 'output/validation').resolve()
    work.mkdir(exist_ok=True)
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    removal, selection = json.loads(removal_path.read_bytes()), json.loads(selection_path.read_bytes())
    assert removal['manifest'] == selection['manifest'] == source.version
    targets = [r for r in removal['removal'] if r['kind'] == 'obsolete_payload' and r['path'].startswith(PREFIX)
        and r['path'].endswith('.json') and not r['path'].endswith('/catalog.json')]
    assert len(targets) == 27
    inputs, outputs, staged, proofs = {}, [], {}, {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw), path
        inputs[path] = sha(raw)
        return raw

    text_receipt = json.loads(read(TEXTS))
    assert text_receipt['manifest'] == source.version and text_receipt['apk_sha256'] == source.apk_sha256
    current_texts = {r['path']: r for r in text_receipt['outputs']}
    current_sources = {r['output']: r for r in text_receipt['sources']}
    covered = {r['path']: r for r in selection['covered']}
    schema = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')

    def material(path, obj, apk):
        raw, meta = read(path), read(path + '.meta')
        row = covered[path]
        candidates = [p for p in row['proofs'] if p['sha256'] in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))]
        for proof in candidates:
            name = proof['receipt']
            if name not in proofs:
                receipt_raw = historical(selection['head'], name)
                doc = json.loads(receipt_raw)
                assert doc['manifest'] == source.version
                proofs[name] = doc, sha(receipt_raw)
            doc, digest = proofs[name]
            assert (path, proof['sha256'], source.version) in {(p, h, v) for p, h, v, _, _ in records(doc)}
            views = [json_pointer(doc, proof['pointer'])]
            views.extend(r for r in doc.get('sources', []) if isinstance(r, dict) and r.get('path') == path)
            if any(native_match(view, obj, apk) for view in views):
                assert proof.get('meta_sha256') in (sha(meta), sha(meta.replace(b'\r\n', b'\n'))), path
                return dict(path=path, sha256=sha(raw), source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                    proof=dict(receipt=name, revision=selection['head'], receipt_sha256=digest, pointer=proof['pointer']))
        raise AssertionError(('No current material proof for actual atlas reference', path))

    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        read(union['path'])
        for target in targets:
            path = target['path']
            assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
            old = historical(removal['head'], path)
            if sha(old) != target['sha256']:
                old = old.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            assert sha(old) == target['sha256']
            previous = json.loads(old)
            key = Path(path).stem
            base = 'unity/Assets/Official/World/Map/13/Source/EntitySkeletons/' + key + '/'
            skeleton_path, atlas_path, binary_path = base + 'skeleton.json', base + 'atlas-0.txt', base + 'original.skel.bytes'
            skeleton_raw, atlas_raw, binary = read(skeleton_path), read(atlas_path), read(binary_path)
            for p, raw in [(skeleton_path, skeleton_raw), (atlas_path, atlas_raw), (binary_path, binary)]:
                assert sha(raw) == current_texts[p]['sha256'], p
            origin = current_sources[binary_path]['source']
            atlas_origin = current_sources[atlas_path]['source']
            objects = apk.objects(atlas_origin['bundle'])
            native, = [o for o in objects if o.type.name == 'MonoBehaviour' and o.peek_name() == previous['name']]
            fields = schema.read(native)
            assert fields['m_Name'].startswith('map_')
            assert not any(fields[k] for k in ('skeletonDataModifiers', 'fromAnimation', 'toAnimation', 'duration', 'zSlots'))
            text = pointer(fields['skeletonJSON'], native)
            assert text.read().m_Script.encode('utf-8', 'surrogateescape') == binary
            atlas_ptr, = fields['atlasAssets']
            atlas = pointer(atlas_ptr, native)
            atlas_fields = schema.read(atlas)
            atlas_text = pointer(atlas_fields['atlasFile'], atlas)
            assert atlas_text.read().m_Script.encode('utf-8') == atlas_raw
            material_ref, = atlas_fields['materials']
            current_material = pointer(material_ref, atlas)
            material_path = 'unity/' + previous['materialPath']
            material_proof = material(material_path, current_material, apk)
            skeleton = json.loads(skeleton_raw)
            assert set(skeleton['animations']) == {r['name'] for r in previous['animations']}
            value = convert(skeleton, atlas_raw.decode('utf-8-sig'))
            value.update(name=fields['m_Name'], cab=native.assets_file.name, path_id=str(native.path_id),
                scale=fields['scale'], defaultMix=fields['defaultMix'], materialPath=previous['materialPath'])
            before, after = defaultdict(set), defaultdict(set)
            layout(previous, before)
            layout(value, after)
            assert before == after, ('Prop model format changed', path)
            payload = encode(value)
            meta = clean_yaml(historical(removal['head'], path + '.meta'))
            staged[path], staged[path + '.meta'] = payload, meta
            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta), source=apk.provenance(native),
                object_sha256=sha(native.get_raw_data()), skeleton=dict(path=skeleton_path, sha256=sha(skeleton_raw), receipt=TEXTS),
                atlas=dict(path=atlas_path, sha256=sha(atlas_raw)), material=material_proof,
                format='Same planar prop JSON field/type layout and existing animations; direct replacement'))
            print('Staged current prop:', key, len(value['animations']), flush=True)
    for path in ['scripts/prepare_unity_map13_native_skeleton_models.py', 'scripts/map13_native_skeleton_geometry.py']:
        read(path)
    staged[RECEIPT] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256, native_inputs=union,
        inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], outputs=outputs,
        operation='Rebuild only the twenty-seven previously used planar prop JSON definitions from authenticated current skeleton/atlas texts and actual current SkeletonDataAsset fields. Retain existing animations, local material paths, GUIDs and JSON layout; bind material proof to the native atlas material object. Unity data carriers, curves and renderer profiles are separate resources'))
    for path, raw in staged.items():
        dest = work / 'staged' / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs, outputs={p: sha(raw) for p, raw in staged.items()})))
    print(json.dumps(dict(models=len(outputs), work=str(work))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--removal-plan', type=Path)
    parser.add_argument('--selection', type=Path)
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.work.resolve(), args.removal_plan.resolve(), args.selection.resolve())
    else:
        install(args.work.resolve())
