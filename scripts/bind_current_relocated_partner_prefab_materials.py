"""Bind an existing prefab whose only native changes move already-migrated materials."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

import UnityPy

from bind_current_map14_environment_prefabs import hierarchy
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import encode, sha
from stage_current_partner_detail_prefab_components import normalize

RECEIPT = 'assets/reference/current-relocated-partner-prefab-materials-source-manifest.json'


def bind_one(work, prefab_name):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    source, schemas = OfficialSource(), CurrentSchemas()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, path
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history_path = 'assets/reference/partner-detail-actor-native-source-manifest.json'
    material_path = 'assets/reference/current-relocated-partner-materials-source-manifest.json'
    history, migrated = json.loads(read(history_path)), json.loads(read(material_path))
    assert migrated['manifest'] == source.version and migrated['apk_sha256'] == source.apk_sha256
    template, = [r for r in history['template_selection'] if r['name'] == prefab_name]
    origin = template['source']['originalSource']
    old_path = '.tools/source-packages/cloud/DefaultPackage/' + origin['bundle_hash'] + '.bundle'
    old_raw = read(old_path)
    assert sha(old_raw) == origin['bundle_sha256'] and hashlib.md5(old_raw).hexdigest() == origin['bundle_hash']
    old_objects = {str(obj.path_id): obj for obj in UnityPy.load(Apk.decode(old_raw)).objects}
    before = old_objects[origin['path_id']]
    path = 'unity/Assets/Official/Partners/Resources/PartnerDetailActors/' + template['name'] + '.prefab'
    raw, meta = read(path), read(path + '.meta')
    for name, payload in [(path, raw), (path + '.meta', meta)]:
        assert history['installed_output_sha256'][name] in (sha(payload), sha(payload.replace(b'\r\n', b'\n')))
    docs = documents(raw.decode().replace('\r\n', '\n'))
    local = {}

    def bind_ids(go, local_id):
        body = docs[local_id]['GameObject']
        assert go.read().m_Name == body['m_Name']
        local[str(go.path_id)] = local_id
        native_components = [p.component.deref() for p in go.read().m_Component]
        components = [r['component']['fileID'] for r in body['m_Component'] if r['component']['fileID'] not in template['bootstraps']]
        assert len(native_components) == len(components)
        for obj, file_id in zip(native_components, components):
            assert list(docs[file_id]) == [obj.type.name]
            local[str(obj.path_id)] = file_id
            if obj.type.name in ('Transform', 'RectTransform'):
                children = docs[file_id][obj.type.name]['m_Children']
                assert len(children) == len(obj.read().m_Children)
                for child, mapped in zip(obj.read().m_Children, children):
                    target = next(iter(docs[mapped['fileID']].values()))['m_GameObject']['fileID']
                    bind_ids(child.read().m_GameObject.deref(), target)

    bind_ids(before, history['roots'][template['name']]['fileID'])
    migrated_outputs = {r['path']: r for r in migrated['outputs']}
    aliases, dependencies, changes = {}, [], []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        current, = [obj for obj in apk.objects(origin['bundle']) if str(obj.path_id) == origin['path_id']]
        a, b = hierarchy(before), hierarchy(current)
        assert set(a) == set(b) == set(local)
        for pid, obj in b.items():
            if obj.type.name != 'ParticleSystemRenderer':
                continue
            old_fields, new_fields = a[pid].read_typetree(check_read=True), obj.read_typetree(check_read=True)
            if normalize(old_fields['m_Materials'], a[pid]) == normalize(new_fields['m_Materials'], obj):
                continue
            old_refs, new_refs = a[pid].read().m_Materials, obj.read().m_Materials
            assert len(old_refs) == len(new_refs) == 1
            old_pointer = normalize(old_fields['m_Materials'], a[pid])[0]['pointer']
            historical_material = history['objects'][':'.join(old_pointer)]
            previous_source = historical_material['source']
            material_input = '.tools/source-packages/cloud/DefaultPackage/' + previous_source['bundle_hash'] + '.bundle'
            material_input_raw = read(material_input)
            assert sha(material_input_raw) == previous_source['bundle_sha256']
            assert hashlib.md5(material_input_raw).hexdigest() == previous_source['bundle_hash']
            old_material, = [o for o in UnityPy.load(Apk.decode(material_input_raw)).objects
                if str(o.path_id) == previous_source['path_id']]
            assert [old_material.assets_file.name.lower(), str(old_material.path_id)] == old_pointer
            assert old_material.type.name == historical_material['type'] == 'Material'
            assert sha(old_material.get_raw_data()) == historical_material['original_sha256']
            new_material = new_refs[0].deref()
            record, = [r for r in migrated['sources'] if r['source'] == apk.provenance(new_material)
                and r['historical_source'] == previous_source]
            assert sha(new_material.get_raw_data()) == record['original_sha256']
            assert sha(old_material.get_raw_data()) == record['historical_original_sha256']
            material_raw, material_meta = read(record['path']), read(record['path'] + '.meta')
            installed = migrated_outputs[record['path']]
            assert sha(material_raw) == installed['sha256'] and sha(material_meta) == installed['meta_sha256']
            guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', material_meta)[1].decode()
            assert guid == history['isolated_serialization_guids'].get(historical_material['guid'], historical_material['guid'])
            pointer = dict(fileID=2100000, guid=guid, type=2)
            assert docs[local[pid]]['ParticleSystemRenderer']['m_Materials'] == [pointer]
            for material in (old_material, new_material):
                aliases[(material.assets_file.name.lower(), str(material.path_id))] = guid
            dependencies.append(dict(path=record['path'], sha256=sha(material_raw), meta_sha256=sha(material_meta),
                source=record['source'], pointer=pointer, original_sha256=record['original_sha256']))
            changes.append(dict(path_id=pid, file_id=local[pid], field='m_Materials', local_pointer=pointer))
        print('Authenticated relocated material references:', prefab_name, len(changes), flush=True)
        assert len(changes) == {'NpcDetailLiveItem_10505': 5, 'NpcDetailLiveItem_10602': 1, 'NpcDetailLiveItem_10604': 1}[prefab_name]

        def canonical(value):
            if isinstance(value, dict):
                if set(value) == {'pointer'} and tuple(value['pointer']) in aliases:
                    return dict(local_material_guid=aliases[tuple(value['pointer'])])
                return {k: canonical(v) for k, v in value.items()}
            return [canonical(v) for v in value] if isinstance(value, list) else value

        for pid, obj in b.items():
            previous = a[pid]
            assert previous.type.name == obj.type.name
            if obj.type.name == 'MonoBehaviour':
                script = obj.read(check_read=False).m_Script.read()
                name = '.'.join(filter(None, (script.m_Namespace, script.m_ClassName)))
                old_fields = previous.read_typetree(nodes=schemas.tree(script.m_AssemblyName, name), check_read=True)
                new_fields = schemas.read(obj)
            else:
                old_fields, new_fields = previous.read_typetree(check_read=True), obj.read_typetree(check_read=True)
            assert canonical(normalize(old_fields, previous)) == canonical(normalize(new_fields, obj)), pid
        provenance = apk.provenance(current)
        read(apk.native_union_identity['path'])
    for name in ('scripts/bind_current_relocated_partner_prefab_materials.py',
            'scripts/stage_current_partner_detail_prefab_components.py', 'scripts/current_component_schemas.py',
            'scripts/current_native_apk.py', 'scripts/official_apk.py'):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    inputs.pop(path)
    output = dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), source=provenance,
        dependencies=dependencies, reference_relocations=changes, historical=dict(receipt=history_path),
        format='Complete current native hierarchy and fields equal the historical projection after authenticated material-package relocation; existing local material GUIDs already select the complete current migrated materials')
    return dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=[output], schemas=schemas.records, validation_required=False,
        operation='Preserve the existing prefab only after complete current/native field and reference comparison, authenticating the five relocated original material objects, their already-migrated local bytes and exact renderer GUID references. No node, field or dependency format changes; no unused assets converted.')


def bind(work):
    assert not (ROOT / RECEIPT).exists()
    results = [bind_one(work, name) for name in ('NpcDetailLiveItem_10505', 'NpcDetailLiveItem_10602', 'NpcDetailLiveItem_10604')]
    inputs, outputs = {}, []
    for result in results:
        for path, digest in result['inputs'].items():
            assert path not in inputs or inputs[path] == digest
            inputs[path] = digest
        outputs.extend(result['outputs'])
    combined = dict(format=1, manifest=results[0]['manifest'], apk_sha256=results[0]['apk_sha256'],
        inputs=inputs, outputs=outputs, validation_required=False,
        schema_scopes=[dict(path=r['outputs'][0]['path'], schemas=r['schemas']) for r in results],
        operation='Bind existing current prefab hierarchies after complete native field/reference comparison. Authenticate existing local references to any already-migrated material objects when their source package changes. Identical serialized fields/formats and existing current dependency aliases preserve prefab bytes and GUIDs without runtime verification; no unused assets converted.')
    (ROOT / RECEIPT).write_bytes(encode(combined))
    print('Bound current unchanged/relocated-material prefabs:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work.resolve())
