"""Stage the already installed common chest geometry from the selected official source."""
from official_source import current_version
import argparse
from copy import deepcopy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
from official_source import OfficialSource
from current_native_apk import CurrentNativeApk
from refresh_current_map12_existing_geometry import Projection, projected_batches
from prepare_unity_map12_coordinates import geometry_bytes
from map10_geometry import decode, version
from bind_current_minimap_prefab_graphs import sha

MODEL = '5d73e6a49ded0406'
MODEL_PATH = 'Map/Common/EntityDisplaysWorldBonusExplore/8202_view'
SOURCE_RECEIPT = 'assets/reference/official-map/current-map12-remaining-static-geometry-source-manifest.json'
OUT_RECEIPT = 'assets/reference/official-map/current-common-chest-geometry-source-manifest.json'
PNG_RECEIPTS = ['assets/reference/current-png-sprites-source-manifest.json', 'assets/reference/current-ui-png-images-source-manifest.json', 'assets/reference/current-png-textures-source-manifest.json']

def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    target_root = work / 'current-common-chest-install'
    assert not target_root.exists() and not (ROOT / OUT_RECEIPT).exists()
    inputs = {}
    def read(path):
        data = (ROOT / path).read_bytes()
        inputs[path] = sha(data)
        return data
    source = OfficialSource()
    assert source.version == current_version()
    receipt = json.loads(read(SOURCE_RECEIPT))
    assert receipt['manifest'] == source.version and receipt['apk_sha256'] == source.apk_sha256
    model = next(x for x in receipt['models'] if x['model_id'] == MODEL and not x['native_coordinates'])
    pngs = []
    for name in PNG_RECEIPTS:
        proof = json.loads(read(name))
        assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
        pngs.extend(dict(row, receipt=name) for row in proof['outputs'] if row['path'].startswith('unity/Assets/Official/World/Map/12/Resources/Map12/Textures/') and row['path'].endswith('.png'))
    pngs = list({row['path']: row for row in pngs}.values())
    current_path = f'unity/Assets/Official/World/Map/12/Resources/Map12/EntityGeometry/{MODEL}.geom.bytes'
    current = read(current_path)
    selected = {b['metadata']['texture'] for b in decode(current, version(current))}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        projection = Projection(apk, pngs, read)
        native = projection.model(MODEL_PATH, selected, include_spine=True)
        assert [r['sources'] for r in native['batches']] == model['batches']
        previous = deepcopy(native['batches'])
        for batch in previous:
            batch['sources']['unorm8'] = False
        assert geometry_bytes(projected_batches(previous, False)) == current
        rows = projected_batches(native['batches'], False)
        for row, batch in zip(rows, native['batches']):
            if batch['sources'].get('unorm8'):
                assert all(0 <= v <= 255 and v == int(v) for v in batch['colors'])
                assert row['colors'] == [v / 255 for v in batch['colors']]
        payload = geometry_bytes(rows)
        objects, png_bindings = projection.objects, projection.used_pngs
        read(apk.native_union_identity['path'])
    outputs, consumers, textures = [], [], {}
    for number in (11,):
        prefix = f'unity/Assets/Official/World/Map/{number}/'
        path = prefix + f'Resources/Map{number}/EntityGeometry/{MODEL}.geom.bytes'
        old, meta = read(path), read(path+'.meta')
        assert len(decode(old, version(old))) == len(rows) == 2
        for current_png, binding in png_bindings.items():
            name = Path(current_png).name
            target_png = prefix + f'Resources/Map{number}/Textures/' + name
            assert sha(read(target_png)) == binding['sha256']
            textures[target_png] = dict(sha256=binding['sha256'], source=current_png, native=binding['current_native'])
        outputs.append(dict(path=path, previous_sha256=sha(old), sha256=sha(payload), meta_sha256=sha(meta)))
        target = target_root / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        for suffix in (f'map{number}-entities.json', f'Resources/Map{number}/Entities/catalog.json'):
            name = prefix + suffix
            raw, meta = read(name), read(name+'.meta')
            data = json.loads(raw)
            record = data['geometryFiles'][MODEL]
            assert record['sha256'] == sha(old) and record['batchCount'] == len(rows)
            before = record['source'].encode()
            assert raw.count(before) == raw.count(sha(old).encode()) == 1
            updated = raw.replace(sha(old).encode(), sha(payload).encode()).replace(before, ('Assets/Prefabs/' + MODEL_PATH + '.prefab').encode()).replace(b'\r\n', b'\n')
            data['geometryFiles'][MODEL]['sha256'] = sha(payload)
            data['geometryFiles'][MODEL]['source'] = 'Assets/Prefabs/' + MODEL_PATH + '.prefab'
            assert json.loads(updated) == data
            dest = target_root / 'staged' / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(updated)
            consumers.append(dict(path=name, previous_sha256=sha(raw), sha256=sha(updated), meta_sha256=sha(meta)))
    for path in ('official-source.json', 'scripts/refresh_current_map12_existing_geometry.py',
                 'scripts/prepare_unity_map12_coordinates.py', 'scripts/map10_geometry.py',
                 'scripts/current_native_apk.py', 'scripts/official_apk.py',
                 'scripts/prepare_current_common_chest_geometry.py'):
        read(path)
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, model=model,
        source_receipt=SOURCE_RECEIPT, inputs=inputs, native_objects=objects, png_bindings=png_bindings,
        installed_textures=textures, outputs=outputs, consumers=consumers,
        operation='Rebuild only the installed Map11 common chest geometry from the current native prefab, renderer, mesh, material, Sprite and installed current images. Decode the native UNorm8 vertex color channel into Unity float colors. Keep the existing map coordinates, resource paths, metadata GUIDs and animation ownership; update only the corresponding geometry file records.')
    (target_root / 'plan.json').write_text(json.dumps(plan, ensure_ascii=False, indent=2, sort_keys=True)+'\n', encoding='utf8')
    print('Staged', len(outputs), 'existing geometry resources', sha(payload))


def install(work, map11_result):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    target_root = work / 'current-common-chest-install'
    plan = json.loads((target_root / 'plan.json').read_bytes())
    assert plan['manifest'] == current_version() and not (ROOT / OUT_RECEIPT).exists()
    for result, screens in ((map11_result, ('map-11-common-switch.png', 'map-11-region-fog-cold.png')),):
        result = result.resolve()
        assert result.is_relative_to(work) and result.is_dir()
        assert (result / 'passed.txt').is_file() and not (result / 'failed.txt').exists()
        assert all((result / name).is_file() for name in screens)
    for path, digest in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Input changed', path)
    for row in plan['outputs'] + plan['consumers']:
        path = row['path']
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha((target_root / 'staged' / path).read_bytes()) == row['sha256']
        tested = (work / 'source' / path).read_bytes()
        staged = (target_root / 'staged' / path).read_bytes()
        assert (json.loads(tested) == json.loads(staged) if path.endswith('.json') else tested == staged), ('Tested candidate differs', path)
    for row in plan['outputs'] + plan['consumers']:
        (ROOT / row['path']).write_bytes((target_root / 'staged' / row['path']).read_bytes())
    (ROOT / OUT_RECEIPT).write_bytes((target_root / 'plan.json').read_bytes())
    print('Installed', len(plan['outputs']), 'existing current chest geometry resources')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    parser.add_argument('--map11-result', type=Path)
    args = parser.parse_args()
    if args.install:
        assert args.map11_result
        install(args.work, args.map11_result)
    else:
        stage(args.work)
