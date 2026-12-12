"""Stage existing Map11 placed monster and exploration meshes from the selected current native source."""
from official_source import current_version
import argparse
from copy import deepcopy
import json
from pathlib import Path
import subprocess

from official_apk import ROOT
from official_source import OfficialSource
from current_native_apk import CurrentNativeApk
from refresh_current_map12_existing_geometry import Projection, projected_batches
from prepare_unity_map12_coordinates import geometry_bytes
from map10_geometry import decode, version
from bind_current_minimap_prefab_graphs import sha

PREFIX = 'unity/Assets/Official/World/Map/11/'
SOURCE = 'assets/reference/official-map/current-map12-remaining-static-geometry-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-map11-placed-monster-explore-geometry-source-manifest.json'
IDS = ('53448d79add8e41b', '79b0394a29577a75', '6648bdffb91288e0')
PNG_RECEIPTS = ('assets/reference/current-png-sprites-source-manifest.json',
    'assets/reference/current-ui-png-images-source-manifest.json', 'assets/reference/current-png-textures-source-manifest.json')
CATALOGS = (PREFIX + 'map11-entities.json', PREFIX + 'Resources/Map11/Entities/catalog.json')

def check_work(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    return work

def stage(work):
    work = check_work(work)
    folder = work / 'map11-placed-monster-explore-geometry-stage'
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
    proof = json.loads(read(SOURCE))
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    pngs = []
    for name in PNG_RECEIPTS:
        data = json.loads(read(name))
        assert data['manifest'] == source.version and data['apk_sha256'] == source.apk_sha256
        pngs.extend(dict(r, receipt=name) for r in data['outputs'] if r['path'].startswith('unity/Assets/Official/World/Map/12/Resources/Map12/Textures/') and r['path'].endswith('.png'))
    pngs = list({r['path']:r for r in pngs}.values())
    outputs, models, images = [], [], {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        projection = Projection(apk, pngs, read)
        for model_id in IDS:
            model, = [m for m in proof['models'] if m['model_id'] == model_id and not m['native_coordinates']]
            reference = f'unity/Assets/Official/World/Map/12/Resources/Map12/EntityGeometry/{model_id}.geom.bytes'
            raw = read(reference)
            selected = {r['metadata']['texture'] for r in decode(raw, version(raw))}
            native = projection.model(model['model_path'], selected, include_spine=True)
            assert [r['sources'] for r in native['batches']] == model['batches']
            before = deepcopy(native['batches'])
            for row in before: row['sources']['unorm8'] = False
            assert geometry_bytes(projected_batches(before, False)) == raw
            payload = geometry_bytes(projected_batches(native['batches'], False))
            path = PREFIX + f'Resources/Map11/EntityGeometry/{model_id}.geom.bytes'
            old, meta = read(path), read(path + '.meta')
            old_batches, current_batches = decode(old, version(old)), decode(payload, version(payload))
            assert version(old) == version(payload) and len(old_batches) == len(current_batches) == len(native['batches'])
            assert all(set(a['metadata']) == set(b['metadata']) for a, b in zip(old_batches, current_batches))
            target = folder / 'staged' / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
            outputs.append(dict(path=path, model_id=model_id, model_path=model['model_path'],
                previous_sha256=sha(old), sha256=sha(payload), meta_sha256=sha(meta), batches=len(native['batches'])))
            models.append(model)
        read(apk.native_union_identity['path'])
        objects, png_bindings = projection.objects, projection.used_pngs
        for path, binding in png_bindings.items():
            target = PREFIX + 'Resources/Map11/Textures/' + Path(path).name
            assert sha(read(target)) == binding['sha256']
            images[target] = dict(sha256=binding['sha256'], current_source=path, native=binding['current_native'])
    consumers = []
    for path in CATALOGS:
        raw, meta = read(path), read(path + '.meta')
        catalog = json.loads(raw)
        updated = raw
        for row in outputs:
            model, = [m for m in catalog['models'] if m['modelId'] == row['model_id']]
            assert any(e['modelPath'] == model['modelPath'] for e in catalog['entities'])
            record = catalog['geometryFiles'][row['model_id']]
            assert record['sha256'] == row['previous_sha256'] and record['batchCount'] == row['batches']
            previous, current = record['source'].encode(), ('Assets/Prefabs/' + row['model_path'] + '.prefab').encode()
            assert updated.count(previous) == updated.count(row['previous_sha256'].encode()) == 1
            updated = updated.replace(previous, current).replace(row['previous_sha256'].encode(), row['sha256'].encode())
            record['source'], record['sha256'] = current.decode(), row['sha256']
        updated = updated.replace(b'\r\n', b'\n')
        assert json.loads(updated) == catalog
        target = folder / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(updated)
        consumers.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(updated), meta_sha256=sha(meta)))
    for path in ('official-source.json', 'scripts/prepare_current_map11_placed_monster_explore_geometry.py',
                 'scripts/refresh_current_map12_existing_geometry.py', 'scripts/prepare_unity_map12_coordinates.py',
                 'scripts/map10_geometry.py', 'scripts/current_native_apk.py', 'scripts/official_apk.py'):
        read(path)
    for path, expected in inputs.items():
        assert sha((ROOT / path).read_bytes()) == expected, path
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, format_changed=False,
        source_receipt=SOURCE, models=models, native_objects=objects, png_bindings=png_bindings,
        installed_textures=images, outputs=outputs, consumers=consumers,
        operation='Rebuild only the two existing Map11 placed monster and exploration meshes from current native objects and already installed images. Decode native UNorm8 vertex colors; preserve coordinate projection, metadata GUIDs, resource paths and separately sourced Spine animation. Synchronize only their existing geometry catalog records.')
    (folder / 'plan.json').write_bytes((json.dumps(plan, ensure_ascii=False, indent=2, sort_keys=True)+'\n').encode())
    print('Staged current existing Map11 placed monster and exploration meshes:', len(outputs))

def install(work):
    work = check_work(work)
    folder = work / 'map11-placed-monster-explore-geometry-stage'
    plan = json.loads((folder / 'plan.json').read_bytes())
    assert plan['manifest'] == current_version() and not plan['format_changed'] and not (ROOT / RECEIPT).exists()
    for path, expected in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == expected, ('Input changed', path)
    for row in plan['outputs'] + plan['consumers']:
        path = row['path']
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256']
        staged = (folder / 'staged' / path).read_bytes()
        assert sha(staged) == row['sha256']
    for row in plan['outputs'] + plan['consumers']:
        (ROOT / row['path']).write_bytes((folder / 'staged' / row['path']).read_bytes())
    (ROOT / RECEIPT).write_bytes((folder / 'plan.json').read_bytes())
    print('Installed current existing Map11 placed monster and exploration meshes:', len(plan['outputs']))

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    if args.install:
        install(args.work)
    else:
        stage(args.work)
