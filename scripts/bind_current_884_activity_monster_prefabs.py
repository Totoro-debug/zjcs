"""Bind the six installed 884 activity-monster prefabs to current graphs."""
import hashlib
import json
from pathlib import Path
import re
import subprocess

from bind_current_unchanged_map14_prefab_graphs import graph
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource

HISTORY = 'assets/reference/daily-challenges/activity-monster-native-source-manifest.json'
BASE = 'unity/Assets/Official/DailyChallenges/Resources/ActivityMonsterIcons/'
OLD_ROOT = '.tools/source-packages/cloud/runtime/202610291150884/DefaultPackage/'
RECEIPT = 'assets/reference/daily-challenges/current-activity-monster-prefabs-source-manifest.json'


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

    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692'
    source = OfficialSource()
    wanted = [r for r in history['native_recovery']['prefabs'] if r['name'].startswith('MonsterIcon_')]
    assert len(wanted) == 6
    outputs, bundles = [], {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        for row in wanted:
            old_source = row['originalSource']
            assert old_source['manifest'] == history['manifest'] and re.fullmatch('[a-f0-9]{32}', old_source['bundle_hash'])
            old_path = OLD_ROOT + old_source['bundle_hash'] + '.bundle'
            raw = read(old_path)
            assert len(raw) == old_source['bundle_size'] and sha(raw) == old_source['bundle_sha256']
            old = UnityPy.load(Apk.decode(raw))
            original, = [o for o in old.objects if str(o.path_id) == old_source['path_id']]
            current, = [o for o in apk.objects(old_source['bundle']) if str(o.path_id) == old_source['path_id']]
            assert row['originalRoot'].lower() == original.assets_file.name.lower() + ':' + str(original.path_id)
            assert sha(original.get_raw_data()) == history['actor_data']['sources'][row['originalRoot']]['payload_sha256']
            before, after = graph(original), graph(current)
            assert before == after and original.assets_file.name.lower() == current.assets_file.name.lower()
            external = [e.path for e in original.assets_file.externals]
            assert external == [e.path for e in current.assets_file.externals]
            path = BASE + row['name'] + '.prefab'
            payload, meta = read(path), read(path + '.meta')
            assert matches(payload, history['installed_output_sha256'][path])
            assert matches(meta, history['installed_output_sha256'][path + '.meta'])
            original_guid = history['roots'][row['name']]['guid']
            local_guid = history['isolated_serialization_guids'].get(original_guid, original_guid)
            assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() == local_guid
            bundles[old_path] = dict(sha256=sha(raw), source=old_source)
            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta), guid=local_guid,
                original_root=row['originalRoot'], source=apk.provenance(current), native_objects=after,
                external_references=external, historical_bundle=old_path))
    assert len(outputs) == 6 and len({r['path'] for r in outputs}) == 6
    for path in ('scripts/bind_current_884_activity_monster_prefabs.py',
                 'scripts/bind_current_unchanged_map14_prefab_graphs.py', 'scripts/current_native_apk.py',
                 'scripts/official_apk.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    receipt = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        historical_bundles=bundles, outputs=outputs,
        operation='Bind only six installed activity monster prefabs. Historical and current complete native hierarchy objects, CAB identities and ordered external tables are identical; the installed prefab projections and GUIDs still match the historical installation. Preserve existing prefab bytes and importer. Skeleton packets, materials, textures and runtime code retain independent provenance.')
    (ROOT / RECEIPT).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Bound existing 884 activity monster prefabs:', len(outputs), flush=True)


if __name__ == '__main__':
    main()
