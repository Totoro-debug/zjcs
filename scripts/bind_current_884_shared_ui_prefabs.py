"""Bind selected installed 884 UI prefabs to identical current native graphs."""
import hashlib
import json
import re
import struct
import subprocess

from bind_current_region_label_graphs import pointers
from bind_current_unchanged_map14_prefab_graphs import graph
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource

SELECTION = {
    'assets/reference/demon-result-native-source-manifest.json': ('ItemAwardIcon', 'ItemIconDefault', 'ExtraGetGo', 'CenterHintContent'),
    'assets/reference/home-avatar-native-source-manifest.json': ('PublicPlayerIconHome',),
    'assets/reference/home-top-bar-native-source-manifest.json': ('TopBarManager', 'PublicTopBar', 'MoneyUI'),
    'assets/reference/partner-gift-controller-source-manifest.json': ('ItemIconDefault', 'ItemIconNpcGift', 'CenterHintContent', 'ReduceDot', 'Upgrade'),
    'assets/reference/partner-profile-native-source-manifest.json': ('GotObj',),
}
OLD_ROOT = '.tools/source-packages/cloud/runtime/202610291150884/DefaultPackage/'
RECEIPT = 'assets/reference/current-884-shared-ui-prefabs-source-manifest.json'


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

    source = OfficialSource()
    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, record in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == record['decoded_sha256']
    metadata = (source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata)) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    outputs, loaded, bundles = [], {}, {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        for history_path, names in SELECTION.items():
            history = json.loads(read(history_path))
            assert history['manifest'] == '884_156692'
            wanted = [r for r in history['native_recovery']['prefabs'] if r['name'] in names]
            assert len(wanted) == len(names) and {r['name'] for r in wanted} == set(names)
            for row in wanted:
                previous = row['originalSource']
                assert previous['manifest'] == history['manifest']
                old_path = OLD_ROOT + previous['bundle_hash'] + '.bundle'
                raw = read(old_path)
                assert sha(raw) == previous.get('raw_sha256', previous.get('bundle_sha256'))
                assert len(raw) == previous.get('raw_size', previous.get('bundle_size'))
                if old_path not in loaded:
                    loaded[old_path] = UnityPy.load(Apk.decode(raw))
                old, = [o for o in loaded[old_path].objects if str(o.path_id) == previous['path_id']]
                current, = [o for o in apk.objects(previous['bundle']) if str(o.path_id) == previous['path_id']]
                assert row['originalRoot'].lower() == old.assets_file.name.lower() + ':' + str(old.path_id)
                assert old.assets_file.name.lower() == current.assets_file.name.lower()
                before, after = graph(old), graph(current)
                assert before == after, row['name']
                old_external = [e.path for e in old.assets_file.externals]
                new_external = [e.path for e in current.assets_file.externals]
                changed = [i + 1 for i in range(max(len(old_external), len(new_external)))
                    if (old_external[i] if i < len(old_external) else None) != (new_external[i] if i < len(new_external) else None)]
                decoded = []
                for pid in after:
                    obj = current.assets_file.objects[int(pid)]
                    if not any(struct.pack('<i', i) in obj.get_raw_data() for i in changed):
                        continue
                    fields = schemas.read(obj) if obj.type.name == 'MonoBehaviour' else obj.read_typetree(check_read=True)
                    used = [p for p in pointers(fields) if p['m_PathID'] and p['m_FileID'] in changed]
                    assert not used, ('Changed external reference is used', row['name'], pid, used)
                    decoded.append(dict(path_id=pid, type=obj.type.name))
                path, = [p for p in history['installed_output_sha256'] if p.endswith('/' + row['name'] + '.prefab')]
                payload, meta = read(path), read(path + '.meta')
                assert matches(payload, history['installed_output_sha256'][path])
                assert matches(meta, history['installed_output_sha256'][path + '.meta'])
                guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
                assert guid == history['roots'][row['name']]['guid']
                bundles[old_path] = dict(sha256=sha(raw), source=previous)
                outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta), guid=guid,
                    historical_receipt=history_path, source=apk.provenance(current), original_root=row['originalRoot'],
                    native_objects=after, previous_external=old_external, current_external=new_external,
                    changed_external_indices=changed, fully_decoded_candidates=decoded))
    assert len(outputs) == sum(map(len, SELECTION.values())) == len({r['path'] for r in outputs})
    for path in ('scripts/bind_current_884_shared_ui_prefabs.py', 'scripts/bind_current_region_label_graphs.py',
                 'scripts/bind_current_unchanged_map14_prefab_graphs.py', 'scripts/current_component_schemas.py',
                 'scripts/current_native_apk.py', 'scripts/official_apk.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    receipt = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        historical_bundles=bundles, outputs=outputs,
        operation='Bind selected existing UI prefabs only when all native hierarchy objects are identical and typed pointer decoding excludes use of changed external table indices. Preserve the authenticated installed projections and GUIDs; external assets and other prefabs have separate provenance.')
    (ROOT / RECEIPT).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Bound current unchanged shared UI prefabs:', len(outputs), flush=True)


if __name__ == '__main__':
    main()
