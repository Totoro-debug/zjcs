"""Recover complete original Home action and player decision graph connections."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path

from UnityPy.classes import PPtr
from official_apk import Apk, ROOT
from official_manifest import read_asset_manifest
from current_component_schemas import CurrentSchemas
from official_source import OfficialSource
from validation_workspace import validation_root

PAYLOAD = ROOT/'unity/Assets/Game/Resources/Home/ActorGraphs/catalog.json'
RECEIPT = ROOT/'assets/reference/home-actor-graphs-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def validate_payload(payload):
    if payload['player_decision_graph'] not in payload['graphs']:
        raise ValueError('Missing original player decision graph')
    links = 0
    for graph_id, item in payload['graphs'].items():
        nodes = {node['fields']['NodeId']: node for node in item['nodes']}
        if len(nodes) != len(item['nodes']):
            raise ValueError('Duplicate original node ids: ' + graph_id)
        root = 'ActionRootNode' if item['graph_type'] == 'HomeActionGraph' else 'DecisionRootNode'
        if sum(node['node_type'] == root for node in nodes.values()) != 1:
            raise ValueError('Original graph requires its unique typed root: ' + graph_id)
        for node_id, node in nodes.items():
            names = [port['_fieldName'] for port in node['ports']]
            if len(names) != len(set(names)):
                raise ValueError('Duplicate original port names: ' + graph_id)
            for port in node['ports']:
                for link in port['connections']:
                    target = nodes[link['node_id']]
                    other, = [value for value in target['ports'] if value['_fieldName'] == link['field_name']]
                    if not any(value['node_id'] == node_id and value['field_name'] == port['_fieldName']
                        for value in other['connections']) or other['_direction'] == port['_direction']:
                        raise ValueError('Broken original reciprocal graph connection: ' + graph_id)
                    links += 1
            for name, kind in (('AnimationClip', 'AnimationClip'), ('PlayablePrefab', 'GameObject')):
                value = node['fields'].get(name)
                if isinstance(value, dict) and 'resource' in value:
                    resource = payload['resources'][value['resource']]
                    if resource['kind'] != kind:
                        raise ValueError('Original graph resource type differs: ' + value['resource'])
    return links


def prepare(stage):
    stage = Path(stage).resolve()
    if stage == validation_root() or not stage.is_relative_to(validation_root()) or not stage.is_dir():
        raise ValueError('Select an existing isolated validation session')
    records, source_types, graphs, references = {}, set(), {}, {}
    with Apk.current() as apk:
        if apk.version != current_version():
            raise ValueError('Use the selected current Home graphs')
        code = apk.source.prepared_path / 'official-code'
        schemas = CurrentSchemas()
        assets = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage'))
        rows = [row for row in assets if row['path'].startswith('Assets/ScriptableConfig/HomeSystem/ActionGraph/')]

        def key(obj):
            return obj.assets_file.name + ':' + str(obj.path_id)

        def record(obj):
            identity = key(obj)
            records[identity] = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()))
            return identity

        def read(obj):
            record(obj)
            script = obj.read(check_read=False).m_Script.read()
            kind = script.m_ClassName
            source_types.add((script.m_Namespace + '/' if script.m_Namespace else '') + kind)
            return kind, schemas.read(obj)

        def resolve(owner, fields):
            return PPtr(**fields, assetsfile=owner.assets_file).deref()

        def graph(graph_id, obj, path):
            kind, fields = read(obj)
            if kind not in ('HomeActionGraph', 'HomeDecisionGraph'):
                raise ValueError('Original graph type differs: ' + kind)
            raw_nodes = []
            ids = {}
            for pointer in fields['nodes']:
                node = resolve(obj, pointer)
                node_type, node_fields = read(node)
                node_id = node_fields['NodeId']
                if node_id in ids.values():
                    raise ValueError('Original graph has duplicate node ids: ' + path)
                ids[key(node)] = node_id
                raw_nodes.append((node, node_type, node_fields))
            nodes = []
            for node, node_type, node_fields in raw_nodes:
                ports = []
                for value in node_fields.pop('ports')['values']:
                    port = {name: item for name, item in value.items() if name not in ('_node', 'connections')}
                    port['connections'] = []
                    for connection in value['connections']:
                        if not connection['node']['m_PathID']:
                            continue
                        target = key(resolve(node, connection['node']))
                        if target not in ids:
                            raise ValueError('Original graph connection leaves its graph: ' + path)
                        port['connections'].append(dict(node_id=ids[target], field_name=connection['fieldName'],
                            reroute_points=connection['reroutePoints']))
                    ports.append(port)
                node_fields.pop('graph', None)
                for field_name in ('AnimationClip', 'PlayablePrefab'):
                    pointer = node_fields.get(field_name)
                    if isinstance(pointer, dict) and pointer.get('m_PathID'):
                        resource = resolve(node, pointer)
                        identity = record(resource)
                        references[identity] = dict(kind=resource.type.name,
                            name=resource.read(check_read=False).m_Name, source=apk.provenance(resource))
                        node_fields[field_name] = dict(resource=identity)
                nodes.append(dict(node_type=node_type, fields=node_fields, ports=ports))
            graphs[graph_id] = dict(name=fields['m_Name'], graph_type=kind, source_path=path, nodes=nodes)

        for row in rows:
            matches = {key(ptr.deref()): ptr.deref() for path, ptr in apk.container(row['bundle'])
                if path.lower() == row['path'].lower() and ptr.deref().type.name == 'MonoBehaviour'
                and ptr.deref().read(check_read=False).m_Script.read().m_ClassName == 'HomeActionGraph'}
            obj, = matches.values()
            graph(row['guid'], obj, row['path'])
        manager, = [obj for obj in apk.objects('defaultpackage_assets_scenes_main.bundle')
            if obj.type.name == 'MonoBehaviour' and obj.read(check_read=False).m_Script.read().m_ClassName == 'HomeEnvironmentManagerMono']
        _, manager_fields = read(manager)
        player = manager_fields['PlayerBehaviour']
        decision = resolve(manager, player['DecisionGraph'])
        decision_id = key(decision)
        graph(decision_id, decision, 'Main/PlayerBehaviour/DecisionGraph')
        payload = dict(graphs=graphs, resources=references, player_decision_graph=decision_id)
        links = validate_payload(payload)
        raw = (json.dumps(payload, ensure_ascii=False, indent=2) + '\n').encode()
        inputs = apk.source.verify_code_files([code/'client-source'/(name+'.cs') for name in sorted(source_types)])
        for path in (Path(__file__), ROOT/'scripts/official_unity_schema.py',
            ROOT/'scripts/current_component_schemas.py', code/'global-metadata.dat'):
            inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        outputs = {PAYLOAD.relative_to(ROOT).as_posix(): sha(raw)}
        for path, folder in ((PAYLOAD.parent, True), (PAYLOAD, False)):
            token = hashlib.md5(('zjcs:home-actor-graphs:' + path.relative_to(ROOT).as_posix()).encode()).hexdigest()
            metadata = ('fileFormatVersion: 2\nguid: ' + token + '\n' + ('folderAsset: yes\n' if folder else '') +
                ('DefaultImporter' if folder else 'TextScriptImporter') + ':\n  externalObjects: {}\n').encode()
            metadata_path = Path(str(path) + '.meta')
            (stage/metadata_path.name).write_bytes(metadata)
            outputs[metadata_path.relative_to(ROOT).as_posix()] = sha(metadata)
        proof = dict(manifest=apk.version, inputs=inputs, objects=records, schemas=schemas.records, outputs=outputs,
            scope='Complete original serialized graph nodes and ordered connections; graph execution and resource loading require their original runtime.')
        (stage/PAYLOAD.name).write_bytes(raw)
        (stage/'home-actor-graphs-source-manifest.json').write_bytes((json.dumps(proof, ensure_ascii=False, indent=2)+'\n').encode())
        print('Recovered original Home graphs:',len(graphs),'graphs;',sum(len(item['nodes']) for item in graphs.values()),'nodes;',links,'directed connections;',len(references),'resource references')
        print('Node types:',sorted({node['node_type'] for item in graphs.values() for node in item['nodes']}))


def install(stage):
    stage = Path(stage).resolve()
    if stage == validation_root() or not stage.is_relative_to(validation_root()) or not stage.is_dir():
        raise ValueError('Select an existing isolated validation session')
    proof = json.loads((stage/RECEIPT.name).read_bytes())
    if proof['manifest'] != OfficialSource().version or proof['manifest'] != current_version():
        raise ValueError('Staged actor graphs differ from the selected official source')
    expected = {PAYLOAD, Path(str(PAYLOAD)+'.meta'), Path(str(PAYLOAD.parent)+'.meta')}
    if {ROOT/path for path in proof['outputs']} != expected:
        raise ValueError('Unexpected staged actor graph output')
    for path, digest in proof['inputs'].items():
        if sha((ROOT/path).read_bytes()) != digest:
            raise ValueError('Actor graph source changed: ' + path)
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    payload = json.loads((stage/PAYLOAD.name).read_bytes())
    validate_payload(payload)
    staged = {}
    for path, digest in proof['outputs'].items():
        target = ROOT/path
        raw = (stage/target.name).read_bytes()
        if sha(raw) != digest:
            raise ValueError('Staged actor graph output changed: ' + path)
        if target.exists() and target.read_bytes() != raw and sha(target.read_bytes()) != previous.get(path):
            raise ValueError('Preserve another actor graph output: ' + path)
        staged[target] = raw
    for target, raw in staged.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    RECEIPT.write_bytes((stage/RECEIPT.name).read_bytes())
    print('Installed verified current actor graph data:',len(payload['graphs']),'graphs; runtime execution remains pending')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--stage', required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    install(args.stage) if args.install else prepare(args.stage)
