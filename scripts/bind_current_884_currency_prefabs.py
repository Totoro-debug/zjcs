"""Bind two existing aliased currency prefabs to identical current native graphs."""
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

HISTORY = 'assets/reference/home-currency-windows-native-source-manifest.json'
OLD = '.tools/source-packages/cloud/runtime/202610291150884/DefaultPackage/bfd713c764b26e98f41207e65a768801.bundle'
BASE = 'unity/Assets/Official/Home/UI/CurrencyWindows/HomeCurrency'
RECEIPT = 'assets/reference/home-currency-current-prefabs-source-manifest.json'
NAMES = ('ItemIconDefault', 'CenterHintContent')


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
    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, record in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == record['decoded_sha256']
    metadata = (source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata)) == code['metadata_sha256']
    schemas, raw = CurrentSchemas(managed), read(OLD)
    old_env = UnityPy.load(Apk.decode(raw))
    wanted = [r for r in history['native_recovery']['prefabs'] if r['name'] in NAMES]
    assert len(wanted) == 2 and {r['name'] for r in wanted} == set(NAMES)
    outputs = []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        for row in wanted:
            original = row['originalSource']
            assert original['manifest'] == history['manifest'] and OLD.endswith(original['bundle_hash'] + '.bundle')
            assert sha(raw) == original['raw_sha256'] and len(raw) == original['raw_size']
            old, = [o for o in old_env.objects if str(o.path_id) == original['path_id']]
            current, = [o for o in apk.objects(original['bundle']) if str(o.path_id) == original['path_id']]
            assert row['originalRoot'].lower() == old.assets_file.name.lower() + ':' + str(old.path_id)
            assert old.assets_file.name.lower() == current.assets_file.name.lower()
            before, after = graph(old), graph(current)
            assert before == after
            a = [e.path for e in old.assets_file.externals]
            b = [e.path for e in current.assets_file.externals]
            changed = [i + 1 for i in range(max(len(a), len(b)))
                if (a[i] if i < len(a) else None) != (b[i] if i < len(b) else None)]
            decoded = []
            for pid in after:
                obj = current.assets_file.objects[int(pid)]
                if not any(struct.pack('<i', i) in obj.get_raw_data() for i in changed):
                    continue
                fields = schemas.read(obj) if obj.type.name == 'MonoBehaviour' else obj.read_typetree(check_read=True)
                used = [p for p in pointers(fields) if p['m_PathID'] and p['m_FileID'] in changed]
                assert not used, ('Changed native external reference is used', row['name'], pid, used)
                decoded.append(dict(path_id=pid, type=obj.type.name))
            path = BASE + row['name'] + '.prefab'
            payload, meta = read(path), read(path + '.meta')
            assert matches(payload, history['installed_output_sha256'][path])
            assert matches(meta, history['installed_output_sha256'][path + '.meta'])
            guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
            assert guid == history['roots']['HomeCurrency' + row['name']]['guid']
            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta), guid=guid,
                source=apk.provenance(current), original_root=row['originalRoot'], native_objects=after,
                previous_external=a, current_external=b, changed_external_indices=changed,
                fully_decoded_candidates=decoded))
    for path in ('scripts/bind_current_884_currency_prefabs.py', 'scripts/bind_current_region_label_graphs.py',
                 'scripts/bind_current_unchanged_map14_prefab_graphs.py', 'scripts/current_component_schemas.py',
                 'scripts/current_native_apk.py', 'scripts/official_apk.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    receipt = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        operation='Bind the two already installed currency prefab projections to identical current native hierarchies. The changed external reference indices are excluded by typed pointer inspection. Preserve the local aliases, GUIDs and importer; referenced resources and currency rules retain separate provenance.')
    (ROOT / RECEIPT).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Bound current unchanged currency prefabs:', len(outputs), flush=True)


if __name__ == '__main__':
    main()
