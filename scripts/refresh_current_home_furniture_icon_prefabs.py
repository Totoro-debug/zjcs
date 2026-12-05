"""Stage installed furniture icons from complete current native prefab fields."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import yaml

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from finalize_current_grid_entity_assets import layout
from home_native_cache_verification import code_receipt_matches
from home_native_prefab import restore_original_empty_values
from official_source import ROOT, OfficialSource
from prepare_current_partner_native import documents, identity, pointer, script_id
from prepare_partner_card_native import Dumper
from stage_current_npc_skeleton_data import schema_inputs

HISTORY = 'assets/reference/home-repair-native-source-manifest.json'
IMAGES = 'assets/reference/current-home-repair-images-source-manifest.json'
SHARED_IMAGES = 'assets/reference/current-existing-sprites-source-manifest.json'
MATERIALS = 'assets/reference/current-material-assets-source-manifest.json'
IDENTICAL = 'assets/reference/current-identical-native-assets-source-manifest.json'
DEST = 'unity/Assets/Official/Home/UI/Repair/'
RECEIPT = 'assets/reference/current-home-furniture-icon-prefabs-source-manifest.json'


class PendingDependency(ValueError):
    pass


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def normalized(value):
    if isinstance(value, dict):
        return {k: '' if k in ('m_Name', 'm_EditorClassIdentifier') and v is None else normalized(v) for k, v in value.items()}
    if isinstance(value, list): return [normalized(v) for v in value]
    return value


def stage(work):
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').exists()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent icon dependency edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    source = OfficialSource()
    history = json.loads(read(HISTORY))
    images = json.loads(read(IMAGES))
    shared_images = json.loads(read(SHARED_IMAGES))
    material_data = json.loads(read(MATERIALS))
    identical = json.loads(read(IDENTICAL))
    assert images['manifest'] == source.version and images['apk_sha256'] == source.apk_sha256
    assert shared_images['manifest'] == source.version and shared_images['apk_sha256'] == source.apk_sha256
    assert material_data['manifest'] == source.version and material_data['apk_sha256'] == source.apk_sha256
    assert identical['manifest'] == source.version and identical['apk_sha256'] == source.apk_sha256
    sprites = {r['identity'].lower(): r for r in images['sprites']}
    shared_sprites = {(r['source']['bundle'], r['source']['path_id']): r for r in shared_images['sprites']}
    material_outputs = {r['path']: r for r in material_data['outputs']}
    materials = {(r['source']['bundle'], r['source']['path_id']): dict(r, **material_outputs[r['path']]) for r in material_data['sources']}
    identical_objects = {(r['bundle'], r['original_path_id']): r for r in identical['outputs']
        if r.get('type') == 'MonoBehaviour' and r.get('previous_receipt') == HISTORY}
    historical_objects = {(r['source']['bundle'], r['source']['path_id']): r for r in history['objects'].values()}
    cache = source.prepared_path / 'native-conversion'
    checkpoint_path = cache / 'native-export-source-manifest.json'
    checkpoint = json.loads(read(checkpoint_path.relative_to(ROOT).as_posix()))
    assert checkpoint['manifest'] == source.version
    union = cache / 'source-manifest.json'
    assert sha(read(union.relative_to(ROOT).as_posix())) == checkpoint['input_manifest_sha256']
    assert code_receipt_matches(source.prepared_path / 'code-manifest.json', checkpoint['code_manifest_sha256'], source.version)
    exported = {r['path']: r['sha256'] for r in checkpoint['outputs']}
    schemas_proof = schema_inputs(source)
    for row in schemas_proof: assert sha(read(row['path'])) == row['sha256']
    managed = source.prepared_path / 'native-conversion/changed-inputs/Managed'
    if not managed.exists(): managed = cache / 'inputs/Managed'
    schemas = CurrentSchemas(managed)
    originals = {r['name']: r for r in history['native_recovery']['prefabs']}
    names = [name for name in history['roots'] if name not in ('FurnitureRepairDialog', 'FurnitureRepairedNotifyDialog', 'PlayerPropItemVariant')]
    outputs, pending = [], []
    with CurrentNativeApk(cache, source.version) as apk:
        def prepare_icon(name):
            path = DEST + name + '.prefab'
            before, metadata = read(path), read(path + '.meta')
            native_name = 'ExportedProject/Assets/Prefabs/UI/Home/Furniture/' + name + '.prefab'
            native = cache / 'native-export' / native_name
            raw = read(native.relative_to(ROOT).as_posix())
            assert sha(raw) == exported[native_name]
            old, current = documents(before.decode('utf-8-sig')), documents(raw.decode('utf-8-sig'))
            bundle = originals[name]['originalSource']['bundle']
            root = apk.asset(bundle, '/Prefabs/UI/Home/Furniture/' + name + '.prefab')

            def root_id(docs):
                return next(i for i, d in docs.items() if d.get('GameObject', {}).get('m_Name') == name
                    and docs[d['GameObject']['m_Component'][0]['component']['fileID']]['RectTransform']['m_Father']['fileID'] == 0)

            mapping, references, objects, scripts, native_fields_by_id = {}, {}, [], [], {}
            source_ids, owners, source_references = {}, {}, {}

            def external(source_fields, native_fields, owner):
                if isinstance(source_fields, dict) and set(source_fields) == {'m_FileID', 'm_PathID'}:
                    if not source_fields['m_PathID'] or not isinstance(native_fields, dict) or not native_fields.get('guid'):
                        return
                    obj = pointer(source_fields, owner)
                    if native_fields['guid'].startswith('0000000000000000'):
                        source_references[identity(obj)] = native_fields
                        return
                    origin = apk.provenance(obj)
                    if obj.type.name == 'Sprite':
                        row = sprites.get(identity(obj).lower()) or shared_sprites[(origin['bundle'], origin['path_id'])]
                        assert row['object_sha256'] == sha(obj.get_raw_data())
                        file_id = 21300000
                    elif obj.type.name == 'Material':
                        row = materials[(origin['bundle'], origin['path_id'])]
                        assert row['original_sha256'] == sha(obj.get_raw_data())
                        file_id = 2100000
                    elif obj.type.name == 'MonoBehaviour' and (origin['bundle'], origin['path_id']) in identical_objects:
                        key = (origin['bundle'], origin['path_id'])
                        row, previous = identical_objects[key], historical_objects[key]
                        assert sha(obj.get_raw_data()) == previous['original_sha256']
                        assert origin['bundle_hash'] == previous['source']['bundle_hash']
                        assert origin.get('raw_sha256', origin.get('bundle_sha256')) == previous['source'].get('raw_sha256', previous['source'].get('bundle_sha256'))
                        file_id = 11400000
                    else:
                        raise PendingDependency(dict(type=obj.type.name, source=origin,
                            object_sha256=sha(obj.get_raw_data()), reason='Bind the existing current dependency before updating this icon'))
                    assert sha(read(row['path'])) == row['sha256']
                    meta = read(row['path'] + '.meta')
                    assert sha(meta) == row['meta_sha256']
                    local_guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
                    if row.get('guid'): assert local_guid == row['guid']
                    key = (native_fields['fileID'], native_fields['guid'], native_fields['type'])
                    target = dict(fileID=file_id, guid=local_guid, type=2)
                    assert key not in references or references[key] == target
                    references[key] = target
                    source_references[identity(obj)] = target
                elif isinstance(source_fields, dict) and isinstance(native_fields, dict):
                    for key in source_fields.keys() & native_fields.keys():
                        if key != 'm_Script': external(source_fields[key], native_fields[key], owner)
                elif isinstance(source_fields, list) and isinstance(native_fields, list):
                    assert len(source_fields) == len(native_fields)
                    for a, b in zip(source_fields, native_fields): external(a, b, owner)

            def visit(go, current_id, old_id):
                a, b = current[current_id]['GameObject'], old[old_id]['GameObject']
                assert a['m_Name'] == b['m_Name'] == go.read().m_Name
                mapping[current_id] = old_id
                source_ids[identity(go)] = old_id
                source_components = go.read().m_Component
                assert len(a['m_Component']) == len(b['m_Component']) == len(source_components)
                for pair, ca, cb in zip(source_components, a['m_Component'], b['m_Component']):
                    obj = pair.component.deref()
                    cid, oid = ca['component']['fileID'], cb['component']['fileID']
                    assert next(iter(current[cid])) == next(iter(old[oid])) == obj.type.name
                    mapping[cid] = oid
                    source_ids[identity(obj)] = oid
                    owners[oid] = obj
                    body = current[cid][obj.type.name]
                    fields = schemas.read(obj) if obj.type.name == 'MonoBehaviour' else obj.read_typetree()
                    native_fields_by_id[oid] = (obj.type.name, fields)
                    if obj.type.name == 'MonoBehaviour':
                        mono = obj.read(check_read=False).m_Script.read()
                        full = '.'.join(filter(None, (mono.m_Namespace, mono.m_ClassName)))
                        binding = history['script_bindings'][full]
                        assert body['m_Script']['fileID'] == script_id(mono)
                        assert old[oid]['MonoBehaviour']['m_Script'] == binding['pointer']
                        script = read(binding['path'])
                        meta = read(binding['path'] + '.meta')
                        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() == binding['pointer']['guid']
                        key = tuple(body['m_Script'][k] for k in ('fileID', 'guid', 'type'))
                        assert key not in references or references[key] == binding['pointer']
                        references[key] = binding['pointer']
                        scripts.append(dict(type=full, script=binding['path'], sha256=sha(script)))
                    external(fields, body, obj)
                    objects.append(dict(source=apk.provenance(obj), sha256=sha(obj.get_raw_data()), current_id=cid, installed_id=oid))
                ct = current[a['m_Component'][0]['component']['fileID']]['RectTransform']
                ot = old[b['m_Component'][0]['component']['fileID']]['RectTransform']
                children = source_components[0].component.read().m_Children
                assert len(ct['m_Children']) == len(ot['m_Children']) == len(children)
                for child, ca, cb in zip(children, ct['m_Children'], ot['m_Children']):
                    cg = current[ca['fileID']]['RectTransform']['m_GameObject']['fileID']
                    og = old[cb['fileID']]['RectTransform']['m_GameObject']['fileID']
                    visit(child.read().m_GameObject.deref(), cg, og)

            visit(root, root_id(current), root_id(old))
            assert set(mapping) == set(current) and set(mapping.values()) == set(old)

            def remap_reference(match):
                file_id, guid, kind = match.groups()
                key = (int(file_id), guid.decode(), int(kind))
                if guid.startswith(b'0000000000000000'): return match[0]
                target = references[key]
                return ('{fileID: ' + str(target['fileID']) + ', guid: ' + target['guid'] + ', type: ' + str(target['type']) + '}').encode()

            payload = re.sub(rb'\{fileID: (-?\d+), guid: ([a-f0-9]{32}), type: (\d+)\}', remap_reference, raw)
            payload = re.sub(rb'(?m)^(--- !u!\d+ &)(-?\d+)', lambda m: m[1] + str(mapping[int(m[2])]).encode(), payload)
            payload = re.sub(rb'\{fileID: (-?\d+)\}', lambda m: b'{fileID: ' + str(mapping[int(m[1])] if int(m[1]) else 0).encode() + b'}', payload)
            after = documents(payload.decode('utf-8-sig'))
            restored_empty_fields = []
            recovered_fields = []

            def convert_native(value, owner):
                if isinstance(value, dict) and set(value) == {'m_FileID', 'm_PathID'}:
                    if not value['m_PathID']: return dict(fileID=0)
                    obj = pointer(value, owner)
                    if identity(obj) in source_ids: return dict(fileID=source_ids[identity(obj)])
                    assert identity(obj) in source_references, ('Resolve current-field external object', name, identity(obj))
                    return source_references[identity(obj)]
                if isinstance(value, dict):
                    if set(value) == {'class', 'ns', 'asm'}:
                        assert value == dict(**{'class': 'StateGameObjectConfig', 'ns': '', 'asm': 'Framework'}), value
                        return dict(**{'class': 'WorldStateGameObjectConfig', 'ns': 'Zjcs.Official.WorldUI', 'asm': 'Zjcs.Official.WorldUI'})
                    return {k: convert_native(v, owner) for k, v in value.items()}
                if isinstance(value, list): return [convert_native(v, owner) for v in value]
                return int(value) if isinstance(value, bool) else value

            for oid, (kind, fields) in native_fields_by_id.items():
                missing = fields.keys() - after[oid][kind].keys()
                if missing:
                    assert kind == 'MonoBehaviour' and missing == {'mRequiredStateSwitch', 'references'}, (name, oid, missing)
                    recovered_fields.append(dict(id=oid, fields=sorted(missing),
                        managed_type_mapping=dict(native='Framework.StateGameObjectConfig', installed='Zjcs.Official.WorldUI.WorldStateGameObjectConfig')))
                if kind == 'MonoBehaviour':
                    for key, value in fields.items():
                        if key != 'm_Script': after[oid][kind][key] = convert_native(value, owners[oid])
                    body = yaml.dump(normalized(after[oid]), Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)
                    replacement = ('--- !u!114 &' + str(oid) + '\n' + body).encode()
                    pattern = rb'(?ms)^--- !u!114 &' + str(oid).encode() + rb'\r?\n.*?(?=^--- !u!|\Z)'
                    payload, count = re.subn(pattern, lambda _: replacement, payload)
                    assert count == 1
                restored = restore_original_empty_values(fields, after[oid][kind])
                if restored: restored_empty_fields.append(dict(id=oid, fields=restored))
            changed_format = layout(normalized(old)) != layout(normalized(after))
            decoded = documents(payload.decode('utf-8-sig'))
            for oid, (kind, fields) in native_fields_by_id.items():
                restore_original_empty_values(fields, decoded[oid][kind])
            assert normalized(decoded) == normalized(after), ('Serialized current fields diverged', name)
            staged = work / 'staged' / path
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(payload)
            record = dict(path=path, sha256=sha(payload), previous_sha256=sha(before), meta_sha256=sha(metadata),
                root_source=apk.provenance(root), root_sha256=sha(root.get_raw_data()), objects=objects, scripts=scripts,
                source_export=dict(path=native.relative_to(ROOT).as_posix(), sha256=sha(raw)), format_change=changed_format,
                layout_empty_values_from_native_fields=restored_empty_fields, recovered_original_fields=recovered_fields)
            (pending if changed_format else outputs).append(record)
            print('Staged existing icon:', name, 'same format:', not changed_format, flush=True)
        for name in names:
            try:
                prepare_icon(name)
            except PendingDependency as error:
                pending.append(dict(path=DEST + name + '.prefab', dependency=error.args[0]))
                print('Existing icon requires dependency binding:', name, error.args[0]['type'], flush=True)
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        pending=pending, schemas=schemas.records, generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        operation='Replace only existing furniture icon prefabs with complete authenticated current native fields and hierarchy. Preserve installed object IDs, resource GUIDs, existing runtime script bindings and already-current Sprite dependencies. Same-format roots require no runtime validation; changed layouts remain staged. No unused furniture or dependency conversion.')
    (work / 'home-furniture-icon-plan.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Staged existing furniture icons:', len(outputs), 'same format;', len(pending), 'changed format.', flush=True)


def install(work):
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').exists()
    assert not (ROOT / RECEIPT).exists()
    proof = json.loads((work / 'home-furniture-icon-plan.json').read_bytes())
    source = OfficialSource()
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    assert proof['generator']['sha256'] == sha(Path(__file__).read_bytes())
    assert not proof['pending'] and len(proof['outputs']) == 13
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in proof['inputs'].items():
        assert path not in dirty, ('Concurrent icon dependency edit', path)
        assert sha((ROOT / path).read_bytes()) == digest, path
    writes = {}
    for row in proof['outputs']:
        path = row['path']
        assert path.startswith(DEST) and not row['format_change']
        before = (ROOT / path).read_bytes()
        assert sha(before) == row['previous_sha256']
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256']
        payload = (work / 'staged' / path).read_bytes()
        assert sha(payload) == row['sha256']
        decoded = documents(payload.decode('utf-8-sig'))
        for match in re.finditer(rb'\{fileID: (-?\d+)\}', payload):
            assert int(match[1]) == 0 or int(match[1]) in decoded, (path, match[1])
        backup = work / 'preimages' / path
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_bytes(before)
        assert sha(backup.read_bytes()) == row['previous_sha256']
        writes[path] = payload
    for path, payload in writes.items():
        assert sha((ROOT / path).read_bytes()) == proof['inputs'][path]
        (ROOT / path).write_bytes(payload)
    (ROOT / RECEIPT).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Replaced existing same-format furniture icon prefabs:', len(writes), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', required=True, type=Path)
    p.add_argument('--install', action='store_true')
    args = p.parse_args()
    (install if args.install else stage)(args.work.resolve())
