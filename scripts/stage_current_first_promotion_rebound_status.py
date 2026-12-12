"""Stage 24210's current reference and its required original playable, without a broad export."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import struct
import uuid

import yaml

from bind_current_map14_environment_prefabs import hierarchy
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import Dumper, encode, sha
from stage_current_first_promotion_status_views import HISTORY, stage
from stage_current_partner_detail_prefab_components import normalize

TEMPLATE = 'unity/Assets/Official/Combat/FirstPromotionStatuses/Resources/Combat/FirstPromotionStatuses/Prefabs/EcEntity/Fight/FightSkill/25004/playable_25004.prefab'
DESTINATION = TEMPLATE.replace('/25004/playable_25004.prefab', '/24210/playable_24210.prefab')


def build(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / DESTINATION).exists() and not (ROOT / (DESTINATION + '.meta')).exists()
    inputs = {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    installed = {r['path']: r['sha256'] for r in history['outputs']}
    raw, meta = read(TEMPLATE), read(TEMPLATE + '.meta')
    assert installed[TEMPLATE] in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))
    assert installed[TEMPLATE + '.meta'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n')))
    docs = documents(raw.decode().replace('\r\n', '\n'))
    local_root, = [k for k, v in docs.items() if 'GameObject' in v and v['GameObject']['m_Name'] == 'playable_25004']
    source, schemas = OfficialSource(), CurrentSchemas()
    aliases, ids, original_fields, new_fields = {}, {}, {}, {}
    checked_scripts, omitted_defaults = {}, []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        roots = []
        for entity in (25004, 24210):
            root, = [o for o in apk.objects('defaultpackage_assets_prefabs_ecentity_fight_fightskill_' + str(entity) + '.bundle')
                if o.path_id == -8487217772257125455]
            roots.append(root)
        canonical, current = roots
        before, after = hierarchy(canonical), hierarchy(current)
        assert set(before) == set(after) and len(after) == len(docs) == 34

        def bind(native, local):
            body = docs[local]['GameObject']
            assert native.read().m_Name == body['m_Name']
            ids[str(native.path_id)] = local
            components = [r.component.deref() for r in native.read().m_Component]
            targets = [r['component']['fileID'] for r in body['m_Component']]
            assert len(components) == len(targets)
            for obj, target in zip(components, targets):
                assert list(docs[target]) == [obj.type.name]
                ids[str(obj.path_id)] = target
                if obj.type.name == 'Transform':
                    children, projected = obj.read().m_Children, docs[target]['Transform']['m_Children']
                    assert len(children) == len(projected)
                    for a, b in zip(children, projected):
                        bind(a.read().m_GameObject.deref(), docs[b['fileID']]['Transform']['m_GameObject']['fileID'])
        bind(canonical, local_root)
        assert set(ids) == set(before)

        script_guids = {v['MonoBehaviour']['m_Script']['guid'] for v in docs.values() if 'MonoBehaviour' in v}
        script_paths = {}
        for path in (ROOT / 'unity/Assets/Game/Runtime/Official').rglob('*.cs.meta'):
            guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', path.read_bytes())
            if guid and guid[1].decode() in script_guids:
                key = guid[1].decode()
                assert key not in script_paths
                script_paths[key] = path
        assert set(script_paths) == script_guids

        def native_fields(obj):
            return schemas.read(obj) if obj.type.name == 'MonoBehaviour' else obj.read_typetree(check_read=True)

        def local_normalized(value, owner):
            value = normalize(value, owner)
            def visit(v):
                if isinstance(v, dict):
                    if set(v) == {'pointer'} and v['pointer'][0] == owner.assets_file.name.lower() and v['pointer'][1] in ids:
                        return dict(local_object=v['pointer'][1])
                    return {k: visit(x) for k, x in v.items()}
                return [visit(x) for x in v] if isinstance(v, list) else v
            return visit(value)

        # Read every complete current native object. The two official graphs
        # differ only in root name and script relocation, whose actual class is
        # checked against both native scripts and the existing local GUID.
        for pid, obj in before.items():
            other = after[pid]
            assert obj.type.name == other.type.name
            left, right = native_fields(obj), native_fields(other)
            original_fields[pid], new_fields[pid] = left, right
            a, b = deepcopy(left), deepcopy(right)
            if obj.type.name == 'MonoBehaviour':
                old_script = obj.read(check_read=False).m_Script.read()
                new_script = other.read(check_read=False).m_Script.read()
                assert (old_script.m_AssemblyName, old_script.m_Namespace, old_script.m_ClassName) == (
                    new_script.m_AssemblyName, new_script.m_Namespace, new_script.m_ClassName)
                pointer = docs[ids[pid]]['MonoBehaviour']['m_Script']
                path = script_paths[pointer['guid']]
                assert path.name == new_script.m_ClassName + '.cs.meta'
                for p in (path, Path(str(path)[:-5])):
                    read(p.relative_to(ROOT).as_posix())
                assembly = new_script.m_AssemblyName.removesuffix('.dll')
                folder = {'Assembly-CSharp': 'client-source', 'GameFramework.Runtime': 'game-framework-source'}[assembly]
                original = source.prepared_path / 'official-code' / folder
                if new_script.m_Namespace:
                    original = original / new_script.m_Namespace.replace('.', '/')
                original = original / (new_script.m_ClassName + '.cs')
                read(original.relative_to(ROOT).as_posix())
                checked_scripts[pid] = dict(name=new_script.m_ClassName, local=deepcopy(pointer),
                    original=apk.provenance(obj), current=apk.provenance(other))
                for fields, owner in ((left, obj), (right, other)):
                    aliases[tuple(normalize(fields['m_Script'], owner)['pointer'])] = deepcopy(pointer)
                a.pop('m_Script'); b.pop('m_Script')
            if pid == str(canonical.path_id):
                assert a.pop('m_Name') == 'playable_25004' and b.pop('m_Name') == 'playable_24210'
            assert local_normalized(a, obj) == local_normalized(b, other), pid

        def compare(value, projected, owner, location):
            if isinstance(value, dict) and set(value) == {'m_FileID', 'm_PathID'}:
                assert isinstance(projected, dict) and 'fileID' in projected, location
                if not value['m_PathID']:
                    assert projected == dict(fileID=0), location
                elif value['m_FileID'] == 0 and str(value['m_PathID']) in ids:
                    assert projected == dict(fileID=ids[str(value['m_PathID'])]), location
                else:
                    key = tuple(normalize(value, owner)['pointer'])
                    if key in aliases:
                        assert aliases[key] == projected, location
                    aliases[key] = deepcopy(projected)
            elif isinstance(value, dict):
                assert isinstance(projected, dict), location
                for key, child in value.items():
                    compare(child, projected[key], owner, location + '/' + key)
            elif isinstance(value, list):
                if not value and projected is None and location.endswith('/valueGuidInternal'):
                    return
                if isinstance(projected, str):
                    assert all(isinstance(v, int) and 0 <= v <= 255 for v in value)
                    assert bytes(value).hex() == projected, location
                else:
                    assert isinstance(projected, list) and len(value) == len(projected), location
                    for i, (a, b) in enumerate(zip(value, projected)):
                        compare(a, b, owner, location + '/' + str(i))
            elif isinstance(value, float):
                assert (value == projected == 0) or struct.pack('<f', value) == struct.pack('<f', projected), location
            else:
                assert value == projected or (value == '' and projected is None), (location, value, projected)

        lightmap_defaults = dict(m_LightmapIndex=65535, m_LightmapIndexDynamic=65535,
            m_LightmapTilingOffset=dict(x=1., y=1., z=0., w=0.),
            m_LightmapTilingOffsetDynamic=dict(x=1., y=1., z=0., w=0.))
        for pid, obj in before.items():
            fields = deepcopy(original_fields[pid])
            projected = deepcopy(docs[ids[pid]][obj.type.name])
            if obj.type.name == 'GameObject':
                assert fields.pop('m_Tag') == 0 and projected['m_TagString'] == 'Untagged'
            if obj.type.name == 'ParticleSystemRenderer':
                for key, default in lightmap_defaults.items():
                    if key not in projected:
                        assert fields[key] == default
                        projected[key] = default
                        omitted_defaults.append(dict(pid=pid, field=key, value=default))
            compare(fields, projected, obj, pid)

        # Match every external material/mesh alias to its already installed
        # current source record. Field position alone cannot establish identity.
        dependency_guids = {v['guid'] for v in aliases.values()} - script_guids
        local_paths = {}
        for row in history['outputs']:
            path = row['path']
            if path.endswith('.meta'):
                match = re.search(rb'(?m)^guid: ([a-f0-9]{32})', (ROOT / path).read_bytes())
                if match and match[1].decode() in dependency_guids:
                    guid = match[1].decode()
                    assert guid not in local_paths
                    local_paths[guid] = path[:-5]
        assert set(local_paths) == dependency_guids
        bindings_by_path = {}
        for receipt_path in ('assets/reference/current-existing-material-payloads-source-manifest.json',
                'assets/reference/current-existing-mesh-payloads-source-manifest.json'):
            proof = json.loads(read(receipt_path))
            assert proof['manifest'] == source.version
            for ordinal, row in enumerate(proof['outputs']):
                if row['path'] in local_paths.values():
                    bindings_by_path[row['path']] = (receipt_path, ordinal, row)
        bindings = []
        for key, pointer in aliases.items():
            if pointer['guid'] in script_guids:
                continue
            path = local_paths[pointer['guid']]
            receipt_path, ordinal, row = bindings_by_path[path]
            identity = row.get('current', row)
            assert key == (identity['cab'].lower(), str(identity['source']['path_id'])), (path, key)
            obj, = [o for o in apk.objects(identity['source']['bundle']) if str(o.path_id) == key[1]]
            assert obj.assets_file.name.lower() == key[0] and sha(obj.get_raw_data()) == identity['object_sha256']
            assert apk.provenance(obj)['bundle_hash'] == identity['source']['bundle_hash']
            assert sha(read(path)) == row['sha256'] and sha(read(path + '.meta')) == row['meta_sha256']
            bindings.append(dict(pointer=pointer, native_cab=key[0], source=apk.provenance(obj),
                object_sha256=identity['object_sha256'], path=path, sha256=row['sha256'], meta_sha256=row['meta_sha256'],
                receipt=receipt_path, record_pointer='/outputs/' + str(ordinal)))
        assert len(bindings) == len(dependency_guids) == 7

        def convert(value, template, owner):
            if isinstance(value, dict) and set(value) == {'m_FileID', 'm_PathID'}:
                if not value['m_PathID']:
                    return dict(fileID=0)
                if value['m_FileID'] == 0 and str(value['m_PathID']) in ids:
                    return dict(fileID=ids[str(value['m_PathID'])])
                return deepcopy(aliases[tuple(normalize(value, owner)['pointer'])])
            if isinstance(value, dict):
                result = deepcopy(template) if isinstance(template, dict) else {}
                for key, child in value.items():
                    result[key] = convert(child, result.get(key), owner)
                return result
            if isinstance(value, list):
                if template is None and not value:
                    return []
                if isinstance(template, str):
                    assert all(isinstance(v, int) and 0 <= v <= 255 for v in value)
                    return bytes(value).hex()
                values = template if isinstance(template, list) else [None] * len(value)
                assert len(values) == len(value)
                return [convert(v, p, owner) for v, p in zip(value, values)]
            return int(value) if isinstance(value, bool) else value

        updated = {}
        for pid, obj in after.items():
            fields = deepcopy(new_fields[pid])
            template = docs[ids[pid]][obj.type.name]
            if obj.type.name == 'GameObject':
                assert fields.pop('m_Tag') == 0
            body = convert(fields, template, obj)
            updated[ids[pid]] = {obj.type.name: body}
        assert set(updated) == set(docs)
        class_ids = dict(GameObject=1, Transform=4, MonoBehaviour=114, ParticleSystem=198, ParticleSystemRenderer=199)
        payload = b'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n'
        for local in docs:
            kind = next(iter(updated[local]))
            payload += (f'--- !u!{class_ids[kind]} &{local}\n' + yaml.dump(updated[local], Dumper=Dumper,
                allow_unicode=True, sort_keys=False, width=1000000)).encode()
        assert documents(payload.decode()) == updated
        old_guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1]
        guid = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs/' + current_version() + '/' + DESTINATION).hex
        new_meta = meta.replace(old_guid, guid.encode())
        staged = work / 'first-promotion-status-view-staged' / DESTINATION
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(payload)
        Path(str(staged) + '.meta').write_bytes(new_meta)
        dependency = dict(path=DESTINATION, sha256=sha(payload), meta_sha256=sha(new_meta),
            staged=staged.relative_to(ROOT).as_posix(), previous_sha256=None,
            source=apk.provenance(current), template=dict(path=TEMPLATE, sha256=sha(raw), meta_sha256=sha(meta)),
            original_objects=[dict(source=apk.provenance(o), sha256=sha(o.get_raw_data())) for o in after.values()],
            compared_current_canonical=apk.provenance(canonical), complete_objects=len(after), scripts=checked_scripts,
            expanded_native_defaults=omitted_defaults, bindings=bindings,
            activation=[dict(file_id=ids[pid], name=fields['m_Name'], active=int(fields['m_IsActive']), layer=fields['m_Layer'])
                for pid, fields in new_fields.items() if after[pid].type.name == 'GameObject'],
            renderer_enabled=[dict(file_id=ids[pid], enabled=int(fields['m_Enabled']))
                for pid, fields in new_fields.items() if after[pid].type.name == 'ParticleSystemRenderer'],
            operation='Required dependency of existing status 24210 only. Project every complete current native field through its authenticated existing 34-object template; keep local object IDs and exact dependency aliases, retain actual current root name and fill omitted native lightmap defaults explicitly. Preserve the original shared 25004 asset.')
        replacement = dict(**{'class': 'MyFightStatus'}, field='myPlayablePrefab',
            before=normalize(dict(m_FileID=0, m_PathID=canonical.path_id), canonical),
            after=normalize(dict(m_FileID=0, m_PathID=current.path_id), current),
            local_pointer=dict(fileID=local_root, guid=guid, type=2), dependency=DESTINATION)
        read(apk.native_union_identity['path'])
    read('scripts/stage_current_first_promotion_rebound_status.py')
    stage(work, {24210}, {24210: replacement})
    plan_path = work / 'current-first-promotion-status-view-plan.json'
    plan = json.loads(plan_path.read_bytes())
    assert len(plan['outputs']) == 1 and not plan['pending']
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest
        assert path not in plan['inputs'] or plan['inputs'][path] == digest
        plan['inputs'][path] = digest
    plan['dependencies'] = [dependency]
    plan['dependency_schemas'] = schemas.records
    plan_path.write_bytes(encode(plan))
    print('Staged existing 24210 with its one required current 34-object playable.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    build(parser.parse_args().work.resolve())
