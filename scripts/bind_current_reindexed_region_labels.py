"""Bind existing label prefabs after proving typed PPtr index and material relocations."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_apk import ROOT, Apk, UnityPy
from official_source import OfficialSource
from current_native_apk import CurrentNativeApk
from current_component_schemas import CurrentSchemas
from prepare_unity_bundle_inputs import serialized_files
from official_manifest import read_asset_manifest
from bind_current_region_label_graphs import BASE, RECEIPT as BASIS, graph, sha
from bind_current_map14_environment_prefabs import hierarchy, pointers
from compare_native_pointer_indices import compare
from UnityPy.classes.PPtr import PPtr


RECEIPT = 'assets/reference/official-map/current-reindexed-region-labels-source-manifest.json'
MATERIALS = ('assets/reference/current-material-dependency-aliases-source-manifest.json',
             'assets/reference/current-existing-material-payloads-source-manifest.json')


def bind(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, relocations = {}, [], {}

    def read(path):
        assert path not in dirty, ('Concurrent source edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    base, basis = json.loads(read(BASE)), json.loads(read(BASIS))
    assert basis['manifest'] == base['manifest'] == source.version
    assert basis['apk_sha256'] == base['apk_sha256'] == source.apk_sha256
    # Reuse authenticated native inputs and current schema DLLs, checking their
    # actual bytes instead of treating the previous receipt as an assertion.
    for path, digest in basis['inputs'].items():
        assert sha(read(path)) == digest, path
    schemas = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')

    def historical(path, expected):
        raw = read(path)
        if sha(raw) != expected:
            snapshot = base['historical_input_snapshots'][path]
            assert snapshot['sha256'] == expected
            raw = subprocess.check_output(['git', 'show', snapshot['revision'] + ':' + path], cwd=ROOT)
        assert sha(raw) == expected, path
        return json.loads(raw)

    material_documents = {path: json.loads(read(path)) for path in MATERIALS}
    for document in material_documents.values():
        assert document['manifest'] == source.version
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        locations = {r['path']: r for r in read_asset_manifest(source.manifest_bytes('DefaultPackage', apk.archive))}
        for map_id in (12, 14):
            prefix = f'assets/reference/official-map/map{map_id}-native-region-labels'
            binding_path, source_path = prefix + '-binding-source-manifest.json', prefix + '-source-manifest.json'
            binding = json.loads(read(binding_path))
            old = historical(source_path, binding['source_sha256'])
            native = old['original_input_manifest']
            native_inputs = {r['name']: r for r in historical(native['path'], native['sha256'])['inputs']}
            installed = {r['path']: r for r in binding['imported']}
            selected_roots = {r['native_path']: r['path'] for r in old['roots']}
            move_receipt = f'assets/reference/official-map/current-map{map_id}-' + (
                'relocated-environment-prefabs-source-manifest.json' if map_id == 12 else 'reindexed-environment-prefabs-source-manifest.json')
            moves = json.loads(read(move_receipt))
            assert moves['manifest'] == source.version and moves['apk_sha256'] == source.apk_sha256
            loaded, dependencies = {}, {}

            def relocation(before_owner, after_owner, field, old_pointer, new_pointer):
                assert old_pointer['m_PathID'] == new_pointer['m_PathID']
                target = PPtr(**new_pointer, assetsfile=after_owner.assets_file).deref()
                assert target.type.name == 'Material', ('Unproven relocated dependency', field)
                old_cab = before_owner.assets_file.externals[old_pointer['m_FileID'] - 1].path.rsplit('/', 1)[-1]
                candidates = [(i, r) for i, r in enumerate(moves['relocated_materials'])
                    if r['historical_cab'].lower() == old_cab.lower() and r['source'] == apk.provenance(target)
                    and r['current_cab'].lower() == target.assets_file.name.lower()
                    and r['object_sha256'] == sha(target.get_raw_data())]
                assert len(candidates) == 1, (field, old_cab, target.peek_name())
                index, move = candidates[0]
                key = f'{map_id}:{old_cab}:{target.path_id}'
                if key not in relocations:
                    original_input = move['historical_input']
                    if original_input['path'] not in dependencies:
                        raw = read(original_input['path'])
                        assert sha(raw) == original_input['sha256']
                        env = UnityPy.load(Apk.decode(raw))
                        dependencies[original_input['path']] = {(o.assets_file.name.lower(), str(o.path_id)): o for o in env.objects}
                    previous = dependencies[original_input['path']][(old_cab.lower(), str(target.path_id))]
                    assert previous.type.name == target.type.name and previous.peek_name() == target.peek_name()
                    assert sha(previous.get_raw_data()) == move['historical_object_sha256']
                    if 'pointer_index_normalization' in move:
                        assert compare(previous, target) == move['pointer_index_normalization']
                    matches = []
                    for receipt_path, document in material_documents.items():
                        for i, entry in enumerate(document['outputs']):
                            current = entry.get('sources', [entry])
                            if any(c.get('source') == apk.provenance(target) and
                                   c.get('object_sha256') == sha(target.get_raw_data()) for c in current):
                                matches.append((receipt_path, i, entry))
                    if move.get('installed_material'):
                        installed_material = move['installed_material']
                    else:
                        assert len(matches) == 1, ('Ambiguous current material', target.peek_name())
                        receipt_path, i, entry = matches[0]
                        material_meta = read(entry['path'] + '.meta')
                        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', material_meta)[1].decode()
                        installed_material = dict(path=entry['path'], sha256=entry['sha256'], meta_sha256=entry['meta_sha256'],
                            pointer=dict(fileID=2100000, guid=guid, type=2), receipt=receipt_path, record_pointer='/outputs/' + str(i))
                    material_raw = read(installed_material['path'])
                    material_meta = read(installed_material['path'] + '.meta')
                    assert sha(material_raw) == installed_material['sha256']
                    assert sha(material_meta) == installed_material['meta_sha256']
                    assert re.search(rb'(?m)^guid: ' + installed_material['pointer']['guid'].encode() + rb'\r?$', material_meta)
                    relocations[key] = dict(receipt=move_receipt, record_pointer='/relocated_materials/' + str(index),
                        historical_object_sha256=sha(previous.get_raw_data()), source=apk.provenance(target),
                        object_sha256=sha(target.get_raw_data()), installed_material=installed_material)
                return relocations[key]

            for selection in basis['pending']:
                path = selection['path']
                if f'/Map/{map_id}/' not in path:
                    continue
                original_path = selected_roots[path]
                assert original_path == selection['original_path']
                location = locations.get(original_path)
                token = 'defaultpackage_' + original_path.replace('/', '_').lower()
                names = [n for n in native_inputs if n.endswith('.bundle') and token.startswith(n.removesuffix('.bundle') + '_')]
                name = location['bundle'] if location else max(names, key=len)
                previous = native_inputs[name]
                old_path = '.tools/source-packages/cloud/DefaultPackage/' + previous['raw_md5'] + '.bundle'
                if name not in loaded:
                    raw = read(old_path)
                    assert sha(raw) == previous['raw_sha256'] and hashlib.md5(raw).hexdigest() == previous['raw_md5']
                    loaded[name] = UnityPy.load(Apk.decode(raw))
                before, = [pointer.deref() for bundle in loaded[name].files.values() for file in serialized_files(bundle)
                    for key, pointer in file.container.items() if key.lower() == original_path.lower()]
                after = apk.asset(name, original_path)
                a, b = hierarchy(before), hierarchy(after)
                assert a.keys() == b.keys() and before.assets_file.name.lower() == after.assets_file.name.lower()
                old_external, new_external = [r.path for r in before.assets_file.externals], [r.path for r in after.assets_file.externals]
                objects, reindexed, references = {}, {}, []
                for pid, obj in b.items():
                    original = a[pid]
                    assert original.type == obj.type
                    if original.get_raw_data() != obj.get_raw_data():
                        reindexed[pid] = compare(original, obj, relocated_reference=relocation)
                    objects[pid] = dict(type=obj.type.name, sha256=sha(obj.get_raw_data()))
                    fields = schemas.read(obj) if obj.type.name == 'MonoBehaviour' else obj.read_typetree(check_read=True)
                    old_fields = fields if obj.type.name == 'MonoBehaviour' else original.read_typetree(check_read=True)
                    if obj.type.name == 'MonoBehaviour':
                        assert original.get_raw_data() == obj.get_raw_data()
                    old_refs = dict(pointers(old_fields))
                    for field, pointer in pointers(fields):
                        prior_pointer = old_refs[field]
                        assert prior_pointer['m_PathID'] == pointer['m_PathID']
                        old_i, new_i = prior_pointer['m_FileID'], pointer['m_FileID']
                        assert bool(old_i) == bool(new_i)
                        moved = None
                        if new_i and old_external[old_i - 1] != new_external[new_i - 1]:
                            moved = relocation(original, obj, field, prior_pointer, pointer)
                        elif not new_i and str(pointer['m_PathID']) not in b:
                            target_a, target_b = original.assets_file.objects[pointer['m_PathID']], obj.assets_file.objects[pointer['m_PathID']]
                            assert target_a.type == target_b.type and target_a.peek_name() == target_b.peek_name()
                        references.append(dict(owner=pid, field=field, historical_pointer=prior_pointer, pointer=pointer,
                            cab=new_external[new_i - 1] if new_i else after.assets_file.name, relocation=moved))
                payload, meta = read(path), read(path + '.meta')
                record = installed[path]
                assert record['sha256'] in (sha(payload), sha(payload.replace(b'\r\n', b'\n')))
                assert record['meta_sha256'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n')))
                for reference in references:
                    if reference['relocation']:
                        pointer = reference['relocation']['installed_material']['pointer']
                        assert ('{fileID: 2100000, guid: ' + pointer['guid'] + ', type: 2}').encode() in payload
                outputs.append(dict(path=path, sha256=sha(payload), previous_sha256=sha(payload), meta_sha256=sha(meta),
                    source=apk.provenance(after), object_sha256=sha(after.get_raw_data()), original_path=original_path,
                    historical=dict(receipt=binding_path, binding=record), historical_native_input=dict(path=old_path, sha256=inputs[old_path]),
                    objects=objects, reindexed_objects=reindexed, references=references,
                    historical_external_table=old_external, current_external_table=new_external,
                    format='Existing prefab format, local IDs, GUID and bytes retained; full native bytes unchanged except typed external table indices with proven actual dependency identities'))
                inputs.pop(path)
            print('Bound remaining label prefabs:', map_id, len(outputs), flush=True)
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for name in ('bind_current_reindexed_region_labels.py', 'compare_native_pointer_indices.py'):
        inputs['scripts/' + name] = sha((ROOT / 'scripts' / name).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    assert len(outputs) == len(basis['pending'])
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        relocated_materials=list(relocations.values()), schemas=schemas.records,
        operation='Complete the prior region-label selection by restoring authenticated historical native bytes through typed PPtr file-index normalization only. Compare every hierarchy object and used reference; moved materials require an existing authenticated current installation and matching prefab GUID. Retain same-format prefab bytes and metadata without runtime validation or unused resource conversion. Dependency payloads and runtime code remain separately sourced.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work.resolve())
