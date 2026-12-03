"""Stage official removal of obsolete Bloom components from existing detail prefabs."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import subprocess

import UnityPy
import yaml

from bind_current_map14_environment_prefabs import hierarchy
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import Dumper, encode, sha


HISTORY = 'assets/reference/partner-detail-actor-native-source-manifest.json'
REMOVED = {'UIBloomLiteSpineElement', 'UIBloomParticleElement'}


def normalize(value, owner):
    if isinstance(value, dict):
        if set(value) == {'m_FileID', 'm_PathID'}:
            if not value['m_PathID']:
                return None
            cab = owner.assets_file.externals[value['m_FileID'] - 1].path.rsplit('/', 1)[-1] if value['m_FileID'] else owner.assets_file.name
            return dict(pointer=[cab.lower(), str(value['m_PathID'])])
        return {key: normalize(item, owner) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [normalize(item, owner) for item in value]
    return value


def stage(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    plan_path = work / 'current-partner-detail-prefab-format-change-plan.json'
    assert not plan_path.exists()
    source, schemas = OfficialSource(), CurrentSchemas()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, pending, old_bundles = {}, [], [], {}

    def read(path):
        assert path not in dirty, path
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    prior = json.loads(read('assets/reference/current-identical-partner-detail-prefabs-source-manifest.json'))
    selected = {row['path'] for row in prior['pending']}
    guid_index = {}
    for path in (ROOT / 'unity/Assets/Official/Partners').rglob('*.prefab.meta'):
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', path.read_bytes())[1].decode()
        assert guid not in guid_index
        guid_index[guid] = path.with_suffix('').relative_to(ROOT).as_posix()
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for index, template in enumerate(history['template_selection']):
            guid = history['roots'][template['name']]['guid']
            guid = history['isolated_serialization_guids'].get(guid, guid)
            path = guid_index[guid]
            if path not in selected:
                continue
            origin = template['source']['originalSource']
            old_path = '.tools/source-packages/cloud/DefaultPackage/' + origin['bundle_hash'] + '.bundle'
            if not (ROOT / old_path).exists():
                pending.append(dict(path=path, reason='Recover authenticated historical raw bundle separately'))
                continue
            name = origin['bundle']
            if name not in old_bundles:
                raw = read(old_path)
                assert sha(raw) == origin.get('bundle_sha256', origin.get('raw_sha256'))
                assert hashlib.md5(raw).hexdigest() == origin['bundle_hash']
                old_bundles[name] = {str(obj.path_id): obj for obj in UnityPy.load(Apk.decode(raw)).objects}
            before = old_bundles[name][origin['path_id']]
            current, = [obj for obj in apk.objects(name) if str(obj.path_id) == origin['path_id']]
            assert before.peek_name() == current.peek_name() == template['name']
            a, b = hierarchy(before), hierarchy(current)
            removed = set(a) - set(b)
            if set(b) - set(a) or len(removed) != 1:
                pending.append(dict(path=path, reason='Hierarchy change is outside the single obsolete component removal'))
                continue
            removed_pid, = removed
            obsolete = a[removed_pid]
            if obsolete.type.name != 'MonoBehaviour':
                pending.append(dict(path=path, reason='Removed object is not the original Bloom component'))
                continue
            script = obsolete.read(check_read=False).m_Script.read()
            if script.m_ClassName not in REMOVED:
                pending.append(dict(path=path, reason='Removed component requires its own official migration'))
                continue
            owner_pid = str(obsolete.read(check_read=False).m_GameObject.m_PathID)
            compatible = True
            for pid, obj in b.items():
                previous = a[pid]
                assert previous.type.name == obj.type.name
                if obj.type.name == 'MonoBehaviour':
                    current_script = obj.read(check_read=False).m_Script.read()
                    kind = '.'.join(filter(None, (current_script.m_Namespace, current_script.m_ClassName)))
                    new_fields = schemas.read(obj)
                    old_fields = previous.read_typetree(nodes=schemas.tree(current_script.m_AssemblyName, kind), check_read=True)
                else:
                    new_fields = obj.read_typetree(check_read=True)
                    old_fields = previous.read_typetree(check_read=True)
                if pid == owner_pid:
                    old_fields = deepcopy(old_fields)
                    assert all(set(row) == {'component'} for row in old_fields['m_Component'])
                    old_fields['m_Component'] = [row for row in old_fields['m_Component']
                        if str(row['component']['m_PathID']) != removed_pid]
                if normalize(old_fields, previous) != normalize(new_fields, obj):
                    compatible = False
                    break
            if not compatible:
                pending.append(dict(path=path, reason='Other current native fields or reference identities changed'))
                continue
            raw, meta = read(path), read(path + '.meta')
            assert history['installed_output_sha256'][path] in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))
            assert history['installed_output_sha256'][path + '.meta'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n')))
            docs = documents(raw.decode().replace('\r\n', '\n'))
            local = {}
            bootstraps = set(template['bootstraps'])

            def bind(go, local_id):
                body = docs[local_id]['GameObject']
                assert go.read().m_Name == body['m_Name']
                local[str(go.path_id)] = local_id
                old_components = [pair.component.deref() for pair in go.read().m_Component]
                local_components = [row['component']['fileID'] for row in body['m_Component']
                    if row['component']['fileID'] not in bootstraps]
                assert len(old_components) == len(local_components)
                for obj, target in zip(old_components, local_components):
                    assert list(docs[target]) == [obj.type.name]
                    local[str(obj.path_id)] = target
                    if obj.type.name in ('Transform', 'RectTransform'):
                        children = obj.read().m_Children
                        mapped_children = docs[target][obj.type.name]['m_Children']
                        assert len(children) == len(mapped_children)
                        for child, mapped in zip(children, mapped_children):
                            child_go = next(iter(docs[mapped['fileID']].values()))['m_GameObject']['fileID']
                            bind(child.read().m_GameObject.deref(), child_go)

            bind(before, history['roots'][template['name']]['fileID'])
            assert set(local) == set(a)
            obsolete_id, owner_id = local[removed_pid], local[owner_pid]
            body = docs[obsolete_id]['MonoBehaviour']
            expected_script, = [value['pointer'] for value in history['script_bindings'].values()
                if value['path'].endswith('/' + script.m_ClassName + '.cs')]
            assert body['m_Script'] == expected_script
            updated = deepcopy(docs)
            updated.pop(obsolete_id)
            components = updated[owner_id]['GameObject']['m_Component']
            assert sum(row['component']['fileID'] == obsolete_id for row in components) == 1
            updated[owner_id]['GameObject']['m_Component'] = [row for row in components if row['component']['fileID'] != obsolete_id]

            def references(value):
                if isinstance(value, dict):
                    if 'fileID' in value and 'guid' not in value and value['fileID'] == obsolete_id:
                        return True
                    return any(references(item) for item in value.values())
                return isinstance(value, list) and any(references(item) for item in value)

            assert not references(updated)
            blocks = re.split(rb'(?m)(?=^--- !u!\d+ &-?\d+\r?$)', raw)
            replacement = (f'--- !u!1 &{owner_id}\n' + yaml.dump(updated[owner_id], Dumper=Dumper,
                allow_unicode=True, sort_keys=False, width=1000000)).encode()
            if b'\r\n' in raw:
                replacement = replacement.replace(b'\n', b'\r\n')
            result = b''
            for block in blocks:
                match = re.match(rb'--- !u!\d+ &(-?\d+)', block)
                file_id = int(match[1]) if match else None
                if file_id == obsolete_id:
                    continue
                result += replacement if file_id == owner_id else block
            assert documents(result.decode().replace('\r\n', '\n')) == updated
            assert set(updated) == set(docs) - {obsolete_id}
            staged = work / 'partner-detail-prefab-staged' / path
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(result)
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(result), meta_sha256=sha(meta),
                staged=staged.relative_to(ROOT).as_posix(), name=template['name'], source=apk.provenance(current),
                object_sha256=sha(current.get_raw_data()), removed=dict(path_id=removed_pid, file_id=obsolete_id,
                    type=script.m_ClassName, owner_path_id=owner_pid, owner_file_id=owner_id,
                    object_sha256=sha(obsolete.get_raw_data())),
                objects={pid: dict(type=obj.type.name, sha256=sha(obj.get_raw_data())) for pid, obj in b.items()},
                historical=dict(receipt=HISTORY, template_pointer='/template_selection/' + str(index)),
                historical_native_input=dict(path=old_path, sha256=inputs[old_path]),
                format='Current original hierarchy removes one obsolete Bloom component; local IDs/GUIDs, bootstraps and every other native field/reference remain unchanged. Actual Unity verification required.'))
            inputs.pop(path)
        read(apk.native_union_identity['path'])
    for path in ('scripts/stage_current_partner_detail_prefab_components.py', 'scripts/bind_current_map14_environment_prefabs.py',
            'scripts/current_component_schemas.py', 'scripts/official_unity_schema.py', 'scripts/current_native_apk.py',
            'scripts/official_apk.py', 'scripts/prepare_current_partner_native.py', 'scripts/refresh_current_battle_bgm_assets.py'):
        read(path)
    for path in (source.prepared_path / 'native-conversion/changed-inputs/Managed').glob('*.dll'):
        read(path.relative_to(ROOT).as_posix())
    for name in ('code-manifest.json', 'official-code/global-metadata.dat'):
        read((source.prepared_path / name).relative_to(ROOT).as_posix())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    assert outputs
    plan_path.write_bytes(encode(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs, pending=pending, schemas=schemas.records, validation_required=True, installed=False,
        operation='Stage only existing detail-prefab components removed by the complete current official hierarchy. Authenticate original raw packages and all retained native fields/reference identities, map original/local hierarchy IDs while retaining explicit bootstraps, remove only the original Bloom document and its owning component-list entry, and require no dangling local reference. No native hierarchy or resource dependency is invented. Changed hierarchy layouts require actual isolated Unity rendering/interaction verification before installation.')))
    print('Staged changed-layout existing detail prefabs:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    stage(parser.parse_args().work.resolve())
