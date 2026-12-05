"""Refresh the installed ElementDoor native snapshot and its existing runtime projection."""
import argparse
import json
import os
from pathlib import Path
import subprocess

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records
from official_source import ROOT, OfficialSource
from refresh_current_home_tip_graph_snapshots import formats
from refresh_current_home_tip_source_objects import encode, sha
from stage_current_npc_skeleton_data import schema_inputs
from UnityPy.classes.PPtr import PPtr

RECEIPT = 'assets/reference/npc-assistance/current-roadblock-tip-graph-source-manifest.json'
HISTORY = 'assets/reference/npc-assistance/roadblock-supplements-source-manifest.json'
SNAPSHOT = 'unity/Assets/Official/World/Map/14/UI/Roadblock/element-door-graph.json'
RUNTIME = 'unity/Assets/Game/Resources/Map14/UI/roadblock-tip-graph.json'
TYPES = ['TipDotCommonNode', 'TipDotMapStageConPropStandardCondtionNode', 'TipDotMapWorldStageStateCondtionNode']


def managed(row):
    fields = row['fields']
    rid = fields['TipDotNode']['rid']
    result, = [r for r in fields['references']['RefIds'] if r['rid'] == rid]
    return result


def field_records(snapshot):
    result = {'graph': dict(type='TipDotGraph', fields=snapshot['fields'])}
    result.update({str(index): dict(type=managed(row)['type']['class'], fields=row['fields'])
        for index, row in enumerate(snapshot['nodes'])})
    return result


def projection(snapshot, version):
    nodes = snapshot['nodes']
    assert [managed(r)['type']['class'] for r in nodes] == TYPES
    assert snapshot['fields']['Type'] == 1 and snapshot['fields']['Scope'] == 2
    connections = nodes[0]['fields']['ports']['values'][1]['connections']
    assert [str(r['node']['m_PathID']) for r in connections] == [r['source']['path_id'] for r in nodes[1:]]
    result = dict(manifest=version)
    for name, row in zip(('root', 'property', 'stage'), nodes):
        preset = dict(row['fields']['PresetData'])
        for key in ('NeedAllShow', 'IsRoot', 'IsReverse'):
            preset[key] = bool(preset[key])
        result[name] = preset
    result['targetState'] = managed(nodes[2])['data']['TargetState']
    return result


def stage(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    os.utime(work, None)
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent graph input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    previous = {path: read(path) for path in (SNAPSHOT, RUNTIME)}
    metadata = {path: read(path + '.meta') for path in previous}
    for path, raw in previous.items():
        assert any(r[0] == path and r[1] == sha(raw) for r in records(history)), path
    before = json.loads(previous[SNAPSHOT])
    old_runtime = json.loads(previous[RUNTIME])
    assert projection(before, before['manifest']) == old_runtime
    schemas = CurrentSchemas()
    for row in schema_inputs(source):
        assert sha(read(row['path'])) == row['sha256']
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        graph = apk.asset('defaultpackage_assets_scriptableconfig_tipdotgraphassets_map_world.bundle', '/ElementDoor.asset')
        fields = schemas.read(graph)
        nodes = []
        for pointer in fields['nodes']:
            obj = PPtr(**pointer, assetsfile=graph.assets_file).deref()
            nodes.append(dict(source=apk.provenance(obj), fields=schemas.read(obj), payloadSha256=sha(obj.get_raw_data())))
        snapshot = dict(manifest=source.version, source=apk.provenance(graph), fields=fields, nodes=nodes)
        runtime = projection(snapshot, source.version)
        assert formats(field_records(before)) == formats(field_records(snapshot)), 'Changed native graph field formats require Unity validation'
        for old, new in zip(before['nodes'], nodes):
            old_data, new_data = managed(old)['data'], managed(new)['data']
            assert {k: v for k, v in old_data.items() if k != 'TargetState'} == {
                k: v for k, v in new_data.items() if k != 'TargetState'}, 'Changed condition parameters require runtime adapter review'
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
        graph_proof = dict(source=apk.provenance(graph), object_sha256=sha(graph.get_raw_data()),
            nodes=[{k: v for k, v in r.items() if k != 'fields'} for r in nodes])
    outputs = []
    for path, value in ((SNAPSHOT, snapshot), (RUNTIME, runtime)):
        payload = encode(value)
        if b'\r\n' in previous[path]:
            payload = payload.replace(b'\n', b'\r\n')
        staged = work / 'staged' / path
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(payload)
        outputs.append(dict(path=path, previous_sha256=sha(previous[path]), sha256=sha(payload),
            meta_sha256=sha(metadata[path]), format_change=False))
        inputs.pop(path)
    for helper in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                   'scripts/official_apk.py', 'scripts/official_unity_schema.py', 'scripts/stage_current_npc_skeleton_data.py',
                   'scripts/refresh_current_home_tip_graph_snapshots.py', 'scripts/refresh_current_home_tip_source_objects.py',
                   'scripts/inventory_resource_source_versions.py', Path(__file__).relative_to(ROOT).as_posix()):
        read(helper)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        graph=graph_proof, schemas=schemas.records,
        operation='Replace only the existing ElementDoor native JSON snapshot and its existing runtime projection. Decode the actual current graph and its three referenced nodes, retain the root/property/stage connection contract, project every preset and target state, and preserve asset GUIDs. Require unchanged native/managed field formats and unchanged unprojected condition parameters; otherwise require separate runtime review and Unity validation. Same-format direct replacement; no unused graph conversion or old payload backups.')
    (work / 'roadblock-tip-graph-plan.json').write_bytes(encode(proof))
    print('Staged current ElementDoor graph resources:', len(outputs), 'nodes:', len(nodes), flush=True)


def install(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    proof = json.loads((work / 'roadblock-tip-graph-plan.json').read_bytes())
    source = OfficialSource()
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in proof['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    for row in proof['outputs']:
        path = row['path']
        assert not row['format_change'] and path not in dirty and path + '.meta' not in dirty
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha((work / 'staged' / path).read_bytes()) == row['sha256']
    for row in proof['outputs']:
        (ROOT / row['path']).write_bytes((work / 'staged' / row['path']).read_bytes())
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Installed current ElementDoor graph resources:', len(proof['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else stage)(args.work.resolve())
