"""Bind installed BGM/listener subtrees to their complete current native fields."""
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
from official_apk import ROOT, Apk, UnityPy
from official_bundle_reader import OfficialBundleReader
from official_source import OfficialSource
from prepare_current_partner_native import UnityYamlLoader
from refresh_current_weapon_meshes import same_native_fields


RECEIPT = 'assets/reference/battle-animation/current-listener-nodes-source-manifest.json'
BGM = 'assets/reference/battle-animation/bgm-scene-source-manifest.json'
LISTENER = 'assets/reference/battle-animation/sound-listener-source-manifest.json'
CURRENT_BGM = 'assets/reference/battle-animation/current-bgm-scene-assets-source-manifest.json'
BASE = 'unity/Assets/Official/Combat/NativeSound/Resources/Combat/Wwise/'
SCRIPTS = {
    'BgmGameObject': 'unity/Assets/Game/Runtime/Official/BattleBgm/BgmGameObject.cs',
    'AkGameObj': 'unity/Assets/Game/Runtime/Official/Wwise/MonoBehaviour/Runtime/AkGameObj.cs',
    'AkAudioListener': 'unity/Assets/Game/Runtime/Official/Wwise/MonoBehaviour/Runtime/AkAudioListener.cs',
    'FollowSceneActiveSelfController': 'unity/Assets/Game/Runtime/Official/World/NativeEnvironment/FollowSceneActiveSelfController.cs',
}


class SignedZeroLoader(UnityYamlLoader):
    pass


def integer(loader, node):
    # Unity reads Transform axes as Float32 even when YAML prints the value -0.
    return -0.0 if node.value == '-0' else UnityYamlLoader.construct_yaml_int(loader, node)


SignedZeroLoader.add_constructor('tag:yaml.org,2002:int', integer)


