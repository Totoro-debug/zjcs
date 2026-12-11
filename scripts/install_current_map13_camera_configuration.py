"""Rebuild only the existing camera settings and controller field projections."""
import argparse
from collections import defaultdict
from copy import deepcopy
import json
from pathlib import Path

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from home_native_cache_verification import code_receipt_matches
from install_current_map13_flag_data import clean_yaml
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from official_source import OfficialSource
from refresh_current_minimap_resource_configuration import layout


RECEIPT = 'assets/reference/official-map/current-map13-camera-configuration-source-manifest.json'
PREFIX = 'unity/Assets/Game/Resources/Map13/Native/'
BOOLEAN_FIELDS = {'Horizontal', 'Vertical', 'Inertia', 'UseMultipleRectangleBorders', 'AllowViewMissTarget',
                  'm_ShowDebugText', 'm_ShowCameraFrustum', 'm_IgnoreTimeScale'}


def typed(value):
    if isinstance(value, dict):
        return {key: bool(child) if key in BOOLEAN_FIELDS else typed(child) for key, child in value.items()}
    if isinstance(value, list):
        return [typed(child) for child in value]
    return value


def stage(work, removal_path):
    assert work.parent == (ROOT / 'output/validation').resolve() and not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    removal = json.loads(removal_path.read_bytes())
    assert removal['manifest'] == source.version
    scope = {r['path']: r for r in removal['removal'] if r['kind'] == 'obsolete_payload'}
    history = json.loads(historical(removal['head'], 'unity/Assets/Official/World/Map/13/Source/world-camera.json'))
    identities = {r['identity']: r for r in history['objects']}
    inputs, staged, outputs, originals = {}, {}, [], []
    cache = source.prepared_path / 'native-conversion'
    checkpoint_path = cache / 'native-export-source-manifest.json'
    checkpoint_raw = checkpoint_path.read_bytes()
    checkpoint = json.loads(checkpoint_raw)
    assert checkpoint['manifest'] == source.version
    inputs[checkpoint_path.relative_to(ROOT).as_posix()] = sha(checkpoint_raw)
    code = source.prepared_path / 'code-manifest.json'
    assert code_receipt_matches(code, checkpoint['code_manifest_sha256'], source.version)
    inputs[code.relative_to(ROOT).as_posix()] = sha(code.read_bytes())
    schema = CurrentSchemas(cache / 'inputs/Managed')
    with CurrentNativeApk(cache, source.version) as apk:
        assert apk.native_union_identity['sha256'] == checkpoint['input_manifest_sha256']
        loaded = {}

        def current(identity):
            locator = identities[identity]
            bundle = locator['source']['bundle']
            if bundle not in loaded:
                loaded[bundle] = {str(obj.path_id): obj for obj in apk.objects(bundle)}
            obj = loaded[bundle][locator['source']['path_id']]
            assert obj.type.name == 'MonoBehaviour'
            fields = schema.read(obj)
            originals.append(dict(local_identity=identity, source=apk.provenance(obj),
                object_sha256=sha(obj.get_raw_data()), fields=fields))
            return fields

        for filename in ('camera-settings.json', 'camera-controller-bindings.json'):
            path = PREFIX + filename
            assert path in scope and not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
            old = historical(removal['head'], path)
            if sha(old) != scope[path]['sha256']:
                old = old.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            assert sha(old) == scope[path]['sha256']
            previous = json.loads(old)
            if filename == 'camera-settings.json':
                fields = current(history['settings'])
                value = typed({key: child for key, child in fields.items() if not key.startswith('m_')})
            else:
                value = deepcopy(previous)
                value['manifest'] = source.version
                for record in value['records']:
                    fields = current(record['identity'])
                    fields = {key: child for key, child in fields.items()
                        if key not in {'m_GameObject', 'm_Script', 'm_Name', 'm_Enabled'}
                        and not (isinstance(child, dict) and child.keys() == {'m_FileID', 'm_PathID'})}
                    a, b = defaultdict(set), defaultdict(set)
                    layout(json.loads(record['fieldsJson']), a)
                    layout(typed(fields), b)
                    assert a == b, ('Controller field format changed', record['type'], set(b) - set(a), set(a) - set(b))
                    record['fieldsJson'] = json.dumps(typed(fields), ensure_ascii=False, separators=(',', ':'))
            a, b = defaultdict(set), defaultdict(set)
            layout(previous, a)
            layout(value, b)
            assert a == b, ('Camera JSON format changed', path)
            payload = encode(value)
            meta = clean_yaml(historical(removal['head'], path + '.meta'))
            staged[path], staged[path + '.meta'] = payload, meta
            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta),
                format='Same complete camera runtime projection field layout; direct replacement'))
    staged[RECEIPT] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], originals=originals, outputs=outputs,
        operation='Rebuild only existing camera settings and controller serialized projections from complete current native fields; retain selected controllers, local identities, nested PPtrs and JSON layouts, with the established native boolean representation'))
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs,
        outputs={p: sha(raw) for p, raw in staged.items()})))
    print('Staged existing camera runtime configuration:', len(outputs))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install'))
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--removal-plan', type=Path)
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.work.resolve(), args.removal_plan.resolve())
    else:
        install(args.work.resolve())
