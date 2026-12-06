"""Bind installed 884 activity monster wrappers to unchanged current objects."""
import hashlib
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource

HISTORY = 'assets/reference/daily-challenges/activity-monster-native-source-manifest.json'
PACKETS = 'assets/reference/daily-challenges/current-activity-monster-skeleton-packets-source-manifest.json'
BASE = 'unity/Assets/Official/DailyChallenges/Resources/ActivityMonsterIcons/ActorData/'
OLD_ROOT = '.tools/source-packages/cloud/runtime/202610291150884/DefaultPackage/'
RECEIPT = 'assets/reference/daily-challenges/current-activity-monster-wrappers-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def matches(raw, expected):
    return expected in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))


def main():
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent change', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history, packets = json.loads(read(HISTORY)), json.loads(read(PACKETS))
    source = OfficialSource()
    assert history['manifest'] == '884_156692'
    assert packets['manifest'] == source.version and packets['apk_sha256'] == source.apk_sha256
    guid_index = {}
    for path in (ROOT / BASE).glob('*.asset.meta'):
        meta = read(path.relative_to(ROOT).as_posix())
        guid, = re.findall(rb'(?m)^guid: ([a-f0-9]{32})', meta)
        assert guid not in guid_index
        guid_index[guid] = path.with_suffix('').relative_to(ROOT).as_posix()
    outputs, bundles = [], {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        for packet in packets['outputs']:
            data_identity, atlas_identity = packet['skeleton_data']['identity'], packet['atlas']['identity']
            old_source = history['actor_data']['sources'][data_identity]['source']
            assert old_source['manifest'] == history['manifest'] and re.fullmatch('[a-f0-9]{32}', old_source['bundle_hash'])
            old_path = OLD_ROOT + old_source['bundle_hash'] + '.bundle'
            raw = read(old_path)
            assert len(raw) == old_source['bundle_size'] and sha(raw) == old_source['bundle_sha256']
            env = UnityPy.load(Apk.decode(raw))
            old_objects = {str(o.path_id): o for o in env.objects}
            bundles[old_path] = dict(sha256=sha(raw), source=old_source)
            for kind, identity, original_binding in (
                ('skeleton', data_identity, history['native_actors'][data_identity]),
                ('atlas', atlas_identity, history['native_atlases'][atlas_identity])):
                original_guid = original_binding['guid']
                local_guid = history['isolated_serialization_guids'].get(original_guid, original_guid)
                path = guid_index[local_guid.encode()]
                if kind == 'skeleton':
                    assert path == packet['wrapper']['path'] and local_guid == packet['wrapper']['guid']
                payload, meta = read(path), read(path + '.meta')
                assert matches(payload, history['installed_output_sha256'][path])
                assert matches(meta, history['installed_output_sha256'][path + '.meta'])
                old_proof = history['actor_data']['sources'][identity]
                current_proof = packets['sources'][identity]
                old_obj = old_objects[identity.split(':', 1)[1]]
                current_source = current_proof['source']
                current, = [o for o in apk.objects(current_source['bundle']) if str(o.path_id) == current_source['path_id']]
                assert current.type.name == old_obj.type.name == 'MonoBehaviour'
                assert current.assets_file.name.lower() == old_obj.assets_file.name.lower() == identity.split(':', 1)[0]
                assert sha(old_obj.get_raw_data()) == old_proof['payload_sha256']
                assert sha(current.get_raw_data()) == current_proof['object_sha256'] == old_proof['payload_sha256']
                old_external = [r.path for r in old_obj.assets_file.externals]
                current_external = [r.path for r in current.assets_file.externals]
                assert old_external == current_external
                outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta),
                    entity_id=packet['entity_id'], kind=kind, guid=local_guid, native_identity=identity,
                    source=apk.provenance(current), native_object_sha256=sha(current.get_raw_data()),
                    historical_bundle=old_path, external_references=current_external))
    assert len(outputs) == 12 and len({r['path'] for r in outputs}) == len(outputs)
    for path in ('scripts/bind_current_884_activity_monster_wrappers.py', 'scripts/current_native_apk.py',
                 'scripts/official_apk.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    receipt = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        historical_bundles=bundles, outputs=outputs,
        operation='Bind the twelve installed activity-monster skeleton-data and atlas wrappers to current official objects. Historical and current native object bytes, CAB identities and complete ordered external reference tables are identical; installed wrapper bytes and GUIDs match the historical installation. Current skeleton packet contents have their own receipt. Materials, textures, renderer and other assets retain independent provenance.')
    (ROOT / RECEIPT).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Bound existing 884 activity monster wrappers:', len(outputs), flush=True)


if __name__ == '__main__':
    main()
