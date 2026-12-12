"""Reuse already installed current shared chest meshes for existing Map10 placements."""
from official_source import current_version
import argparse
import json
from pathlib import Path
import subprocess

from official_apk import ROOT
from official_source import OfficialSource
from map10_geometry import decode, version
from bind_current_minimap_prefab_graphs import sha

PREFIX10 = 'unity/Assets/Official/World/Map/10/'
PREFIX11 = 'unity/Assets/Official/World/Map/11/'
SOURCES = ('assets/reference/official-map/current-common-chest-geometry-source-manifest.json',
           'assets/reference/official-map/current-map11-other-chests-source-manifest.json')
RECEIPT = 'assets/reference/official-map/current-map10-shared-chest-geometry-source-manifest.json'
IDS = ('2d64a80891c52ea2', 'ba8a3cc39739e1ca', '5d73e6a49ded0406')
CATALOGS = (PREFIX10 + 'map10-entities.json', PREFIX10 + 'Resources/Map10/Entities/catalog.json')

def checked_work(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    return work

def stage(work):
    work = checked_work(work)
    folder = work / 'map10-shared-chests-stage'
    assert not folder.exists() and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}
    def read(path):
        assert path not in dirty, ('Concurrent input change', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw
    source = OfficialSource()
    assert source.version == current_version()
    proofs = [json.loads(read(p)) for p in SOURCES]
    assert all(p['manifest'] == source.version and p['apk_sha256'] == source.apk_sha256 for p in proofs)
    catalog = json.loads(read(CATALOGS[0]))
    outputs, textures = [], {}
    for model_id in IDS:
        matches = [(p, r) for p in proofs for r in p['outputs'] if Path(r['path']).name == model_id + '.geom.bytes']
        assert len(matches) == 1
        proof, row = matches[0]
        source_path = row['path']
        assert source_path.startswith(PREFIX11)
        payload = read(source_path)
        assert sha(payload) == row['sha256'] and sha(read(source_path + '.meta')) == row['meta_sha256']
        target = PREFIX10 + 'Resources/Map10/EntityGeometry/' + model_id + '.geom.bytes'
        old, meta = read(target), read(target + '.meta')
        assert sha(old) == row['previous_sha256']
        before, after = decode(old, version(old)), decode(payload, version(payload))
        assert version(old) == version(payload) and len(before) == len(after) == 2
        assert all(set(a['metadata']) == set(b['metadata']) for a, b in zip(before, after))
        model, = [m for m in catalog['models'] if m['modelId'] == model_id]
        model_path = model['modelPath']
        assert model['geometryResource'] == 'Map10/EntityGeometry/' + model_id + '.geom'
        placements = [e['placementId'] for e in catalog['entities'] if e.get('modelPath') == model_path]
        assert placements
        for batch in after:
            name = Path(batch['metadata']['texture']).name
            current_png = PREFIX11 + 'Resources/Map11/Textures/' + name
            target_png = PREFIX10 + 'Resources/Map10/Textures/' + name
            binding = proof['installed_textures'][current_png]
            assert sha(read(current_png)) == sha(read(target_png)) == binding['sha256']
            textures[target_png] = dict(sha256=binding['sha256'], current_source=current_png)
        output = folder / 'staged' / target
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(payload)
        outputs.append(dict(path=target, model_id=model_id, model_path=model_path, placements=placements,
            current_source=source_path, previous_sha256=sha(old), sha256=sha(payload), meta_sha256=sha(meta), batches=2))
    consumers = []
    for path in CATALOGS:
        raw, meta = read(path), read(path + '.meta')
        data = json.loads(raw)
        updated = raw
        for row in outputs:
            entry = data['geometryFiles'][row['model_id']]
            assert entry['sha256'] == row['previous_sha256'] and entry['batchCount'] == row['batches']
            old_source = entry['source'].encode()
            new_source = ('Assets/Prefabs/' + row['model_path'] + '.prefab').encode()
            assert updated.count(old_source) == updated.count(row['previous_sha256'].encode()) == 1
            updated = updated.replace(old_source, new_source).replace(row['previous_sha256'].encode(), row['sha256'].encode())
            entry['source'], entry['sha256'] = new_source.decode(), row['sha256']
        updated = updated.replace(b'\r\n', b'\n')
        assert json.loads(updated) == data
        target = folder / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(updated)
        consumers.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(updated), meta_sha256=sha(meta)))
    for path in ('official-source.json', 'scripts/map10_geometry.py', 'scripts/bind_current_map10_shared_chest_geometry.py'):
        read(path)
    for path, expected in inputs.items():
        assert sha((ROOT / path).read_bytes()) == expected, path
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        source_receipts=SOURCES, format_changed=False, outputs=outputs, consumers=consumers, textures=textures,
        operation='Reuse the three already installed current shared chest meshes only for existing Map10 placements after proving the original mesh payloads, binary format and installed texture bytes match their independently authenticated Map11 counterparts. Preserve existing coordinates, metadata GUIDs and separately sourced Spine animation; synchronize only their existing geometry catalog records.')
    (folder / 'plan.json').write_bytes((json.dumps(plan, ensure_ascii=False, indent=2, sort_keys=True)+'\n').encode())
    print('Staged existing Map10 shared chest meshes:', len(outputs))

def install(work):
    work = checked_work(work)
    folder = work / 'map10-shared-chests-stage'
    plan = json.loads((folder / 'plan.json').read_bytes())
    assert plan['manifest'] == current_version() and not plan['format_changed'] and not (ROOT / RECEIPT).exists()
    for path, expected in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == expected, ('Input changed', path)
    for row in plan['outputs'] + plan['consumers']:
        path = row['path']
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha((folder / 'staged' / path).read_bytes()) == row['sha256']
    for row in plan['outputs'] + plan['consumers']:
        (ROOT / row['path']).write_bytes((folder / 'staged' / row['path']).read_bytes())
    (ROOT / RECEIPT).write_bytes((folder / 'plan.json').read_bytes())
    print('Installed existing Map10 shared chest meshes:', len(plan['outputs']))

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else stage)(args.work)
