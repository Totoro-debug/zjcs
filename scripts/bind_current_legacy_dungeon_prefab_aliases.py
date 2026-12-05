"""Authenticate three unchanged dungeon prefabs after resolving current dependency aliases."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess

from UnityPy.classes.PPtr import PPtr
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from home_native_cache_verification import code_receipt_matches
from official_source import ROOT, OfficialSource
from prepare_current_partner_native import documents
from refresh_current_existing_sprites import pointer as json_pointer
from refresh_current_home_tip_source_objects import sha, encode
from stage_current_npc_skeleton_data import schema_inputs

HISTORY = 'assets/reference/dungeon-ui/884_156692/source-manifest.json'
RECEIPT = 'assets/reference/dungeon-ui/current-legacy-prefab-aliases-source-manifest.json'
NAMES = ('Prefabs/UI/Common/Dropdown/DropdownItem.prefab', 'Prefabs/UI/Item/UseResultIcon.prefab',
         'Prefabs/UI/Status/StatusUI.prefab')
ALIASES = (
    ('TextMesh Pro/Assets/Fonts & Materials/FZY4K SDF Material_2.mat',
     'assets/reference/current-dungeon-dynamic-font-material-source-manifest.json', '/outputs/0'),
    ('TextMesh Pro/Assets/Fonts & Materials/FZY4K SDF - dynamic_0.asset',
     'assets/reference/dungeon-ui/current-legacy-fzy-font-source-manifest.json', '/outputs/0'),
    ('Wwise/ScriptableObjects/Event/ED37F1E2-92F1-446F-B68B-92DB8BAEF7A3_0.asset',
     'assets/reference/current-wwise-reference-assets-source-manifest.json', '/outputs/137'),
    ('Image/UI/Common/Common_Atlas/C_none_0.asset',
     'assets/reference/current-changed-sprite-containers-source-manifest.json', '/sprites/11'),
)


def guid(raw):
    return re.search(rb'(?m)^guid: ([0-9a-f]{32})', raw)[1].decode()


def bind(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    os.utime(work, None)
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, mapping, extra, checked = {}, {}, {}, []

    def read(path):
        assert path not in dirty, ('Concurrent prefab/source edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    cache = source.prepared_path / 'native-conversion'
    checkpoint_path = (cache / 'native-export-source-manifest.json').relative_to(ROOT).as_posix()
    checkpoint = json.loads(read(checkpoint_path))
    inventory_path = (cache / 'source-manifest.json').relative_to(ROOT).as_posix()
    inventory_raw = read(inventory_path)
    inventory = json.loads(inventory_raw)
    assert checkpoint['manifest'] == inventory['manifest'] == source.version
    assert inventory['apk_sha256'] == source.apk_sha256
    assert checkpoint['input_manifest_sha256'] == sha(inventory_raw)
    assert code_receipt_matches(source.prepared_path / 'code-manifest.json', checkpoint['code_manifest_sha256'], source.version)
    exports = {r['path']: r['sha256'] for r in checkpoint['outputs']}

    def exported(relative):
        name = 'ExportedProject/Assets/' + relative
        path = (cache / 'native-export' / name).relative_to(ROOT).as_posix()
        raw = read(path)
        assert sha(raw) == exports[name], ('Current export changed', name)
        return raw

    historical = json.loads(read(HISTORY))
    for row in historical['outputs']:
        local_meta = row['path'] + '.meta'
        native_name = 'ExportedProject/Assets/' + row['source'] + '.meta'
        if local_meta in dirty or not (ROOT / local_meta).exists() or native_name not in exports:
            continue
        local = read(local_meta)
        current = exported(row['source'] + '.meta')
        mapping.setdefault(guid(current), {})[guid(local)] = dict(local_meta=local_meta,
            current_meta=(cache / 'native-export' / native_name).relative_to(ROOT).as_posix())
    for relative, receipt_name, pointer in ALIASES:
        path = 'unity/Assets/Official/Dungeons/884/' + relative
        raw, meta = read(path), read(path + '.meta')
        receipt = json.loads(read(receipt_name))
        assert receipt['manifest'] == source.version and receipt['apk_sha256'] == source.apk_sha256
        record = json_pointer(receipt, pointer)
        assert record['path'] == path and record['sha256'] == sha(raw) and record['meta_sha256'] == sha(meta)
        current_meta = exported(relative + '.meta')
        native_sources = record.get('sources', [record])
        identities = []
        for native in native_sources:
            origin = native['source']
            identities.append(dict(source=origin, object_sha256=native.get('object_sha256', native.get('original_sha256'))))
        key = guid(current_meta)
        extra[key] = dict(path=path, local_guid=guid(meta), receipt=receipt_name, pointer=pointer, native=identities)
        mapping.setdefault(key, {})[guid(meta)] = dict(local_meta=path + '.meta',
            current_meta=(cache / 'native-export/ExportedProject/Assets' / (relative + '.meta')).relative_to(ROOT).as_posix())
    schemas = CurrentSchemas()
    for item in schema_inputs(source):
        assert sha(read(item['path'])) == item['sha256']
    outputs, evidence, mappings_used = [], [], {}
    catalog = {r['path']: r for package in inventory['catalogs'].values()
               for r in package.get('merged', package.get('current', []))}
    with CurrentNativeApk(cache, source.version) as apk:
        assert apk.native_union_identity['path'] == inventory_path
        assert apk.native_union_identity['sha256'] == sha(inventory_raw)
        for relative in NAMES:
            path = 'unity/Assets/Official/Dungeons/884_156692/' + relative
            raw, meta = read(path), read(path + '.meta')
            current = exported(relative)
            old = documents(raw.decode('utf-8-sig').replace('\r\n', '\n'))
            current_docs = documents(current.decode('utf-8-sig').replace('\r\n', '\n'))
            assert set(old) == set(current_docs), 'Changed object graph needs separate migration'
            used = {}

            def remap(value, previous):
                if isinstance(value, dict):
                    if value.get('guid') in mapping and 'fileID' in value:
                        key = value['guid']
                        candidates = mapping[key]
                        local = previous.get('guid') if isinstance(previous, dict) else None
                        if local not in candidates:
                            assert len(candidates) == 1, ('Ambiguous current dependency', relative, key)
                            local = next(iter(candidates))
                        used[key] = dict(local_guid=local, **candidates[local])
                        return dict(value, guid=local)
                    return {key: remap(child, previous.get(key) if isinstance(previous, dict) else None) for key, child in value.items()}
                if isinstance(value, list):
                    return [remap(child, previous[i] if isinstance(previous, list) and i < len(previous) else None) for i, child in enumerate(value)]
                return value

            mapped = {oid: remap(doc, old[oid]) for oid, doc in current_docs.items()}
            assert mapped == old, ('Current prefab has non-alias differences', relative)
            original_path = 'Assets/' + relative
            location = catalog[original_path]
            root = apk.asset(location['bundle'], original_path)
            roots = [oid for oid, d in current_docs.items() if 'GameObject' in d
                     and current_docs[d['GameObject']['m_Component'][0]['component']['fileID']]['RectTransform']['m_Father']['fileID'] == 0]
            root_id, = roots

            def references(value, exported_value, owner, field=()):
                if isinstance(value, dict):
                    if value.keys() == {'m_FileID', 'm_PathID'}:
                        if not value['m_PathID'] or not isinstance(exported_value, dict) or exported_value.get('guid') not in extra:
                            return
                        obj = PPtr(**value, assetsfile=owner.assets_file).deref()
                        fact = extra[exported_value['guid']]
                        origin = apk.provenance(obj)
                        candidates = [r for r in fact['native'] if r['source']['bundle'] == origin['bundle']
                                      and str(r['source']['path_id']) == str(obj.path_id)
                                      and r['object_sha256'] == sha(obj.get_raw_data())]
                        assert candidates, ('Installed alias is a different native dependency', relative, field, fact['path'])
                        evidence.append(dict(prefab=path, field='/'.join(field), native=origin,
                                             object_sha256=sha(obj.get_raw_data()), installed_alias=fact))
                        return
                    for key, child in value.items():
                        if isinstance(exported_value, dict) and key in exported_value:
                            references(child, exported_value[key], owner, field + (key,))
                elif isinstance(value, list) and isinstance(exported_value, list):
                    assert len(value) == len(exported_value), ('Alias traversal container differs', field)
                    for i, (a, b) in enumerate(zip(value, exported_value)):
                        references(a, b, owner, field + (str(i),))

            def visit(go_obj, oid):
                go = go_obj.read()
                target = current_docs[oid]['GameObject']
                assert go.m_Name == target['m_Name'] and len(go.m_Component) == len(target['m_Component'])
                children = None
                for source_component, local_component in zip(go.m_Component, target['m_Component']):
                    obj = source_component.component.deref()
                    document = current_docs[local_component['component']['fileID']]
                    kind, = document
                    assert kind == obj.type.name
                    if kind in ('Transform', 'RectTransform'):
                        children = obj.read().m_Children, document[kind]['m_Children']
                    if kind == 'MonoBehaviour' and any(key in json.dumps(document[kind]) for key in extra):
                        references(schemas.read(obj), document[kind], obj, (str(local_component['component']['fileID']),))
                assert children is not None and len(children[0]) == len(children[1])
                for child, child_id in zip(*children):
                    local_transform = current_docs[child_id['fileID']]['RectTransform']
                    visit(child.read().m_GameObject.deref(), local_transform['m_GameObject']['fileID'])

            before = len(evidence)
            visit(root, root_id)
            assert len(evidence) - before == len([key for key in used if key in extra]), 'Some dependency aliases were not authenticated'
            mappings_used.update(used)
            outputs.append(dict(path=path, sha256=sha(raw), previous_sha256=sha(raw), meta_sha256=sha(meta),
                                source=apk.provenance(root), original_path=original_path, object_sha256=sha(root.get_raw_data()),
                                current_export_sha256=sha(current), reference_mappings=sorted(used), format_change=False))
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                 'scripts/home_native_cache_verification.py', 'scripts/prepare_current_partner_native.py',
                 'scripts/refresh_current_existing_sprites.py'):
        read(path)
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
                  reference_mappings=mappings_used, source_proofs=dict(alias_native_objects=evidence), schemas=schemas.records,
                  operation='Authenticate only the three existing legacy dungeon prefabs. Every typed YAML field, local object ID and hierarchy equals the current authenticated export after dependency GUID alias mapping. Resolve the four additional aliases through actual current prefab native PPtrs and their existing complete current installed-payload receipts. Retain all identical prefab bytes and metadata; do not convert unused resources or perform same-format runtime validation.')
    (ROOT / RECEIPT).write_bytes(encode(result))
    print('Authenticated unchanged current dungeon prefabs:', len(outputs), 'additional native alias bindings:', len(evidence), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    bind(args.work.resolve())
