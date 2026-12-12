"""Bind already placed map geometry to the selected current native renderers."""
from official_source import current_version
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess

from PIL import Image

from official_apk import ROOT
from official_source import OfficialSource
from current_native_apk import CurrentNativeApk
from current_component_schemas import CurrentSchemas
from refresh_current_map12_state_geometry import official_switches, switches, state_overrides
from stage_current_npc_skeleton_data import schema_inputs
from refresh_current_map12_existing_geometry import Projection, projected_batches
from prepare_unity_map12_coordinates import geometry_bytes
from map10_geometry import decode, version
from bind_current_minimap_prefab_graphs import sha

MODELS = {11: ('5eb8a2703cf58e74', 'd87b1e8c5b82b382', 'e549bea109adefa3')}
PNG_RECEIPTS = ('assets/reference/current-png-sprites-source-manifest.json',
    'assets/reference/current-ui-png-images-source-manifest.json', 'assets/reference/current-png-textures-source-manifest.json')
RECEIPT = 'assets/reference/official-map/current-map11-placed-state-geometry-source-manifest.json'


def checked(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    return work


def stage(work):
    folder = checked(work) / 'current-map11-placed-state-geometry-stage'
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
    pngs = []
    for name in PNG_RECEIPTS:
        receipt = json.loads(read(name))
        assert receipt['manifest'] == source.version and receipt['apk_sha256'] == source.apk_sha256
        pngs.extend(dict(row, receipt=name) for row in receipt['outputs']
                    if '/World/Map/' in row['path'] and row['path'].endswith('.png'))
    pngs = list({row['path']: row for row in pngs}.values())
    folder.mkdir()
    implementations = official_switches(folder, read, source)
    schemas = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
    for row in schema_inputs(source):
        assert sha(read(row['path'])) == row['sha256']
    outputs, consumers, images, objects, model_switches = [], [], {}, {}, []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for number, model_ids in MODELS.items():
            prefix = f'unity/Assets/Official/World/Map/{number}/'
            catalogs = (prefix + f'map{number}-entities.json', prefix + f'Resources/Map{number}/Entities/catalog.json')
            original_catalog = json.loads(read(catalogs[0]))

            class ExistingProjection(Projection):
                def png(self, obj, selected):
                    try:
                        return super().png(obj, selected)
                    except AssertionError:
                        candidates = [uri for uri in selected if Path(uri).name.startswith(obj.peek_name() + '-')]
                        if obj.type.name not in ('Texture2D', 'Sprite') or len(candidates) != 1:
                            raise
                        uri, = candidates
                        path = prefix + f'Resources/Map{number}/Textures/' + Path(uri).name
                        raw = read(path)
                        meta = read(path + '.meta')
                        with Image.open(ROOT / path) as image:
                            existing = image.convert('RGBA')
                        current = obj.read().image.convert('RGBA')
                        assert existing.size == current.size and existing.tobytes() == current.tobytes(), path
                        key = self.record(obj)
                        images[path] = dict(sha256=sha(raw), meta_sha256=sha(meta), native=key,
                                            rgba_sha256=sha(current.tobytes()), size=list(current.size))
                        return uri, dict(width=current.width, height=current.height)

            projection = ExistingProjection(apk, pngs, read)
            map_outputs = []
            for model_id in model_ids:
                model, = [m for m in original_catalog['models'] if m['modelId'] == model_id]
                assert any(e['modelPath'] == model['modelPath'] for e in original_catalog['entities'])
                switch = switches(apk, schemas, projection, model['modelPath'])
                model_switches.append(dict(model_id=model_id, model_path=model['modelPath'], switch=switch))
                states = [state['state'] for state in model['states']]
                assert len(states) == len(set(states))
                for state in [None, *states]:
                    suffix = '' if state is None else '-state-' + str(state)
                    geometry_id = model_id + suffix
                    path = prefix + f'Resources/Map{number}/EntityGeometry/{geometry_id}.geom.bytes'
                    raw, meta = read(path), read(path + '.meta')
                    old = decode(raw, version(raw))
                    selected = {batch['metadata']['texture'] for batch in old}
                    overrides = None if state is None else state_overrides(switch['configs'], state)
                    native = projection.model(model['modelPath'], selected, include_spine=True, active_overrides=overrides)
                    assert any(batch['sources'].get('unorm8') for batch in native['batches'])
                    payload = geometry_bytes(projected_batches(native['batches'], False))
                    current = decode(payload, version(payload))
                    expected = model['geometryBatchCount'] if state is None else next(r['geometryBatchCount'] for r in model['states'] if r['state'] == state)
                    assert version(raw) == version(payload) and len(old) == len(current) == expected
                    assert Counter(b['metadata']['texture'] for b in old) == Counter(b['metadata']['texture'] for b in current)
                    assert all(set(batch['metadata']) == set(old[0]['metadata']) for batch in current)
                    target = folder / 'staged' / path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(payload)
                    row = dict(path=path, model_id=model_id, geometry_id=geometry_id, state=state,
                               model_path=model['modelPath'], previous_sha256=sha(raw), sha256=sha(payload),
                               meta_sha256=sha(meta), batches=len(current),
                               native_batches=[batch['sources'] for batch in native['batches']])
                    outputs.append(row)
                    map_outputs.append(row)
            for path, binding in projection.used_pngs.items():
                local = prefix + f'Resources/Map{number}/Textures/' + Path(path).name
                assert sha(read(local)) == binding['sha256']
                images[local] = dict(sha256=binding['sha256'], source=path, native=binding['current_native'])
            objects.update(projection.objects)
            for path in catalogs:
                raw, meta = read(path), read(path + '.meta')
                catalog, updated = json.loads(raw), raw
                for row in map_outputs:
                    model, = [m for m in catalog['models'] if m['modelId'] == row['model_id']]
                    assert any(e['modelPath'] == model['modelPath'] for e in catalog['entities'])
                    record = catalog['geometryFiles'][row['geometry_id']]
                    assert record['sha256'] == row['previous_sha256'] and record['batchCount'] == row['batches']
                    previous = record['source'].encode()
                    current = ('Assets/Prefabs/' + row['model_path'] + '.prefab').encode()
                    matches = list(re.finditer(rb'"' + row['geometry_id'].encode() + rb'"\s*:\s*\{[^}]*\}', updated))
                    assert len(matches) == 1
                    match, = matches
                    section = match.group()
                    assert section.count(previous) == section.count(row['previous_sha256'].encode()) == 1
                    section = section.replace(previous, current).replace(row['previous_sha256'].encode(), row['sha256'].encode())
                    updated = updated[:match.start()] + section + updated[match.end():]
                    record['source'], record['sha256'] = current.decode(), row['sha256']
                updated = updated.replace(b'\r\n', b'\n')
                assert json.loads(updated) == catalog
                target = folder / 'staged' / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(updated)
                consumers.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(updated), meta_sha256=sha(meta)))
        read(apk.native_union_identity['path'])
    for path in ('official-source.json', 'scripts/prepare_current_map11_placed_state_geometry.py',
                 'scripts/refresh_current_map12_existing_geometry.py', 'scripts/prepare_unity_map12_coordinates.py',
                 'scripts/map10_geometry.py', 'scripts/current_native_apk.py', 'scripts/official_apk.py',
                 'scripts/refresh_current_map12_state_geometry.py', 'scripts/current_component_schemas.py',
                 'scripts/stage_current_npc_skeleton_data.py'):
        read(path)
    assert all(sha((ROOT / path).read_bytes()) == digest for path, digest in inputs.items())
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        format_changed=False, native_objects=objects, installed_textures=images, outputs=outputs, consumers=consumers,
        model_switches=model_switches, state_implementation=implementations, schemas=schemas.records,
        operation='Rebuild only existing placed Map11 state meshes from current native renderers and current official state switches. Reuse existing images proven equal to current native pixels, preserve ZJMAP001 and metadata identities, and update only corresponding geometry catalog records.')
    (folder / 'plan.json').write_bytes((json.dumps(plan, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode())
    print('Staged placed current state geometry:', len(outputs))


def install(work):
    folder = checked(work) / 'current-map11-placed-state-geometry-stage'
    plan = json.loads((folder / 'plan.json').read_bytes())
    assert plan['manifest'] == current_version() and not plan['format_changed'] and not (ROOT / RECEIPT).exists()
    for path, expected in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == expected, ('Input changed', path)
    for row in plan['outputs'] + plan['consumers']:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha((folder / 'staged' / row['path']).read_bytes()) == row['sha256']
    for row in plan['outputs'] + plan['consumers']:
        (ROOT / row['path']).write_bytes((folder / 'staged' / row['path']).read_bytes())
    (ROOT / RECEIPT).write_bytes((folder / 'plan.json').read_bytes())
    print('Installed placed current state geometry:', len(plan['outputs']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else stage)(args.work)
