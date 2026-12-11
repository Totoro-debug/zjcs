"""Reinstall only the six existing profession tip graph assets."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re

import yaml

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from install_current_map13_flag_data import clean_yaml
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from install_current_weapon_prefabs import schemas
from official_source import OfficialSource
from prepare_current_partner_native import documents, pointer
from refresh_current_battle_bgm_assets import Dumper
from refresh_current_weapon_meshes import same_native_fields


RECEIPT = 'assets/reference/profession-ui/current-profession-tip-graphs-source-manifest.json'
PREFIX = 'unity/Assets/Official/ProfessionUI/Native/ScriptableConfig/TipDotGraphAssets/Character/'
SCRIPTS = 'unity/Assets/Game/Runtime/Official/ProfessionUI/'


def guid(raw):
    return re.search(rb'(?m)^guid: ([a-f0-9]{32})', raw)[1].decode()


def stage(work, removal_path):
    assert work.parent == (ROOT / 'output/validation').resolve()
    work.mkdir(exist_ok=True)
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    removal = json.loads(removal_path.read_bytes())
    assert removal['manifest'] == source.version
    targets = [r for r in removal['removal'] if r['kind'] == 'obsolete_payload' and r['path'].startswith(PREFIX)]
    assert len(targets) == 6
    inputs, outputs, staged, previous, identities, managed = {}, [], {}, {}, {}, {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw), path
        inputs[path] = sha(raw)
        return raw

    for row in targets:
        path = row['path']
        assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
        raw = historical(removal['head'], path)
        if sha(raw) != row['sha256']:
            raw = raw.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
        assert sha(raw) == row['sha256']
        meta = clean_yaml(historical(removal['head'], path + '.meta'))
        docs = documents(raw.decode('utf-8-sig').replace('\r\n', '\n'))
        local_id, = docs
        value = docs[local_id]['MonoBehaviour']
        key = 'graph' if 'graph' in value else None
        # Node labels can collide across graphs. Position in the selected
        # original graph's complete nodes list determines each node identity.
        previous[path] = raw, meta, local_id, value
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        read(union['path'])
        schema = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
        bundle = 'defaultpackage_assets_scriptableconfig_tipdotgraphassets_character.bundle'
        root, = [o for o in apk.objects(bundle) if o.type.name == 'MonoBehaviour' and o.peek_name() == 'ProfessionItem']
        root_path = PREFIX + 'ProfessionItem.asset'
        root_fields = schema.read(root)
        old_nodes = previous[root_path][3]['nodes']
        assert len(root_fields['nodes']) == len(old_nodes) == 5
        by_guid = {guid(meta): path for path, (_, meta, _, _) in previous.items()}
        selected = {root_path: root}
        for native, local in zip(root_fields['nodes'], old_nodes):
            obj = pointer(native, root)
            path = by_guid[local['guid']]
            assert previous[path][3]['m_Name'] == obj.peek_name()
            selected[path] = obj
        assert selected.keys() == previous.keys()
        for path, obj in selected.items():
            _, meta, local_id, _ = previous[path]
            identities[obj.assets_file.name.lower(), obj.path_id] = dict(fileID=local_id, guid=guid(meta), type=2)
        assembly = json.loads(read(SCRIPTS + 'Zjcs.Official.ProfessionUI.asmdef'))['name']

        def convert(value, old, owner, field=()):
            if isinstance(value, dict) and value.keys() == {'m_FileID', 'm_PathID'}:
                if not value['m_PathID']:
                    assert old == dict(fileID=0), field
                    return dict(fileID=0)
                obj = pointer(value, owner)
                if field == ('m_Script',):
                    script = obj.read()
                    path = SCRIPTS + script.m_ClassName + '.cs'
                    text = read(path).decode('utf-8-sig')
                    assert re.search(r'\bclass\s+' + re.escape(script.m_ClassName) + r'\b', text)
                    result = dict(fileID=11500000, guid=guid(read(path + '.meta')), type=3)
                else:
                    result = identities[obj.assets_file.name.lower(), obj.path_id]
                    if obj.assets_file.name.lower() == owner.assets_file.name.lower() and obj.path_id == owner.path_id:
                        result = dict(fileID=result['fileID'])
                assert result == old, (field, result, old)
                return deepcopy(result)
            if isinstance(value, dict):
                assert isinstance(old, dict) and value.keys() == old.keys(), ('Graph fields changed', field)
                if value.keys() == {'class', 'ns', 'asm'}:
                    if not value['class']:
                        assert not any(old.values()), field
                        return deepcopy(old)
                    assert value['class'] == old['class'] and old['asm'] == assembly and old['ns'] == 'Zjcs.Official.ProfessionUI'
                    path = SCRIPTS + value['class'] + '.cs'
                    text = read(path).decode('utf-8-sig')
                    assert re.search(r'\bclass\s+' + re.escape(value['class']) + r'\b', text)
                    assert 'namespace ' + old['ns'] in text
                    managed[value['class']] = dict(original=value, local=old, path=path, sha256=inputs[path])
                    return deepcopy(old)
                return {key: convert(child, old[key], owner, field + (key,)) for key, child in value.items()}
            if isinstance(value, list):
                if not value and old is None:
                    return None
                assert isinstance(old, list) and len(value) == len(old), ('Graph array changed', field)
                return [convert(v, o, owner, field + (str(i),)) for i, (v, o) in enumerate(zip(value, old))]
            if value == '' and old is None:
                return None
            same_native_fields(value, old, field)
            return value

        for path, obj in selected.items():
            raw, meta, local_id, old = previous[path]
            fields = schema.read(obj)
            result = deepcopy(old)
            for key, value in fields.items():
                assert key in old
                result[key] = convert(value, old[key], obj, (key,))
            assert set(old) - set(fields) == {'m_ObjectHideFlags', 'm_CorrespondingSourceObject', 'm_PrefabInstance',
                'm_PrefabAsset', 'm_EditorHideFlags', 'm_EditorClassIdentifier'}
            payload = (f'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &{local_id}\n' +
                yaml.dump(dict(MonoBehaviour=result), Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()
            assert schemas(raw) == schemas(payload), path
            staged[path], staged[path + '.meta'] = payload, meta
            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta), source=apk.provenance(obj),
                object_sha256=sha(obj.get_raw_data()), format='Same complete graph fields, node order, links and local managed bindings; direct replacement'))
    staged[RECEIPT] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256, native_inputs=union,
        inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], outputs=outputs, managed_type_bindings=managed,
        operation='Reinstall only the existing ProfessionItem graph and its five nodes from complete current native fields; resolve nodes by their exact ordered root pointers, preserve local scripts, managed type aliases, null/empty Unity serialization and GUIDs'))
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs, outputs={p: sha(raw) for p, raw in staged.items()})))
    print(json.dumps(dict(assets=len(outputs), work=str(work))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install'))
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--removal-plan', type=Path)
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.work.resolve(), args.removal_plan.resolve())
    else:
        install(args.work.resolve())
