"""Refresh only installed Map12 stateful geometry from current managed-reference switches."""
from official_source import current_version
import argparse
from copy import deepcopy
import json
import locale
from pathlib import Path
import re
import struct
import subprocess

from UnityPy.classes.PPtr import PPtr

from official_apk import ROOT
from official_source import OfficialSource
from current_native_apk import CurrentNativeApk
from current_component_schemas import CurrentSchemas
from refresh_current_map12_existing_geometry import PREFIX, CATALOGS, Projection, projected_batches, encode
from prepare_unity_map12_coordinates import geometry_bytes
from map10_geometry import decode, version
from bind_current_minimap_prefab_graphs import sha


RECEIPT = 'assets/reference/official-map/current-map12-state-model-geometry-source-manifest.json'
STATIC = 'assets/reference/official-map/current-map12-static-model-geometry-source-manifest.json'


def official_switches(work, read, source):
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    code = json.loads(read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    dotnet = '.tools/dotnet/dotnet.exe'
    ilspy = '.tools/ilspycmd/tools/net10.0/any/ilspycmd.dll'
    read(dotnet)
    read(ilspy)
    result = []
    for assembly, name, expected in (
        ('Framework.dll', 'StateGameObjectConfig', ('list = item.GameObjects;', 'break;',
            'list == null || !list.Contains(gameObject)', 'gameObject.SetActive(value: false);', 'item3.SetActive(value: true);')),
        ('Framework.dll', 'StateSwitcher`1', ('foreach (IStateConfig mStateConfig in mStateConfigs)', 'mStateConfig.SetState(state);')),
        ('Assembly-CSharp.dll', 'ECWorldStageView', ('public StateSwitcher<int> StageSwitcher;', 'StageSwitcher.SetState(mWorldStageComponent.State);'))):
        path = (managed / assembly).relative_to(ROOT).as_posix()
        assert sha(read(path)) == code['assemblies'][assembly]['decoded_sha256']
        command = [str(ROOT / dotnet), str(ROOT / ilspy), '-t', name, '-r', str(managed), str(ROOT / path)]
        completed = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        encoding = 'utf-8-sig'
        try:
            text = completed.stdout.decode(encoding)
        except UnicodeDecodeError:
            encoding = locale.getpreferredencoding(False)
            text = completed.stdout.decode(encoding)
        text = text.replace('\r\n', '\n')
        assert all(piece in text for piece in expected), ('Review current state implementation', name)
        (work / (name.replace('`', '_') + '.cs')).write_text(text, 'utf8')
        result.append(dict(assembly=path, type=name, decompiler_output_encoding=encoding, decompiled_sha256=sha(text.encode()),
            scope='Read directly from the pinned current assembly with the recorded static decompiler; no game assembly execution'))
    return result


def switches(apk, schemas, projection, model_path):
    parts = ('Prefabs/' + model_path).split('/')
    bundle = next('defaultpackage_assets_' + '_'.join(parts[:n]).lower() + '.bundle'
        for n in range(len(parts) - 1, 0, -1)
        if 'defaultpackage_assets_' + '_'.join(parts[:n]).lower() + '.bundle' in apk.index)
    root = apk.asset(bundle, 'Assets/Prefabs/' + model_path + '.prefab')
    hierarchy = {}

    def visit(obj, parent):
        key = projection.record(obj)
        value = obj.read()
        path = parent + '/' + value.m_Name
        hierarchy[key] = path
        transform, = [p.component.deref() for p in value.m_Component if p.component.type.name in ('Transform', 'RectTransform')]
        projection.record(transform)
        for child in transform.read().m_Children:
            visit(child.read().m_GameObject.deref(), path)

    visit(root, '')
    found = []
    for pointer in root.read().m_Component:
        obj = pointer.component.deref()
        if obj.type.name != 'MonoBehaviour':
            continue
        if obj.read(check_read=False).m_Script.read().m_ClassName != 'ECViewDriver':
            continue
        driver_key = projection.record(obj)
        fields = schemas.read(obj)
        assert fields['references']['version'] == 2
        references = {row['rid']: row for row in fields['references']['RefIds']}
        assert len(references) == len(fields['references']['RefIds'])
        for link in fields['mECViews']:
            view = references.get(link['rid'])
            if not view or view['type']['class'] != 'ECWorldStageView':
                continue
            configs = []
            for ref in view['data']['StageSwitcher']['mStateConfigs']:
                config = references[ref['rid']]
                assert config['type'] == dict(asm='Framework', ns='', **{'class': 'StateGameObjectConfig'}), config['type']
                groups = []
                for row in config['data']['mStateGameObjectData']['GoConfig']:
                    targets = []
                    for target in row['GameObjects']:
                        assert target['m_PathID'], 'Original switch contains a null GameObject'
                        go = PPtr(**target, assetsfile=obj.assets_file).deref()
                        assert go.type.name == 'GameObject'
                        key = projection.record(go)
                        assert key in hierarchy, 'Switch target is outside its current prefab hierarchy'
                        targets.append(dict(current_native=key, path=hierarchy[key]))
                    groups.append(dict(state=row['State']['mValue'], targets=targets))
                configs.append(dict(rid=ref['rid'], groups=groups))
            found.append(dict(driver=driver_key, view_rid=link['rid'], current_fields=fields, configs=configs))
    assert len(found) == 1, ('One actual world-stage switch required', model_path, len(found))
    return found[0]


def state_overrides(configs, state):
    """Mirror current StateGameObjectConfig.SetState in its serialized config order."""
    result = {}
    for config in configs:
        groups = config['groups']
        selected = next((row['targets'] for row in groups if row['state'] == state), None)
        selected_keys = None if selected is None else {r['current_native'] for r in selected}
        for row in groups:
            if row['state'] == state:
                continue
            for target in row['targets']:
                key = target['current_native']
                if selected_keys is None or key not in selected_keys:
                    result[key] = False
        if selected is not None:
            for target in selected:
                result[target['current_native']] = True
    return result


def stage(work):
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, pending, models, writes = {}, [], [], [], {}

    def read(path):
        assert path not in dirty, ('Concurrent state geometry edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    assert json.loads(read('official-source.json'))['active'] == source.version == current_version()
    history = json.loads(read('assets/reference/official-map/map12-unity-source-manifest.json'))
    coordinate = json.loads(read('assets/reference/official-map/map12-coordinate-source-manifest.json'))
    static = json.loads(read(STATIC))
    assert static['manifest'] == source.version and static['apk_sha256'] == source.apk_sha256
    known = {r['path']: r['sha256'] for r in history['outputs']}
    known.update(coordinate['outputs'])
    known.update({r['path']: r['sha256'] for r in static['outputs']})
    basis = json.loads(read('assets/reference/official-map/current-region-label-native-graphs-source-manifest.json'))
    assert basis['manifest'] == source.version and basis['apk_sha256'] == source.apk_sha256
    for path, digest in basis['inputs'].items():
        if path.endswith(('.dll', '/code-manifest.json', '/global-metadata.dat')):
            assert sha(read(path)) == digest
    implementations = official_switches(work, read, source)
    schemas = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
    originals = {path: read(path) for path in CATALOGS}
    catalogs = {path: json.loads(raw) for path, raw in originals.items()}
    pngs = []
    for path in ('assets/reference/current-png-sprites-source-manifest.json', 'assets/reference/current-ui-png-images-source-manifest.json',
                 'assets/reference/current-png-textures-source-manifest.json'):
        proof = json.loads(read(path))
        assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
        pngs.extend(dict(r, receipt=path) for r in proof['outputs'] if r['path'].startswith(PREFIX + 'Resources/Map12/Textures/') and r['path'].endswith('.png'))
    selected_models = [m for m in catalogs[CATALOGS[0]]['models'] if m.get('states')]
    assert len(selected_models) == 30
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        projection = Projection(apk, pngs, read)
        for model in selected_models:
            try:
                switch = switches(apk, schemas, projection, model['modelPath'])
                stem = model['modelId']
                states = [r['state'] for r in model['states']]
                assert len(states) == len(set(states))
                model_result = dict(model_id=stem, model_path=model['modelPath'], switch=switch, projections=[])
                for state in [None, *states]:
                    suffix = '' if state is None else '-state-' + str(state)
                    overrides = None if state is None else state_overrides(switch['configs'], state)
                    for native in (False, True):
                        folder = 'NativeGeometry' if native else 'EntityGeometry'
                        path = PREFIX + 'Resources/Map12/' + folder + '/' + stem + suffix + '.geom.bytes'
                        exists = path in known and (ROOT / path).is_file()
                        if state is None and not exists:
                            continue
                        try:
                            raw = read(path) if exists else None
                            if exists:
                                assert sha(raw) == known[path], ('State geometry preimage changed', path)
                            old = decode(raw, version(raw)) if raw is not None and len(raw) > 12 else []
                            selected = {r['metadata']['texture'] for r in old}
                            current = projection.model(model['modelPath'], selected, include_spine=not native, active_overrides=overrides)
                            batches = projected_batches(current['batches'], native)
                            if not exists and not batches:
                                model_result['projections'].append(dict(state=state, native_coordinates=native, path=None, batches=0))
                                continue
                            assert exists or state in states, 'Only dependencies of existing state selections may be added'
                            payload = raw if not batches and raw is not None and len(raw) == 12 else geometry_bytes(batches)
                            assert (not batches and len(payload) == 12) or len(decode(payload, version(payload))) == len(batches)
                            dependency = None
                            if exists:
                                meta = read(path + '.meta')
                            else:
                                assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
                                template = next((p + '.meta' for p in known if p.startswith(PREFIX + 'Resources/Map12/' + folder + '/') and (ROOT / (p + '.meta')).is_file()))
                                meta = read(template)
                                identity = sha(('zjcs-current-map12-state-geometry:' + path).encode())[:32]
                                meta, count = re.subn(rb'(?m)^guid: [a-f0-9]{32}', b'guid: ' + identity.encode(), meta)
                                assert count == 1
                                writes[path + '.meta'] = meta
                                dependency = dict(template=template, reason='Current visible geometry required by an already installed model/state selection')
                            writes[path] = payload
                            row = dict(path=path, previous_sha256=sha(raw) if raw is not None else None, sha256=sha(payload),
                                meta_sha256=sha(meta), model_id=stem, model_path=model['modelPath'], state=state,
                                native_coordinates=native, batches=len(batches), required_dependency=dependency,
                                format='Existing ZJMAP001 float32 geometry/UV/color and uint32 index fields, including the existing empty-packet case; current serialized state targets and existing coordinate conventions')
                            outputs.append(row)
                            inputs.pop(path, None)
                            model_result['projections'].append(dict(state=state, native_coordinates=native, path=path, batches=len(batches),
                                active_overrides=overrides, sources=[r['sources'] for r in current['batches']]))
                        except (AssertionError, KeyError, ValueError, StopIteration, NotImplementedError) as error:
                            pending.append(dict(path=path, model_path=model['modelPath'], state=state, native_coordinates=native, reason=str(error)))
                models.append(model_result)
                print('Staged state model:', model['modelPath'], len(model_result['projections']), 'projections', flush=True)
            except (AssertionError, KeyError, ValueError, StopIteration, NotImplementedError) as error:
                pending.append(dict(model_path=model['modelPath'], reason=str(error)))
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
        native_objects, png_bindings = projection.objects, projection.used_pngs
    consumers = []
    output_index = {r['path']: r for r in outputs}
    assert len(output_index) == len(outputs)
    model_index = {m['model_id']: m for m in models}
    for path, catalog in catalogs.items():
        before = deepcopy(catalog)
        native = 'native-' in Path(path).name or Path(path).name == 'native-catalog.json'
        touched = []
        for model in catalog['models']:
            current = model_index.get(model['modelId'])
            if current is None:
                continue
            variants = {r['state']: r for r in model['states']}
            for row in current['projections']:
                state = row['state']
                if row['native_coordinates'] == native:
                    target = model if state is None else variants[state]
                    target['geometryBatchCount'] = row['batches']
                    target['geometryResource'] = row['path'].removeprefix(PREFIX + 'Resources/').removesuffix('.bytes') if row['batches'] else None
                    touched.append(dict(model_id=model['modelId'], state=state))
                if not row['native_coordinates'] and row['path']:
                    key = model['modelId'] + ('' if state is None else '-state-' + str(state))
                    target = catalog['geometryFiles'][key]
                    target.update(batchCount=row['batches'], sha256=output_index[row['path']]['sha256'],
                        source='Assets/Prefabs/' + model['modelPath'] + '.prefab')
            if native:
                model['geometryBatchCount'] = next((v['geometryBatchCount'] for v in model['states'] if v['state'] == 0), 0)
        required = {r['metadata']['texture'] for row in outputs if row['native_coordinates'] == native and row['batches']
            for r in decode(writes[row['path']], row['batches'])}
        if required - set(catalog['textureUris']):
            catalog['textureUris'] = sorted(set(catalog['textureUris']) | required)
        payload = originals[path] if before == catalog else encode(catalog)
        if payload != originals[path] and b'\r\n' in originals[path]:
            payload = payload.replace(b'\n', b'\r\n')
        writes[path] = payload
        consumers.append(dict(installed_path=path, previous_sha256=sha(originals[path]), installed_sha256=sha(payload),
            meta_sha256=sha(read(path + '.meta')), models=touched,
            scope='Only existing state geometry counts/resources, file identities/current prefab addresses and necessary installed texture URI entries; static model changes and other entity/story/Spine fields are preserved'))
        inputs.pop(path)
    for name in ('refresh_current_map12_state_geometry.py', 'refresh_current_map12_existing_geometry.py', 'prepare_unity_map12_coordinates.py',
                 'map10_geometry.py', 'current_native_apk.py', 'official_apk.py', 'current_component_schemas.py', 'official_unity_schema.py'):
        inputs['scripts/' + name] = sha((ROOT / 'scripts' / name).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs + consumers:
        path = row.get('path', row.get('installed_path'))
        if row['previous_sha256'] is None:
            assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
        else:
            assert sha((ROOT / path).read_bytes()) == row['previous_sha256'], path
            assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256'], path
    for path, payload in writes.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        partial_consumers=consumers, official_implementations=implementations, native_objects=native_objects,
        models=models, png_bindings=png_bindings, schemas=schemas.records, pending=pending,
        operation='Replace only installed stateful model geometry and dependencies required by their existing state selections. Read actual current ECViewDriver managed references and StageSwitcher configuration order; mirror first-match selection, nonselected target deactivation and selected target activation from current Framework/client assemblies. Preserve existing geometry/JSON formats, paths/GUIDs, coordinate conventions and separate Spine handling. Undefined states disable all switched objects while persistent nodes retain native activation. Same formats require no runtime validation; no unused model, state or image is converted.')
    (work / 'map12-state-geometry-plan.json').write_bytes(encode(result))
    print('Staged state geometry:', len(outputs), 'changed:', sum(r['sha256'] != r['previous_sha256'] for r in outputs), 'pending:', len(pending), flush=True)


def install(work):
    assert not (ROOT / RECEIPT).exists()
    raw = (work / 'map12-state-geometry-plan.json').read_bytes()
    plan = json.loads(raw)
    for path, digest in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in plan['outputs'] + plan['partial_consumers']:
        path = row.get('path', row.get('installed_path'))
        if row['previous_sha256'] is None:
            assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
            assert sha((work / 'staged' / (path + '.meta')).read_bytes()) == row['meta_sha256']
        else:
            assert sha((ROOT / path).read_bytes()) == row['previous_sha256'], path
            assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256'], path
        assert sha((work / 'staged' / path).read_bytes()) == row.get('sha256', row.get('installed_sha256')), path
    for row in plan['outputs'] + plan['partial_consumers']:
        path = row.get('path', row.get('installed_path'))
        if row['previous_sha256'] != row.get('sha256', row.get('installed_sha256')):
            (ROOT / path).write_bytes((work / 'staged' / path).read_bytes())
        if row['previous_sha256'] is None:
            (ROOT / (path + '.meta')).write_bytes((work / 'staged' / (path + '.meta')).read_bytes())
    (ROOT / RECEIPT).write_bytes(raw)
    print('Installed current state geometry:', len(plan['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    work = args.work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    install(work) if args.install else stage(work)
