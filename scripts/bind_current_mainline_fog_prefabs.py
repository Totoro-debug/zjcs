"""Bind existing map fog subtrees with identical current native graphs and references."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import requests
from bind_current_884_shifted_ui_prefabs import canonical
from bind_current_unchanged_map14_prefab_graphs import graph
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import sha
from official_apk import Apk, UnityPy
from official_source import ROOT, OfficialSource
from prepare_current_partner_native import documents

HISTORY = 'assets/reference/official-map/mainline-grid-fog-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-mainline-fog-prefabs-source-manifest.json'


def bind(work):
    assert work.resolve().parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    source, schemas = OfficialSource(), CurrentSchemas()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, historical_bundles = {}, [], []

    def read(path):
        assert path not in dirty, ('Concurrent fog input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    previous = json.loads(read(HISTORY))
    assert previous['manifest'] == '884_156692'
    installed = {r['path']: r['sha256'] for r in previous['outputs']}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        for item in previous['maps']:
            if not item.get('prefab'):
                continue
            path = item['prefab']
            raw, meta = read(path), read(path + '.meta')
            assert installed[path] in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))
            assert installed[path + '.meta'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n')))
            origin = item['root']
            cached = ROOT / '.tools/source-packages/cloud/DefaultPackage' / (origin['bundle_hash'] + '.bundle')
            if cached.exists():
                historical = cached.read_bytes()
            else:
                cached = work / (origin['bundle_hash'] + '.bundle')
                if cached.exists():
                    historical = cached.read_bytes()
                else:
                    response = requests.get(origin['url'], timeout=(15, 60))
                    response.raise_for_status()
                    historical = response.content
                    assert sha(historical) == origin['bundle_sha256']
                    cached.write_bytes(historical)
            assert sha(historical) == origin['bundle_sha256']
            assert hashlib.md5(historical).hexdigest() == origin['bundle_hash'] and len(historical) == origin['bundle_size']
            old_env = UnityPy.load(Apk.decode(historical))
            old = {str(o.path_id): o for o in old_env.objects}
            new = {str(o.path_id): o for o in apk.objects(origin['bundle'])}
            recorded = [r for r in previous['objects'] if r.get('mapClassId') == item['mapClassId']]
            root = next(r for r in recorded if r['type'] == 'GameObject')
            root_id = root['source']['path_id']
            before, after = graph(old[root_id]), graph(new[root_id])
            assert before == after == {r['source']['path_id']: dict(type=r['type'], sha256=r['object_sha256']) for r in recorded}
            local = documents(raw.decode('utf8').replace('\r\n', '\n'))
            assert set(local) == {int(pid) for pid in after}
            assert all(list(local[int(pid)]) == [row['type']] for pid, row in after.items())
            old_external = [e.path for e in old[root_id].assets_file.externals]
            new_external = [e.path for e in new[root_id].assets_file.externals]
            for pid in after:
                obj = new[pid]
                fields = schemas.read(obj) if obj.type.name == 'MonoBehaviour' else obj.read_typetree(check_read=True)
                assert canonical(fields, old_external) == canonical(fields, new_external), (path, pid)
            historical_bundles.append(dict(source=origin, sha256=sha(historical), size=len(historical)))
            outputs.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta),
                mapClassId=item['mapClassId'], source=apk.provenance(new[root_id]),
                native_objects=after, previous_external=old_external, current_external=new_external))
            print('Current identical fog subtree:', item['mapClassId'], len(after), flush=True)
    for name in ('official-source.json', 'scripts/bind_current_mainline_fog_prefabs.py',
                 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                 'scripts/bind_current_884_shifted_ui_prefabs.py', 'scripts/bind_current_unchanged_map14_prefab_graphs.py'):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, format_changed=False,
        inputs=inputs, outputs=outputs, historical_bundles=historical_bundles, schemas=schemas.records,
        operation='Bind only installed map fog subtree prefabs to current complete native objects. Authenticate historical bundles and installed outputs, compare every native object byte and full hierarchy, and resolve all typed external references through each ordered table. Preserve existing parent detachment, file IDs, metadata and loading paths. Same content and format need no runtime validation. Shared material, sprite, texture and shader payloads and runtime implementation retain separate provenance; maps without an installed fog subtree are not converted.')
    (ROOT / RECEIPT).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work)