def docs(raw):
    return {int(pid): yaml.load(body, Loader=SignedZeroLoader) for pid, body in re.findall(
        r'^--- !u!\d+ &(-?\d+)\n(.*?)(?=^--- !u!|\Z)', raw.decode().replace('\r\n', '\n'), re.M | re.S)}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind(work):
    source = OfficialSource()
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs = {}, []
    schemas = CurrentSchemas()

    def read(path):
        assert path not in dirty, ('Concurrent source edit', path)
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw)
        inputs[path] = sha(raw)
        return raw

    historical_bgm, historical_listener = json.loads(read(BGM)), json.loads(read(LISTENER))
    current_bgm = json.loads(read(CURRENT_BGM))
    assert current_bgm['manifest'] == source.version and current_bgm['apk_sha256'] == source.apk_sha256
    old_outputs = {r['path']: (name, r) for name, doc in ((BGM, historical_bgm), (LISTENER, historical_listener)) for r in doc['outputs']}

    def installed(path):
        raw, meta = read(path), read(path + '.meta')
        receipt, record = old_outputs[path]
        assert record['sha256'] in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))
        meta_record = old_outputs[path + '.meta'][1]
        assert meta_record['sha256'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n')))
        return raw, meta, receipt, record

    def compare_node(go, payload, provenance):
        documents = docs(payload)
        old_go, = [local_id for local_id, doc in documents.items() if 'GameObject' in doc]
        installed_go = documents[old_go]['GameObject']
        native_components = [p.component.deref() for p in go.read().m_Component]
        installed_components = [p['component']['fileID'] for p in installed_go['m_Component']]
        assert len(native_components) == len(installed_components)
        assert len(documents) == len(native_components) + 1
        pairs = [(go, old_go)] + list(zip(native_components, installed_components))
        local_ids = {obj.path_id: local_id for obj, local_id in pairs}
        records = []

        def project(value):
            if isinstance(value, dict):
                if value.keys() == {'m_FileID', 'm_PathID'}:
                    if not value['m_PathID']:
                        return dict(fileID=0)
                    assert not value['m_FileID'] and value['m_PathID'] in local_ids, ('Unexpected external listener dependency', value)
                    return dict(fileID=local_ids[value['m_PathID']])
                return {k: project(v) for k, v in value.items()}
            if isinstance(value, (list, tuple)):
                return [project(v) for v in value]
            return int(value) if isinstance(value, bool) else value

        for obj, local_id in pairs:
            kind = obj.type.name
            assert list(documents[local_id]) == [kind]
            installed_body = documents[local_id][kind]
            native = schemas.read(obj) if kind == 'MonoBehaviour' else obj.read_typetree(check_read=True)
            fields = deepcopy(native)
            script_binding = None
            if kind == 'MonoBehaviour':
                script = PPtr(**fields.pop('m_Script'), assetsfile=obj.assets_file).deref().read()
                code = SCRIPTS[script.m_ClassName]
                code_raw, meta = read(code), read(code + '.meta')
                guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
                pointer = dict(fileID=11500000, guid=guid, type=3)
                assert installed_body['m_Script'] == pointer
                assert re.search(rb'\bclass\s+' + script.m_ClassName.encode() + rb'\b', code_raw)
                script_binding = dict(path=code, pointer=pointer, native_class=script.m_ClassName)
                editor = {'m_ObjectHideFlags', 'm_CorrespondingSourceObject', 'm_PrefabInstance', 'm_PrefabAsset',
                          'm_EditorHideFlags', 'm_EditorClassIdentifier', 'm_Script'}
                assert set(installed_body) - editor == set(fields)
            elif kind == 'GameObject':
                assert fields.pop('m_Tag') == 0 and installed_body['m_TagString'] == 'Untagged'
            elif kind == 'Transform':
                assert installed_body['m_Father'] == dict(fileID=0) and not fields['m_Children']
                # Existing extraction boundary: detach only the source parent.
                fields['m_Father'] = dict(m_FileID=0, m_PathID=0)
            else:
                raise ValueError('Unexpected native listener component: ' + kind)
            mapped = project(fields)
            same_native_fields(mapped, installed_body)
            records.append(dict(type=kind, source=provenance(obj), cab=obj.assets_file.name, file_id=local_id,
                object_sha256=sha(obj.get_raw_data()), fields=native, script_binding=script_binding))
        return records

    provider_path = BASE + 'Bgm/BgmGameObject.prefab'
    raw, meta, history_name, previous = installed(provider_path)
    with OfficialBundleReader(source) as reader:
        bundle, = [r for r in reader.manifest('Launch')['bundles'] if 'wwiseglobal' in r['name']]
        verified = reader.read('Launch', bundle['name'])
        assert sha(verified.data) == historical_bgm['global_apk_source']['raw_sha256']
        assert hashlib.md5(verified.data).hexdigest() == bundle['hash']
        env = UnityPy.load(Apk.decode(verified.data))
        go, = [o for o in env.objects if o.type.name == 'GameObject' and o.peek_name() == 'BgmGameObject']
        previous_objects = {str(r['path_id']): r for r in historical_bgm['global_apk_objects']}
        for obj in [go] + [p.component.deref() for p in go.read().m_Component]:
            assert sha(obj.get_raw_data()) == previous_objects[str(obj.path_id)]['sha256']

        def provenance(obj):
            return dict(verified.provenance, bundle=bundle['name'], bundle_hash=bundle['hash'], path_id=str(obj.path_id))

        records = compare_node(go, raw, provenance)
        outputs.append(dict(path=provider_path, sha256=sha(raw), previous_sha256=sha(raw), meta_sha256=sha(meta),
            source=provenance(go), objects=records, historical=dict(receipt=history_name, output=previous),
            format='Complete current native subtree and used references match; retain installed prefab and metadata'))
        inputs.pop(provider_path)

    listener_path = BASE + 'AudioListener.prefab'
    raw, meta, history_name, previous = installed(listener_path)
    scene_proofs = []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        current_scenes = {r['original_path']: r for r in current_bgm['outputs'] if r.get('original_path')}
        for index, scene in enumerate(historical_listener['scenes']):
            original_path = 'Assets/' + scene['source']['path'].split('/ExportedProject/Assets/')[1]
            row = current_scenes[original_path]
            root = apk.asset(row['source']['bundle'], original_path)
            todo, found = [root], []
            while todo:
                go = todo.pop()
                for pair in go.read().m_Component:
                    obj = pair.component.deref()
                    if obj.type.name == 'Transform':
                        todo.extend(p.read().m_GameObject.deref() for p in obj.read().m_Children)
                    elif obj.type.name == 'MonoBehaviour' and obj.read(check_read=False).m_Script.read().m_ClassName == 'AkAudioListener':
                        found.append(obj)
            listener, = found
            go = listener.read(check_read=False).m_GameObject.deref()
            records = compare_node(go, raw, apk.provenance)
            transform = go.read().m_Component[0].component.read()
            assert transform.m_Father.read().m_GameObject.read().m_Name == 'Main Camera'
            scene_proofs.append(dict(original_path=original_path, game_ids=scene['game_ids'], source=apk.provenance(go), objects=records))
            if (index + 1) % 50 == 0:
                print('Bound current shared listener contexts:', index + 1, '/', len(historical_listener['scenes']), flush=True)
        read(apk.native_union_identity['path'])
    outputs.append(dict(path=listener_path, sha256=sha(raw), previous_sha256=sha(raw), meta_sha256=sha(meta),
        sources=scene_proofs, historical=dict(receipt=history_name, output=previous),
        format='All existing selected current scene listener nodes share complete fields and camera parenting; retain standalone extracted prefab, script pointers, GUID and local IDs'))
    inputs.pop(listener_path)

    binding_path = BASE + 'listener-bindings.json'
    raw, meta = read(binding_path), read(binding_path + '.meta')
    history_name, previous = LISTENER, old_outputs[binding_path][1]
    assert sha(raw) == previous['sha256']
    bindings = json.loads(raw)
    assert bindings['prefab_resource'] == 'Combat/Wwise/AudioListener' and bindings['parent'] == 'Main Camera'
    assert bindings['game_ids'] == sorted({gid for scene in scene_proofs for gid in scene['game_ids']})
    bindings['manifest'] = source.version
    payload = (json.dumps(bindings, ensure_ascii=False, indent=2) + '\n').encode()
    (work / 'current-listener-bindings.json').write_bytes(payload)
    outputs.append(dict(path=binding_path, sha256=sha(payload), previous_sha256=sha(raw), meta_sha256=sha(meta),
        historical=dict(receipt=history_name, output=previous), format='Existing JSON field schema and exact selected game IDs, camera parent and resource path retained'))
    inputs.pop(binding_path)

    for path in ('scripts/bind_current_battle_listener_nodes.py', 'scripts/current_component_schemas.py',
                 'scripts/official_unity_schema.py', 'scripts/current_native_apk.py', 'scripts/official_apk.py',
                 'scripts/official_bundle_reader.py', 'scripts/prepare_current_partner_native.py', 'scripts/refresh_current_weapon_meshes.py'):
        read(path)
    for name in ('code-manifest.json', 'official-code/global-metadata.dat'):
        read((source.prepared_path / name).relative_to(ROOT).as_posix())
    managed = source.prepared_path / 'native-conversion/changed-inputs/Managed'
    if not managed.is_dir():
        managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for path in managed.glob('*.dll'):
        read(path.relative_to(ROOT).as_posix())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256'], row['path']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    (ROOT / binding_path).write_bytes(payload)
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=outputs, schemas=schemas.records,
        operation='Bind only existing standalone BGM provider and shared camera listener nodes. Read complete current GameObject, Transform and MonoBehaviour fields, map every internal pointer and actual script class, and preserve the existing detached-parent extraction boundary. Verify the current listener context for every already selected battle scene and exact game-ID mapping. Original Transform -0 scalars are read as Float32 signed zeros. The global Launch bundle also retains exact historical raw bytes and native object hashes. Keep unchanged prefab payloads and metadata; synchronize only the bindings source version. Same formats: no runtime validation or unused asset conversion. Audio media, Wwise SDK code and unrelated scene content remain separately sourced.')
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound current listener/provider assets:', len(outputs), 'scene contexts:', len(scene_proofs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work.resolve())
