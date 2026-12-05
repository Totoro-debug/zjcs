"""Stage installed furniture icons from complete current native prefab fields."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import uuid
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
WINDOW_RECEIPT = 'assets/reference/current-home-repair-window-prefabs-source-manifest.json'
FONTS = 'assets/reference/current-existing-sdf-fonts-source-manifest.json'
WWISE = 'assets/reference/current-wwise-reference-assets-source-manifest.json'
ANIMATIONS = 'assets/reference/current-native-animation-assets-source-manifest.json'
WINDOW_SHARED_IMAGES = ('assets/reference/current-home-cart-windows-images-source-manifest.json',)
SOUNDS = 'assets/reference/current-existing-native-audio-source-manifest.json'
SOUND_FIELDS = {'ButtonSound': {'ClickEvent'}, 'PopupWindowSound': {'ShowSound', 'HideSound'}}
WINDOW_NAMES = ('FurnitureRepairDialog', 'FurnitureRepairedNotifyDialog', 'PlayerPropItemVariant')


class PendingDependency(ValueError):
    pass


class PendingLayout(ValueError):
    pass


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def normalized(value):
    if isinstance(value, dict):
        return {k: '' if k in ('m_Name', 'm_EditorClassIdentifier') and v is None else normalized(v) for k, v in value.items()}
    if isinstance(value, list): return [normalized(v) for v in value]
    return value


def stage(work, windows=False):
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').exists()
    receipt = WINDOW_RECEIPT if windows else RECEIPT
    assert not (ROOT / receipt).exists()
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
    if windows:
        for image_receipt in WINDOW_SHARED_IMAGES:
            shared = json.loads(read(image_receipt))
            assert shared['manifest'] == source.version and shared['apk_sha256'] == source.apk_sha256
            for row in shared['sprites']: sprites.setdefault(row['identity'].lower(), row)
    shared_sprites = {(r['source']['bundle'], r['source']['path_id']): r for r in shared_images['sprites']}
    material_outputs = {r['path']: r for r in material_data['outputs']}
    materials = {(r['source']['bundle'], r['source']['path_id']): dict(r, **material_outputs[r['path']]) for r in material_data['sources']}
    materials_by_path = {r['path']: dict(r, **material_outputs[r['path']]) for r in material_data['sources']}
    font_groups = {}
    wwise_objects = {}
    animation_objects = {}
    audio_outputs = {}
    if windows:
        fonts = json.loads(read(FONTS))
        assert fonts['manifest'] == source.version and fonts['apk_sha256'] == source.apk_sha256
        for row in fonts['outputs']:
            if row.get('source') and row.get('material_path') and row.get('atlas_path') and row['path'].endswith('.asset'):
                font_groups.setdefault((row['source']['bundle'], row['source']['path_id']), []).append(row)
        wwise = json.loads(read(WWISE))
        assert wwise['manifest'] == source.version and wwise['apk_sha256'] == source.apk_sha256
        wwise_objects = {(r['source']['bundle'], r['source']['path_id']): r for r in wwise['outputs']}
        animations = json.loads(read(ANIMATIONS))
        assert animations['manifest'] == source.version and animations['apk_sha256'] == source.apk_sha256
        for row in animations['outputs']:
            if row.get('source') and row.get('original_sha256') and row.get('type') in ('AnimationClip', 'AnimatorController', 'AnimatorOverrideController'):
                animation_objects.setdefault((row['source']['bundle'], row['source']['path_id']), []).append(row)
        sounds = json.loads(read(SOUNDS))
        assert sounds['manifest'] == source.version and sounds['apk_sha256'] == source.apk_sha256
        audio_outputs = {r['guid']: r for r in sounds['outputs'] if r.get('guid')}
    identical_objects = {}
    for row in identical['outputs']:
        if row.get('type') in ('MonoBehaviour', 'AnimationClip', 'Mesh', 'AnimatorController', 'AnimatorOverrideController') or row['path'].endswith('.controller'):
            identical_objects.setdefault((row['bundle'], row['original_path_id']), []).append(row)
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
    names = list(WINDOW_NAMES) if windows else [name for name in history['roots'] if name not in WINDOW_NAMES]
    outputs, pending, required_assets, required_records = [], [], {}, []
    with CurrentNativeApk(cache, source.version) as apk:
        def prepare_icon(name):
            path = DEST + name + '.prefab'
            before, metadata = read(path), read(path + '.meta')
            relative = originals[name]['nativeSource'].split('/ExportedProject/Assets/', 1)[1]
            native_name = 'ExportedProject/Assets/' + relative
            native = cache / 'native-export' / native_name
            raw = read(native.relative_to(ROOT).as_posix())
            assert sha(raw) == exported[native_name]
            old, current = documents(before.decode('utf-8-sig')), documents(raw.decode('utf-8-sig'))
            bundle = originals[name]['originalSource']['bundle']
            root = apk.asset(bundle, '/' + relative)
            # A TMP font and its material must share the same owned dynamic
            # atlas instance. Reuse an authenticated installed font closure;
            # never mix equivalent copies with different runtime atlas GUIDs.
            local_materials, local_fonts = dict(materials), {}
            old_guids = set(re.findall(rb'guid: ([a-f0-9]{32})', before))
            for key, candidates in font_groups.items():
                choices = []
                for candidate in candidates:
                    font_path, mat_path = candidate['path'], candidate['material_path']
                    closure = [font_path, mat_path, candidate['atlas_path']]
                    if any(p in dirty or p + '.meta' in dirty for p in closure): continue
                    if mat_path not in materials_by_path: continue
                    meta = (ROOT / (font_path + '.meta')).read_bytes()
                    guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1]
                    choices.append((guid not in old_guids, font_path, candidate))
                if not choices: continue
                chosen = min(choices, key=lambda item: item[:2])[2]
                local_fonts[key] = chosen
                material = materials_by_path[chosen['material_path']]
                material_key = (material['source']['bundle'], material['source']['path_id'])
                local_materials[material_key] = material

            def root_id(docs):
                return next(i for i, d in docs.items() if d.get('GameObject', {}).get('m_Name') == name
                    and next(iter(docs[d['GameObject']['m_Component'][0]['component']['fileID']].values()))['m_Father']['fileID'] == 0)

            mapping, references, objects, scripts, native_fields_by_id = {}, {}, [], [], {}
            deferred_sound_references = set()
            source_ids, owners, source_references = {}, {}, {}
            removed_objects, managed_type_mappings = [], set()
            script_types, sound_adaptations = {}, []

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
                        row = local_materials[(origin['bundle'], origin['path_id'])]
                        assert row['original_sha256'] == sha(obj.get_raw_data())
                        file_id = 2100000
                    elif obj.type.name == 'MonoBehaviour' and (origin['bundle'], origin['path_id']) in local_fonts:
                        row = local_fonts[(origin['bundle'], origin['path_id'])]
                        assert row['object_sha256'] == sha(obj.get_raw_data())
                        file_id = 11400000
                    elif obj.type.name == 'MonoBehaviour' and (origin['bundle'], origin['path_id']) in wwise_objects:
                        row = wwise_objects[(origin['bundle'], origin['path_id'])]
                        assert row['object_sha256'] == sha(obj.get_raw_data())
                        file_id = 11400000
                    elif windows and obj.type.name == 'MonoBehaviour' and obj.read(check_read=False).m_Script.read().m_ClassName == 'WwiseEventReference':
                        # This metadata is reached by an existing window. Its
                        # event was absent from the old project, so add only the
                        # required reference, using the established native port.
                        fields = schemas.read(obj)
                        template = next(r for r in wwise['outputs'] if r.get('native_class') == 'WwiseEventReference')
                        template_raw = read(template['path'])
                        assert sha(template_raw) == template['sha256']
                        script = template['script_binding']
                        assert sha(read(script['path'])) == script['sha256']
                        body = documents(template_raw.decode('utf-8-sig'))[11400000]['MonoBehaviour']
                        assert set(fields) == {'m_GameObject', 'm_Enabled', 'm_Script', 'm_Name', 'objectName', 'id', 'guid'}
                        for field, value in fields.items():
                            if field == 'm_Script': continue
                            if isinstance(value, dict):
                                assert value == dict(m_FileID=0, m_PathID=0)
                                value = dict(fileID=0)
                            body[field] = value
                        path = DEST + 'Wwise/ScriptableObjects/Event/' + fields['m_Name'] + '.asset'
                        assert Path(path).name == fields['m_Name'] + '.asset'
                        assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
                        guid = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-home-repair-required-wwise:' + path).hex
                        payload = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\n'
                            + yaml.dump({'MonoBehaviour': body}, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()
                        metadata = ('fileFormatVersion: 2\nguid: ' + guid + '\nNativeFormatImporter:\n'
                            '  externalObjects: {}\n  mainObjectFileID: 11400000\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode()
                        required_assets[path], required_assets[path + '.meta'] = payload, metadata
                        row = dict(path=path, sha256=sha(payload), meta_sha256=sha(metadata), source=origin,
                            object_sha256=sha(obj.get_raw_data()), native_fields=fields, type='MonoBehaviour',
                            required_by=DEST + name + '.prefab', reason='Current original event reference required by the replaced existing notification window')
                        required_records.append(row)
                        wwise_objects[(origin['bundle'], origin['path_id'])] = row
                        file_id = 11400000
                    elif (origin['bundle'], origin['path_id']) in animation_objects:
                        key = (origin['bundle'], origin['path_id'])
                        previous = historical_objects[key]
                        choices = []
                        for candidate in animation_objects[key]:
                            if candidate['path'] in dirty or candidate['path'] + '.meta' in dirty: continue
                            meta = (ROOT / (candidate['path'] + '.meta')).read_bytes()
                            guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
                            choices.append((guid != previous['guid'], candidate['path'], candidate))
                        if not choices:
                            raise PendingDependency(dict(type=obj.type.name, source=origin, reason='Current animation dependency is being edited'))
                        row = min(choices, key=lambda item: item[:2])[2]
                        assert row['original_sha256'] == sha(obj.get_raw_data())
                        payload_docs = documents(read(row['path']).decode('utf-8-sig'))
                        file_id, = [oid for oid, document in payload_docs.items() if obj.type.name in document]
                    elif (origin['bundle'], origin['path_id']) in identical_objects:
                        key = (origin['bundle'], origin['path_id'])
                        previous = historical_objects[key]
                        choices = []
                        for candidate in identical_objects[key]:
                            if candidate['path'] in dirty or candidate['path'] + '.meta' in dirty: continue
                            meta = (ROOT / (candidate['path'] + '.meta')).read_bytes()
                            guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
                            choices.append((guid != previous['guid'], candidate['path'], candidate))
                        if not choices:
                            raise PendingDependency(dict(type=obj.type.name, source=origin, reason='Current identical dependency is being edited'))
                        row = min(choices, key=lambda item: item[:2])[2]
                        retained = identical['bundles'][origin['bundle']]
                        assert origin['bundle_hash'] == retained['bundle_hash']
                        assert origin.get('raw_sha256', origin.get('bundle_sha256')) == retained['sha256']
                        payload_docs = documents(read(row['path']).decode('utf-8-sig'))
                        file_id, = [oid for oid, document in payload_docs.items() if obj.type.name in document]
                    else:
                        raise PendingDependency(dict(type=obj.type.name, source=origin,
                            name=obj.read(check_read=False).m_Name, object_sha256=sha(obj.get_raw_data()),
                            reason='Bind the existing current dependency before updating this icon'))
                    asset_payload = required_assets[row['path']] if row['path'] in required_assets else read(row['path'])
                    assert sha(asset_payload) == row['sha256']
                    meta = required_assets[row['path'] + '.meta'] if row['path'] + '.meta' in required_assets else read(row['path'] + '.meta')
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
                if len(a['m_Component']) != len(source_components):
                    raise PendingLayout(dict(node=go.read().m_Name, export_count=len(a['m_Component']), current_count=len(source_components)))
                old_pairs = list(b['m_Component'])
                aligned = []
                for pair in source_components:
                    obj = pair.component.deref()
                    expected = None
                    if obj.type.name == 'MonoBehaviour':
                        mono = obj.read(check_read=False).m_Script.read()
                        full = '.'.join(filter(None, (mono.m_Namespace, mono.m_ClassName)))
                        expected = history['script_bindings'][full]['pointer']
                    matches = [candidate for candidate in old_pairs
                        if obj.type.name in old[candidate['component']['fileID']]
                        and (expected is None or old[candidate['component']['fileID']][obj.type.name]['m_Script'] == expected)]
                    if not matches: break
                    aligned.append(matches[0])
                    old_pairs.remove(matches[0])
                bloom = history['script_bindings']['UIBloomGroup']['pointer']
                removable = windows and all(old[c['component']['fileID']].get('MonoBehaviour', {}).get('m_Script') == bloom for c in old_pairs)
                if len(aligned) != len(source_components) or (old_pairs and not removable):
                    native_types = [pair.component.deref().read(check_read=False).m_Script.read().m_ClassName
                        if pair.component.deref().type.name == 'MonoBehaviour' else pair.component.deref().type.name for pair in source_components]
                    old_guids = {r['pointer']['guid']: label for label, r in history['script_bindings'].items()}
                    old_types = []
                    for component in b['m_Component']:
                        value = old[component['component']['fileID']]
                        kind, = value
                        old_types.append(old_guids.get(value[kind].get('m_Script', {}).get('guid'), kind))
                    raise PendingLayout(dict(node=go.read().m_Name, installed_types=old_types, current_types=native_types,
                        export_count=len(a['m_Component']), current_count=len(source_components)))
                for component in old_pairs:
                    removed_objects.append(dict(id=component['component']['fileID'], node=go.read().m_Name, type='UIBloomGroup',
                        reason='Current native GameObject component list no longer includes the historical bloom component'))
                for pair, ca, cb in zip(source_components, a['m_Component'], aligned):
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
                        script_types[oid] = full
                    adapted = SOUND_FIELDS.get(script_types.get(oid), set())
                    def defer_sound(value):
                        if isinstance(value, dict):
                            if {'fileID', 'guid', 'type'} <= value.keys():
                                deferred_sound_references.add((value['fileID'], value['guid'], value['type']))
                            for child in value.values(): defer_sound(child)
                        elif isinstance(value, list):
                            for child in value: defer_sound(child)
                    for field in adapted:
                        if field in body: defer_sound(body[field])
                    external({key: value for key, value in fields.items() if key not in adapted}, body, obj)
                    objects.append(dict(source=apk.provenance(obj), sha256=sha(obj.get_raw_data()), current_id=cid, installed_id=oid))
                ct = next(iter(current[a['m_Component'][0]['component']['fileID']].values()))
                ot = next(iter(old[b['m_Component'][0]['component']['fileID']].values()))
                children = source_components[0].component.read().m_Children
                assert len(ct['m_Children']) == len(ot['m_Children']) == len(children)
                for child, ca, cb in zip(children, ct['m_Children'], ot['m_Children']):
                    cg = next(iter(current[ca['fileID']].values()))['m_GameObject']['fileID']
                    og = next(iter(old[cb['fileID']].values()))['m_GameObject']['fileID']
                    visit(child.read().m_GameObject.deref(), cg, og)

            visit(root, root_id(current), root_id(old))
            assert set(mapping) == set(current)
            assert set(mapping.values()) | {r['id'] for r in removed_objects} == set(old)

            def remap_reference(match):
                file_id, guid, kind = match.groups()
                key = (int(file_id), guid.decode(), int(kind))
                if guid.startswith(b'0000000000000000'): return match[0]
                if key in deferred_sound_references and key not in references: return match[0]
                target = references[key]
                return ('{fileID: ' + str(target['fileID']) + ', guid: ' + target['guid'] + ', type: ' + str(target['type']) + '}').encode()

            payload = re.sub(rb'\{fileID: (-?\d+), guid: ([a-f0-9]{32}), type: (\d+)\}', remap_reference, raw)
            payload = re.sub(rb'(?m)^(--- !u!\d+ &)(-?\d+)', lambda m: m[1] + str(mapping[int(m[2])]).encode(), payload)
            payload = re.sub(rb'\{fileID: (-?\d+)\}', lambda m: b'{fileID: ' + str(mapping[int(m[1])] if int(m[1]) else 0).encode() + b'}', payload)
            after = documents(payload.decode('utf-8-sig'))
            restored_empty_fields = []
            recovered_fields = []
            retained_runtime_fields = []
            prefab_references = []

            def bind_prefab_reference(obj):
                if obj.type.name not in ('GameObject', 'MonoBehaviour'): return None
                go = obj if obj.type.name == 'GameObject' else obj.read(check_read=False).m_GameObject.deref()
                if go is None or go.read().m_Name not in originals: return None
                target_name = go.read().m_Name
                original = originals[target_name]
                relative = original['nativeSource'].split('/ExportedProject/Assets/', 1)[1]
                root = apk.asset(original['originalSource']['bundle'], '/' + relative)
                if identity(root) != identity(go): return None
                target_path = DEST + target_name + '.prefab'
                target_docs = documents(read(target_path).decode('utf-8-sig'))
                root_id, = [key for key, value in target_docs.items()
                    if value.get('GameObject', {}).get('m_Name') == target_name]
                file_id = root_id
                if obj.type.name == 'MonoBehaviour':
                    mono = obj.read(check_read=False).m_Script.read()
                    label = '.'.join(filter(None, (mono.m_Namespace, mono.m_ClassName)))
                    expected = history['script_bindings'][label]['pointer']
                    file_id, = [key for key, value in target_docs.items() if value.get('MonoBehaviour', {}).get('m_Script') == expected
                        and value['MonoBehaviour']['m_GameObject']['fileID'] == root_id]
                meta = read(target_path + '.meta')
                guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
                target = dict(fileID=file_id, guid=guid, type=3)
                prefab_references.append(dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                    current_root=apk.provenance(root), path=target_path, pointer=target,
                    reason='Current serialized reference targets the existing sibling prefab or its root component'))
                return target

            def convert_native(value, owner):
                if isinstance(value, dict) and set(value) == {'m_FileID', 'm_PathID'}:
                    if not value['m_PathID']: return dict(fileID=0)
                    obj = pointer(value, owner)
                    if identity(obj) in source_ids: return dict(fileID=source_ids[identity(obj)])
                    if identity(obj) not in source_references:
                        target = bind_prefab_reference(obj)
                        if target: source_references[identity(obj)] = target
                    assert identity(obj) in source_references, ('Resolve current-field external object', name, identity(obj))
                    return source_references[identity(obj)]
                if isinstance(value, dict):
                    if set(value) == {'class', 'ns', 'asm'}:
                        assert value == dict(**{'class': 'StateGameObjectConfig', 'ns': '', 'asm': 'Framework'}), value
                        managed_type_mappings.add(('Framework.StateGameObjectConfig', 'Zjcs.Official.WorldUI.WorldStateGameObjectConfig'))
                        return dict(**{'class': 'WorldStateGameObjectConfig', 'ns': 'Zjcs.Official.WorldUI', 'asm': 'Zjcs.Official.WorldUI'})
                    return {k: convert_native(v, owner) for k, v in value.items()}
                if isinstance(value, list): return [convert_native(v, owner) for v in value]
                return int(value) if isinstance(value, bool) else value

            def bind_sound(value, owner, previous, oid, field):
                assert set(value) == {'idInternal', 'valueGuidInternal', 'WwiseObjectReference'}
                assert value['idInternal'] == 0 and not value['valueGuidInternal']
                pointer_value = value['WwiseObjectReference']
                if not pointer_value['m_PathID']:
                    assert previous == dict(fileID=0)
                    return previous
                event = pointer(pointer_value, owner)
                fields = schemas.read(event)
                historical, = [row for row in history['audio'].values() if row['event']['guid'] == fields['guid']]
                assert sha(event.get_raw_data()) == historical['original_sha256']
                assert previous == historical['pointer']
                row = audio_outputs[previous['guid']]
                assert sha(read(row['path'])) == row['sha256']
                metadata = read(row['path'] + '.meta')
                assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', metadata)[1].decode() == previous['guid']
                sound_adaptations.append(dict(id=oid, field=field, native_event=value,
                    source=apk.provenance(event), object_sha256=sha(event.get_raw_data()), fields=fields,
                    current_audio=dict(path=row['path'], sha256=row['sha256']), pointer=previous,
                    reason='Keep the established verified Wwise Event-to-AudioClip port; current event metadata and current decoded audio are authenticated'))
                return previous

            for oid, (kind, fields) in native_fields_by_id.items():
                missing = fields.keys() - after[oid][kind].keys()
                if missing:
                    if kind == 'MonoBehaviour':
                        recovered_fields.append(dict(id=oid, fields=sorted(missing)))
                    else:
                        owner = owners[oid]
                        origin = apk.provenance(owner)
                        previous = historical_objects.get((origin['bundle'], origin['path_id']))
                        unbaked = dict(m_LightmapIndex=65535, m_LightmapIndexDynamic=65535,
                            m_LightmapTilingOffset=dict(x=1.0, y=1.0, z=0.0, w=0.0),
                            m_LightmapTilingOffsetDynamic=dict(x=1.0, y=1.0, z=0.0, w=0.0))
                        if 'm_EnlightenVertexStream' in missing: unbaked['m_EnlightenVertexStream'] = dict(m_FileID=0, m_PathID=0)
                        editor_defaults = kind in ('ParticleSystemRenderer', 'MeshRenderer') and missing == set(unbaked) and all(fields[key] == value for key, value in unbaked.items())
                        assert editor_defaults or (previous and sha(owner.get_raw_data()) == previous['original_sha256']), (name, oid, missing, {key: fields[key] for key in missing})
                        retained_runtime_fields.append(dict(id=oid, fields=sorted(missing), native_sha256=sha(owner.get_raw_data()),
                            native_values={key: fields[key] for key in missing},
                            reason='Native renderer has no baked lightmap and identity UV transforms; retain the established editor prefab representation' if editor_defaults else
                                'Complete native component bytes equal the historical source; retain its established editor YAML representation of runtime-only fields'))
                if kind == 'MonoBehaviour':
                    for key, value in fields.items():
                        if key in SOUND_FIELDS.get(script_types.get(oid), set()):
                            after[oid][kind][key] = bind_sound(value, owners[oid], old[oid][kind][key], oid, key)
                        elif key != 'm_Script': after[oid][kind][key] = convert_native(value, owners[oid])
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
                layout_empty_values_from_native_fields=restored_empty_fields, recovered_original_fields=recovered_fields,
                unchanged_native_runtime_fields=retained_runtime_fields,
                prefab_reference_bindings=prefab_references,
                sound_adaptations=sound_adaptations,
                removed_objects=removed_objects, managed_type_mappings=[dict(native=a, installed=b) for a, b in sorted(managed_type_mappings)])
            (pending if changed_format else outputs).append(record)
            print('Staged existing icon:', name, 'same format:', not changed_format, flush=True)
        for name in names:
            try:
                prepare_icon(name)
            except PendingDependency as error:
                pending.append(dict(path=DEST + name + '.prefab', dependency=error.args[0]))
                print('Existing icon requires dependency binding:', name, error.args[0], flush=True)
            except PendingLayout as error:
                pending.append(dict(path=DEST + name + '.prefab', format_change=True, layout=error.args[0]))
                print('Existing prefab requires layout adaptation:', name, error.args[0], flush=True)
    for path, raw in list(required_assets.items()):
        if path.endswith('.meta'): continue
        parent = (ROOT / path).parent
        while parent != ROOT / DEST.rstrip('/'):
            meta_path = parent.relative_to(ROOT).as_posix() + '.meta'
            if not (ROOT / meta_path).exists():
                guid = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-home-repair-required-folder:' + meta_path).hex
                required_assets[meta_path] = ('fileFormatVersion: 2\nguid: ' + guid + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode()
            parent = parent.parent
    for path, raw in required_assets.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    required_outputs = [dict(path=path, sha256=sha(raw), previous_sha256=None) for path, raw in required_assets.items()]
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs, windows=windows,
        required_outputs=required_outputs, required_sources=required_records,
        pending=pending, schemas=schemas.records, generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        operation='Replace existing native furniture prefabs using authenticated current fields and hierarchy. Preserve matching installed object IDs, resource GUIDs, runtime script bindings and current dependencies. Window mode removes only bloom components absent from the current native component lists; changed layouts remain staged until actual validation. Add only missing dependencies directly reached by these existing windows. Same-format roots require no runtime validation. No unused furniture or dependency conversion.')
    plan_name = 'home-repair-window-plan.json' if windows else 'home-furniture-icon-plan.json'
    (work / plan_name).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Staged existing furniture icons:', len(outputs), 'same format;', len(pending), 'changed format.', flush=True)


def install(work, windows=False):
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').exists()
    receipt = WINDOW_RECEIPT if windows else RECEIPT
    assert not (ROOT / receipt).exists()
    proof = json.loads((work / ('home-repair-window-plan.json' if windows else 'home-furniture-icon-plan.json')).read_bytes())
    assert proof.get('windows', False) == windows
    source = OfficialSource()
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    assert proof['generator']['sha256'] == sha(Path(__file__).read_bytes())
    assert not proof['pending'] and len(proof['outputs']) == (3 if windows else 13)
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
    (ROOT / receipt).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Replaced existing same-format furniture icon prefabs:', len(writes), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', required=True, type=Path)
    p.add_argument('--install', action='store_true')
    p.add_argument('--windows', action='store_true')
    args = p.parse_args()
    (install if args.install else stage)(args.work.resolve(), args.windows)
