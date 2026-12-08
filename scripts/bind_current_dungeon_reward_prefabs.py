"""Bind installed daily dungeon reward prefabs to current official object graphs."""
import argparse
import hashlib
import json
import re
import struct
import subprocess
from pathlib import Path

from bind_current_region_label_graphs import pointers
from bind_current_884_shifted_ui_prefabs import canonical
from bind_current_unchanged_map14_prefab_graphs import graph
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT, UnityPy
from official_source import OfficialSource

HISTORY = 'assets/reference/dungeon-ui/884_156692/daily-dungeon-result-ui-source-manifest.json'
RECEIPT = 'assets/reference/dungeon-ui/current-reward-prefab-graphs-source-manifest.json'
NAMES = tuple('playable_dailydungeon_reward_' + suffix for suffix in ('drop_normal', 'surprisedrop_gold', 'surprisedrop_orange', 'surprisedrop_purple'))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert RECEIPT not in dirty
    inputs = {}

    def read(path):
        assert path not in dirty or path == 'scripts/bind_current_dungeon_reward_prefabs.py', ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692'
    rows = [r for r in history['runtime_prefabs'] if Path(r['path']).stem in NAMES]
    assert {Path(r['path']).stem for r in rows} == set(NAMES) and len(rows) == len(NAMES)
    wanted = {Path(r['path']).stem: r for r in rows}
    bundle_name = 'defaultpackage_assets_prefabs_ui_fight_gameendpaneldailydungeon.bundle'
    origin, = [r['source'] for r in history['native_roots'] if r['bundle'] == bundle_name]
    bundle = dict(name=bundle_name, path='.tools/source-packages/extracted/' + bundle_name,
                  sha256=origin['bundle_sha256'])
    raw = read(bundle['path'])
    assert sha(raw) == bundle['sha256'] and len(raw) == origin['bundle_size']
    assert hashlib.md5(raw).hexdigest() == origin['bundle_hash']
    env = UnityPy.load(raw)
    old = {}
    for obj in env.objects:
        if obj.type.name == 'GameObject' and obj.peek_name() in wanted:
            path = wanted[obj.peek_name()]['path']
            assert path not in old
            old[path] = (bundle, obj)
    assert set(old) == {r['path'] for r in rows}
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = cache / 'inputs/Managed'
    for name, record in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == record['decoded_sha256']
    metadata = (source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata)) == code['metadata_sha256']
    schemas, outputs = CurrentSchemas(managed), []
    with CurrentNativeApk(cache, source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        for row in rows:
            path = row['path']
            payload, meta = read(path), read(path + '.meta')
            assert row['sha256'] in (sha(payload), sha(payload.replace(b'\r\n', b'\n')))
            guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
            assert guid == row['guid']
            bundle, before = old[path]
            after, = [o for o in apk.objects(bundle['name']) if o.path_id == before.path_id]
            assert before.assets_file.name.lower() == after.assets_file.name.lower()
            old_graph, new_graph = graph(before), graph(after)
            assert set(old_graph) == set(new_graph), path
            a = [e.path for e in before.assets_file.externals]
            b = [e.path for e in after.assets_file.externals]
            changed = [i + 1 for i in range(max(len(a), len(b)))
                       if (a[i] if i < len(a) else None) != (b[i] if i < len(b) else None)]
            decoded, normalized = [], []
            for pid in new_graph:
                before_obj = before.assets_file.objects[int(pid)]
                obj = after.assets_file.objects[int(pid)]
                assert before_obj.type.name == obj.type.name
                if old_graph[pid] != new_graph[pid]:
                    old_fields = schemas.read(before_obj) if obj.type.name == 'MonoBehaviour' else before_obj.read_typetree(check_read=True)
                    new_fields = schemas.read(obj) if obj.type.name == 'MonoBehaviour' else obj.read_typetree(check_read=True)
                    assert canonical(old_fields, a) == canonical(new_fields, b), (path, pid)
                    normalized.append(dict(path_id=pid, previous=old_graph[pid], current=new_graph[pid]))
                    continue
                if not any(struct.pack('<i', i) in obj.get_raw_data() for i in changed):
                    continue
                fields = schemas.read(obj) if obj.type.name == 'MonoBehaviour' else obj.read_typetree(check_read=True)
                for pointer in pointers(fields):
                    file_id, path_id = pointer['m_FileID'], pointer['m_PathID']
                    if path_id and file_id in changed:
                        assert file_id <= len(a) and file_id <= len(b) and a[file_id-1].lower() == b[file_id-1].lower(), (path, pid)
                decoded.append(dict(path_id=pid, type=obj.type.name))

            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta), guid=guid,
                                historical_source=dict(bundle=bundle, source=row['source'],
                                                       cab=before.assets_file.name, path_id=str(before.path_id)),
                                source=apk.provenance(after), native_objects=new_graph,
                                previous_external=a, current_external=b, changed_external_indices=changed,
                                normalized_reference_changes=normalized, fully_decoded_candidates=decoded))
    for name in ('scripts/bind_current_dungeon_reward_prefabs.py', 'scripts/bind_current_884_shifted_ui_prefabs.py', 'scripts/bind_current_region_label_graphs.py',
                 'scripts/bind_current_unchanged_map14_prefab_graphs.py', 'scripts/current_component_schemas.py',
                 'scripts/current_native_apk.py', 'scripts/official_apk.py'):
        read(name)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
                  operation='Bind installed same-format dungeon UI prefabs to current official native graphs after resolving external reference table changes; preserve installed payloads and metadata. Referenced assets retain separate provenance.')
    (ROOT / RECEIPT).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Bound', len(outputs), 'unchanged dungeon UI prefab graphs.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work)
