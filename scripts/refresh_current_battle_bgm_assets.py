"""Replace only installed music nodes/configs from the selected current native input."""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import subprocess

import yaml
from UnityPy.classes.PPtr import PPtr

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from official_tables import Constructors
from prepare_current_partner_native import documents
from prepare_partner_card_native import Dumper as NativeDumper
from refresh_current_weapon_meshes import same_native_fields
from replace_current_native_images import serialization_format


HISTORY = 'assets/reference/battle-animation/bgm-scene-source-manifest.json'
REFERENCES = 'assets/reference/current-wwise-reference-assets-source-manifest.json'
BASE = 'unity/Assets/Official/Combat/NativeSound/Resources/Combat/Wwise/Bgm/'
RECEIPT = 'assets/reference/battle-animation/current-bgm-scene-assets-source-manifest.json'


class Dumper(NativeDumper):
    pass


Dumper.add_representer(type(None), lambda dumper, value: dumper.represent_scalar('tag:yaml.org,2002:null', ''))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def stage(work):
    source = OfficialSource()
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, pending, bank = {}, [], [], {}
    schemas = CurrentSchemas()

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw), ('Input changed', path)
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    previous = {r['path']: r for r in history['outputs']}
    reference_document = json.loads(read(REFERENCES))
    assert reference_document['manifest'] == source.version

    def installed(path, digest, meta_digest=None):
        raw, meta = read(path), read(path + '.meta')
        assert sha(raw) == digest
        if meta_digest:
            assert sha(meta) == meta_digest
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
        header, = re.findall(rb'(?m)^--- !u!114 &(-?\d+)', raw)
        return dict(fileID=int(header), guid=guid, type=2)

    for index, row in enumerate(reference_document['outputs']):
        if row['path'].startswith(BASE + 'References/'):
            key = row['cab'].lower(), str(row['source']['path_id'])
            bank[key] = dict(row, receipt=REFERENCES, record_pointer='/outputs/' + str(index))

    catalog_path = BASE + 'catalog.json'
    old_catalog_raw = read(catalog_path)
    old_catalog = json.loads(old_catalog_raw)
    assert sha(old_catalog_raw) == previous[catalog_path]['sha256']
    asset_rows = read_asset_manifest(source.manifest_bytes('DefaultPackage'))
    addresses = {r['path'].lower(): r for r in asset_rows}

    def save(path, docs, old, native_objects, references, extra=None):
        headers = dict((int(pid), int(kind)) for kind, pid in re.findall(rb'(?m)^--- !u!(\d+) &(-?\d+)', old))
        assert headers.keys() == docs.keys()
        payload = b'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n'
        for local_id, value in docs.items():
            body = yaml.dump(value, Dumper=Dumper, allow_unicode=True, sort_keys=False, width=1000000)
            payload += f'--- !u!{headers[local_id]} &{local_id}\n'.encode() + body.encode()
        if b'\r\n' in old:
            payload = payload.replace(b'\n', b'\r\n')
        restored = documents(payload.decode().replace('\r\n', '\n'))
        same_native_fields(docs, restored)
        same_native_fields(restored, docs)
        # Class, local identity and every object's field/container layout stay fixed.
        old_docs = documents(old.decode().replace('\r\n', '\n'))
        for local_id in docs:
            def single(value):
                return (f'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!{headers[local_id]} &{local_id}\n'
                    + yaml.dump(value, Dumper=Dumper, allow_unicode=True, sort_keys=False)).encode()
            assert serialization_format(single(old_docs[local_id])) == serialization_format(single(docs[local_id])), path
        try:
            same_native_fields(docs, old_docs)
            same_native_fields(old_docs, docs)
            payload = old
        except AssertionError:
            pass
        out = work / 'bgm-staged' / path
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(payload)
        meta = read(path + '.meta')
        outputs.append(dict(path=path, previous_sha256=sha(old), sha256=sha(payload), meta_sha256=sha(meta),
            historical=dict(receipt=HISTORY, output=previous[path]), objects=native_objects, references=references,
            format='Existing Unity classes, fields, container shapes, file IDs, script/GUID bindings and extraction boundary retained',
            **(extra or {})))
        inputs.pop(path)

    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        def project(value, prior, owner, local_ids, references, field):
            if isinstance(value, dict):
                if value.keys() == {'m_FileID', 'm_PathID'}:
                    if not value['m_PathID']:
                        return dict(fileID=0)
                    if not value['m_FileID'] and value['m_PathID'] in local_ids:
                        return dict(fileID=local_ids[value['m_PathID']])
                    target = PPtr(**value, assetsfile=owner.assets_file).deref()
                    key = target.assets_file.name.lower(), str(target.path_id)
                    entry = bank[key]
                    pointer = installed(entry['path'], entry['sha256'], entry.get('meta_sha256'))
                    assert pointer == prior, ('Current music dependency changes local binding', field, prior, pointer)
                    assert apk.provenance(target) == entry['source']
                    assert sha(target.get_raw_data()) == entry['object_sha256']
                    references.append(dict(field=field, pointer=pointer, path=entry['path'], source=entry['source'],
                        receipt=entry.get('receipt'), record_pointer=entry.get('record_pointer')))
                    return pointer
                assert isinstance(prior, dict) and value.keys() == prior.keys(), ('Native field layout changed', field)
                return {k: project(v, prior[k], owner, local_ids, references, field + '/' + k) for k, v in value.items()}
            if isinstance(value, (list, tuple)):
                if field.rsplit('/', 1)[-1] in ('valueGuidInternal', 'groupGuidInternal'):
                    assert not value and prior is None, ('Inline Wwise GUID representation needs migration', field)
                    return None
                return [project(v, prior[i] if isinstance(prior, list) and i < len(prior) else None,
                    owner, local_ids, references, field + '/' + str(i)) for i, v in enumerate(value)]
            if value == '' and prior is None:
                return None
            return int(value) if isinstance(value, bool) else value

        def mono(obj, old, local_ids, references, kind):
            native = schemas.read(obj)
            assert set(native) | {'m_ObjectHideFlags', 'm_CorrespondingSourceObject', 'm_PrefabInstance',
                'm_PrefabAsset', 'm_EditorHideFlags', 'm_EditorClassIdentifier'} == set(old)
            result = deepcopy(old)
            for name, value in native.items():
                if name == 'm_Script':
                    script = PPtr(**value, assetsfile=obj.assets_file).deref().read()
                    assert script.m_ClassName == kind
                    path = 'unity/Assets/Game/Runtime/Official/BattleBgm/' + kind + '.cs'
                    script_raw, meta = read(path), read(path + '.meta')
                    guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
                    assert old[name] == dict(fileID=11500000, guid=guid, type=3)
                    for key in native.keys() - {'m_GameObject', 'm_Enabled', 'm_Script', 'm_Name'}:
                        assert re.search(rb'\b' + key.encode() + rb'\b', script_raw), (kind, key)
                    continue
                result[name] = project(value, old[name], obj, local_ids, references, kind + '/' + name)
            return result, native

        # Keep exactly the three already installed configuration assets.
        for config in old_catalog['configs']:
            path = BASE + 'Configs/' + Path(config['location']).name
            row = addresses[config['location'].lower()]
            obj = apk.asset(row['bundle'], row['path'])
            raw = read(path)
            assert sha(raw) == previous[path]['sha256']
            docs = documents(raw.decode().replace('\r\n', '\n'))
            local_id, = docs
            references = []
            result, native = mono(obj, docs[local_id]['MonoBehaviour'], {}, references, 'GameBgmConfig')
            docs[local_id]['MonoBehaviour'] = result
            source_row = dict(source=apk.provenance(obj), cab=obj.assets_file.name,
                path_id=str(obj.path_id), type='GameBgmConfig', object_sha256=sha(obj.get_raw_data()), fields=native)
            save(path, docs, raw, [source_row], references, dict(source=source_row['source'],
                cab=obj.assets_file.name, object_sha256=source_row['object_sha256']))
            output = outputs[-1]
            bank[(obj.assets_file.name.lower(), str(obj.path_id))] = dict(path=path, sha256=output['previous_sha256'],
                meta_sha256=output['meta_sha256'], source=source_row['source'], object_sha256=source_row['object_sha256'],
                receipt=RECEIPT, record_pointer='/outputs/' + str(len(outputs) - 1))

        for index, scene in enumerate(history['scenes']):
            path = 'unity/Assets/Official/Combat/NativeSound/Resources/' + scene['resource'] + '.prefab'
            if path in dirty or path + '.meta' in dirty:
                pending.append(dict(path=path, reason='Concurrent asset edit'))
                continue
            original_path = 'Assets/' + scene['source']['path'].split('/ExportedProject/Assets/')[1]
            row = addresses.get(original_path.lower())
            if row is None:
                pending.append(dict(path=path, reason='Current scene address needs module migration'))
                continue
            root = apk.asset(row['bundle'], row['path'])
            found, todo = [], [root]
            while todo:
                go = todo.pop()
                for pair in go.read().m_Component:
                    obj = pair.component.deref()
                    if obj.type.name == 'Transform':
                        todo.extend(p.read().m_GameObject.deref() for p in obj.read().m_Children)
                    elif obj.type.name == 'MonoBehaviour' and obj.read(check_read=False).m_Script.read().m_ClassName == 'GameBgm':
                        found.append(obj)
            obj, = found
            go = obj.read(check_read=False).m_GameObject.deref()
            transform = go.read().m_Component[0].component.deref()
            assert len(go.read().m_Component) == 2 and not transform.read().m_Children
            raw = read(path)
            assert sha(raw) == previous[path]['sha256']
            docs = documents(raw.decode().replace('\r\n', '\n'))
            old_ids = {next(iter(v)): k for k, v in docs.items()}
            assert set(old_ids) == {'GameObject', 'Transform', 'MonoBehaviour'}
            local_ids = {go.path_id: old_ids['GameObject'], transform.path_id: old_ids['Transform'], obj.path_id: old_ids['MonoBehaviour']}
            references, objects = [], []
            for current, kind in ((go, 'GameObject'), (transform, 'Transform'), (obj, 'MonoBehaviour')):
                body = docs[old_ids[kind]][kind]
                if kind == 'MonoBehaviour':
                    body, native = mono(current, body, local_ids, references, 'GameBgm')
                else:
                    native = current.read_typetree(check_read=True)
                    body = deepcopy(body)
                    for name, value in native.items():
                        if name == 'm_Tag':
                            assert value == 0 and body['m_TagString'] == 'Untagged'
                        elif name == 'm_Father':
                            assert body[name] == dict(fileID=0)
                        else:
                            assert name in body, ('Native scene-node field added', kind, name)
                            body[name] = project(value, body[name], current, local_ids, references, kind + '/' + name)
                docs[old_ids[kind]][kind] = body
                objects.append(dict(source=apk.provenance(current), cab=current.assets_file.name, type=kind,
                    object_sha256=sha(current.get_raw_data()), file_id=old_ids[kind], fields=native))
            save(path, docs, raw, objects, references, dict(original_path=original_path,
                source=apk.provenance(go), extraction='Existing BgmSwitch child only; retain its original local identity and detach its source scene parent'))
            if (index + 1) % 25 == 0:
                print('Staged current existing music scenes:', index + 1, '/', len(history['scenes']), flush=True)

        constructors = Constructors(source.prepared_path / 'official-code')
        catalog = deepcopy(old_catalog)
        catalog['manifest'] = source.version
        tables, table_sources = {}, []
        for name, schema in (('stage_override_bgm', 'TbStageOverrideBgmInfo'), ('fight_theme', 'TbFightThemeInfo')):
            obj = apk.asset('config_luban', 'Assets/Config/Luban/' + name + '.g.bytes')
            payload = obj.read().m_Script.encode('utf-8', 'surrogateescape')
            rows = constructors.table(payload, schema)
            key = 'StageId' if name == 'stage_override_bgm' else 'FightThemeId'
            tables[name] = [dict(id=r[key], group=r['RtpcName'], value=r['RtpcValue'], config=r['BgmConfigPath']) for r in rows]
            if name == 'fight_theme':
                catalog['theme_selection'] = [{k: r[k] for k in ('FightThemeId', 'ConditionId', 'StageTypes', 'TriggerPercent', 'UIPrefabPath')} for r in rows]
            table_sources.append(dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), payload_sha256=sha(payload)))
        required = {r['ConditionId'] for r in catalog['theme_selection']}
        obj = apk.asset('config_luban', 'Assets/Config/Luban/conditions.g.bytes')
        payload = obj.read().m_Script.encode('utf-8', 'surrogateescape')
        conditions = []
        for row in constructors.table(payload, 'TbConditionInfo'):
            if row['ClassId'] in required:
                condition = row['Condition']
                assert condition['_type'] == 'DomainTypeCondition'
                conditions.append(dict(ClassId=row['ClassId'], Condition={k: condition[k] for k in ('DomainType', 'Not')}))
        assert {r['ClassId'] for r in conditions} == required
        table_sources.append(dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), payload_sha256=sha(payload)))
        catalog.update(tables, theme_conditions=conditions)
        installed_configs = {r['location'] for r in catalog['configs']}
        assert all(not r['config'] or r['config'] in installed_configs for table in tables.values() for r in table)
        # Scene selection and config selection are preserved. Only official values and source version change.
        assert set(catalog) == set(old_catalog)
        payload = encode(catalog)
        out = work / 'bgm-staged' / catalog_path
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(payload)
        outputs.append(dict(path=catalog_path, previous_sha256=sha(old_catalog_raw), sha256=sha(payload),
            meta_sha256=sha(read(catalog_path + '.meta')), sources=table_sources,
            historical=dict(receipt=HISTORY, output=previous[catalog_path]), format='Existing JSON field schema and selected resource paths retained'))
        inputs.pop(catalog_path)
        for name in constructors.sources:
            read((constructors.source_root / (name + '.cs')).relative_to(ROOT).as_posix())
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for name in ('scripts/refresh_current_battle_bgm_assets.py', 'scripts/current_component_schemas.py',
                 'scripts/current_native_apk.py', 'scripts/official_apk.py', 'scripts/official_manifest.py',
                 'scripts/official_tables.py', 'scripts/prepare_current_partner_native.py', 'scripts/prepare_partner_card_native.py',
                 'scripts/prepare_unity_map13_native_sprite_yaml.py', 'scripts/replace_current_native_images.py',
                 'scripts/refresh_current_weapon_meshes.py'):
        read(name)
    for name in ('code-manifest.json', 'official-code/global-metadata.dat'):
        read((source.prepared_path / name).relative_to(ROOT).as_posix())
    managed = source.prepared_path / 'native-conversion/changed-inputs/Managed'
    if not managed.is_dir():
        managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for path in managed.glob('*.dll'):
        read(path.relative_to(ROOT).as_posix())
    for row in outputs:
        inputs.pop(row['path'], None)
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=outputs, pending=pending, schemas=schemas.records,
        operation='Replace only installed GameBgm music nodes, existing event configs and their catalog. Read complete current native fields and actual Wwise targets; reuse authenticated installed current reference assets. Preserve local object IDs, GUIDs, script bindings, serialized layouts, detached music-child boundary and selected scene/config paths. Current tables use current constructors and metadata. Same formats: no runtime validation and no unrelated scene, config or media conversion.')
    (work / 'current-bgm-assets-plan.json').write_bytes(encode(proof))
    print('Staged current music assets:', len(outputs), 'changed:', sum(r['sha256'] != r['previous_sha256'] for r in outputs), 'pending:', len(pending), flush=True)


def install(work):
    proof = json.loads((work / 'current-bgm-assets-plan.json').read_bytes())
    source = OfficialSource()
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    assert not (ROOT / RECEIPT).exists()
    for path, digest in proof['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in proof['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256'], row['path']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256'], row['path']
        assert sha((work / 'bgm-staged' / row['path']).read_bytes()) == row['sha256'], row['path']
    for row in proof['outputs']:
        if row['sha256'] != row['previous_sha256']:
            target = ROOT / row['path']
            temporary = target.with_name(target.name + '.current.tmp')
            temporary.write_bytes((work / 'bgm-staged' / row['path']).read_bytes())
            temporary.replace(target)
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Installed current music assets:', len(proof['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else stage)(args.work.resolve())
