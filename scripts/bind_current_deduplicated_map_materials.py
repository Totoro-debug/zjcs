"""Bind unchanged current map Material values through recorded texture deduplication."""
import json
from pathlib import Path

from bind_current_map_entity_materials import field_values, references, original_references, matching_hash, fingerprint
from bind_current_materials import sha
from official_apk import Apk, ROOT, canonical_bundle_name
from official_source import OfficialSource
from prepare_unity_bundle_inputs import serialized_files


def bind():
    destination = ROOT / 'assets/reference/official-map/current-map13-deduplicated-materials-source-manifest.json'
    if destination.exists():
        raise FileExistsError(destination)
    paths = [ROOT / p for p in ('assets/reference/official-map/current-map13-entity-materials-source-manifest.json',
             'unity/Assets/Official/World/Map/13/Source/native-entity-materials.json',
             'assets/reference/official-map/map13-native-entity-materials-native-source-manifest.json',
             'assets/reference/shared-textures-source-manifest.json')]
    raw = [p.read_bytes() for p in paths]
    previous, table, native, sharing = [json.loads(r) for r in raw]
    inventory_path = OfficialSource().prepared_path / 'native-conversion/all-assets/inventory.json'
    inventory_raw = inventory_path.read_bytes()
    inventory = json.loads(inventory_raw)
    types = {(r['cab'].lower(), str(r['path_id'])):r['type'] for r in inventory['textures'] + inventory['shaders']}
    originals = {(r['cab'].lower(), r['path_id']):r for r in table['materials']}
    installed = {r['path']:r for r in native['outputs']}
    inputs = {p.relative_to(ROOT).as_posix():sha(r) for p, r in zip(paths, raw)}
    inputs[inventory_path.relative_to(ROOT).as_posix()] = sha(inventory_raw)
    inputs['scripts/bind_current_map_entity_materials.py'] = sha((ROOT / 'scripts/bind_current_map_entity_materials.py').read_bytes())
    outputs = []
    with Apk.current() as apk:
        if inventory['manifest'] != apk.version or not inventory['completed']:
            raise ValueError('Material reference inventory is not current')
        for pending in previous['pending']:
            if not pending['reason'].startswith('Installed native material differs'):
                continue
            name = pending['path']
            edge = sharing['bindings'][name]
            output = installed[name]
            if output['sha256'] not in (edge['before'], edge['after']):
                raise ValueError('Texture deduplication history does not match this Material')
            payload, meta = (ROOT / name).read_bytes(), (ROOT / (name + '.meta')).read_bytes()
            if not matching_hash(payload, edge['after']) or not matching_hash(meta, output['meta_sha256']):
                raise ValueError('Deduplicated Material changed outside the recorded operation')
            original = originals[pending['cab'], pending['path_id']]
            loaded = apk.load(canonical_bundle_name(apk.cabs[pending['cab']], apk.index))
            file, = [f for f in serialized_files(loaded) if f.name.lower() == pending['cab']]
            obj = file.objects[int(pending['path_id'])]
            if obj.type.name != 'Material':
                raise ValueError('Deduplicated Material source class changed')
            fields = obj.read_typetree()
            if field_values(fields) != field_values(original['fields']):
                raise ValueError('Current Material values require replacement')
            current = sorted(references(fields, obj, types), key=lambda r:r['field'])
            if current != sorted(original_references(original['pointers']), key=lambda r:r['field']):
                raise ValueError('Current Material reference identity changed')
            outputs.append(dict(path=name, sha256=sha(payload), meta_sha256=sha(meta),
                                source=apk.provenance(obj), original_sha256=sha(obj.get_raw_data()),
                                historical_output_sha256=output['sha256'], deduplicated_output_sha256=edge['after'],
                                runtime_fields_sha256=fingerprint(field_values(fields)), reference_identities_sha256=fingerprint(current)))
        proof = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256,
                     generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs, outputs=outputs,
                     replacement_policy='Current complete Material values and exact reference identities are unchanged. Installed Material text differs from its native receipt only through the recorded shared-texture GUID deduplication edge. Preserve verified current values, metadata and the canonical texture references. Dependency payloads are separately sourced. No conversion or runtime validation is needed for unchanged data.')
    for name, expected in inputs.items():
        if sha((ROOT / name).read_bytes()) != expected:
            raise ValueError('Deduplicated Material input changed: ' + name)
    for row in outputs:
        if sha((ROOT / row['path']).read_bytes()) != row['sha256'] or sha((ROOT / (row['path'] + '.meta')).read_bytes()) != row['meta_sha256']:
            raise ValueError('Deduplicated Material changed during binding')
    destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Bound current deduplicated map Materials:', len(outputs))


if __name__ == '__main__':
    bind()
