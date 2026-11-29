"""Recover forced Home actor actions through the current scene and ground bindings."""
import argparse
import json
from pathlib import Path

from UnityPy.classes import PPtr
from official_apk import Apk, ROOT
from official_manifest import read_asset_manifest
from official_unity_schema import ScriptSchemas
from prepare_unity_map13_sources import encode, meta, sha


OUTPUT = ROOT / 'unity/Assets/Game/Resources/Home/forced-story-actions.json'
RECEIPT = ROOT / 'assets/reference/character-creation/home-forced-story-actions-source-manifest.json'
PLAYER = ('StoryStun', 'StoryWakeUp')
NPC = ('IdleTreeRight', 'TurnLeft', 'PortalLeave', 'IdleFloorLeft')


def build(work, *, requests=None, output=OUTPUT, receipt_path=RECEIPT):
    if not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    with Apk.current() as apk:
        code = apk.source.prepared_path / 'official-code'
        schemas = ScriptSchemas(code_root=code)
        assets = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage'))
        by_guid = {row['guid']: row for row in assets}
        records, source_types = [], set()

        def record(obj):
            records.append(dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data())))

        def read(obj):
            record(obj)
            script = obj.read(check_read=False).m_Script.read()
            source_types.add((script.m_Namespace + '/' if script.m_Namespace else '') + script.m_ClassName)
            return schemas.read(obj)

        def resolve(owner, fields):
            return PPtr(**fields, assetsfile=owner.assets_file).deref()

        def asset_object(row):
            kind = 'GameObject' if row['path'].endswith('.prefab') else 'MonoBehaviour'
            obj, = [ptr.deref() for path, ptr in apk.container(row['bundle'])
                if path.lower() == row['path'].lower() and ptr.deref().type.name == kind
                and (kind != 'MonoBehaviour' or
                    ptr.deref().read(check_read=False).m_Script.read().m_ClassName == 'HomeActionGraph')]
            return obj

        def named_script(bundle, class_name, name=None):
            matches = [obj for obj in apk.objects(bundle) if obj.type.name == 'MonoBehaviour'
                and obj.read(check_read=False).m_Script.read().m_ClassName == class_name
                and (name is None or obj.read(check_read=False).m_Name == name)]
            if len(matches) != 1:
                raise ValueError('Ambiguous original object: ' + bundle + '/' + str(name or class_name))
            return matches[0]

        ground_row, = [row for row in assets if row['path'] == 'Assets/Prefabs/Home/Dynamic/Theme/Ground/Ground.prefab']
        ground = asset_object(ground_row)
        pending = [(ground, [])]
        ground_bindings = []
        while pending:
            go, ancestors = pending.pop()
            components = [entry.component.deref() for entry in go.read().m_Component]
            transform_obj, = [obj for obj in components if obj.type.name in ('Transform', 'RectTransform')]
            transform = transform_obj.read()
            chain = ancestors + [transform_obj]
            pending.extend((child.read().m_GameObject.deref(), chain) for child in transform.m_Children)
            for component in components:
                if component.type.name == 'MonoBehaviour' \
                        and component.read(check_read=False).m_Script.read().m_ClassName == 'HomeBindingAuthoring':
                    # Ground points are authored in this transform's coordinates.
                    # Reject a changed hierarchy instead of silently treating them as world points.
                    for parent in chain:
                        record(parent)
                        pose = parent.read_typetree()
                        if list(pose['m_LocalPosition'].values()) != [0, 0, 0] \
                                or list(pose['m_LocalScale'].values()) != [1, 1, 1] \
                                or list(pose['m_LocalRotation'].values()) != [0, 0, 0, 1]:
                            raise ValueError('Original base ground binding requires its transform matrix')
                    ground_bindings.append(read(component))
        anchors = {}
        for binding in ground_bindings:
            for unit in binding['Units']:
                for point in unit['UnitDefinition']['PointDefinitions']:
                    if point['PointId'] in anchors:
                        raise ValueError('Duplicate original ground anchor: ' + point['PointId'])
                    anchors[point['PointId']] = point
        if 'player_wake_point' not in anchors:
            raise ValueError('Original ground has no player wake anchor')

        render = named_script('defaultpackage_assets_scriptableconfig_modules_home.bundle', 'HomeRenderRuleAsset')
        render_rules = read(render)
        presets = {row['PresetId']: row for row in render_rules['ActorRenderPresets']}
        environment = read(named_script('defaultpackage_assets_scriptableconfig_modules_home.bundle',
            'HomeEnvironmentConfig', 'HomeEnvironmentConfig'))
        apk.load_builtin('assets/bin/Data/data.unity3d')
        tags, = [obj for obj in apk.env.objects if obj.type.name == 'TagManager']
        record(tags)
        layers = {row['name']: index for index, row in enumerate(tags.read_typetree()['m_SortingLayers'])}
        used_presets = set()
        graphs, behaviours, used_anchors = {}, {}, set()
        selected = (('Player', PLAYER), ('Npc', NPC)) if requests is None else requests
        for actor, requested in selected:
            catalog = read(named_script('defaultpackage_assets_scenes_main.bundle',
                'HomeActionBehaviourCatalog', actor + 'BehaviourCatalog'))
            definitions = {row['BehaviourId']: row for row in catalog['Definitions']}
            behaviours[actor] = {}
            for name in requested:
                definition = definitions[name]
                guid = definition['DirectActionGraphProxy']['mAssetGuid']
                if not guid:
                    candidates = [entry['ActionGraphProxy']['mAssetGuid'] for point in anchors.values()
                        for entry in point['BehaviourActionBindings'] if entry['BehaviourId'] == name]
                    guid, = candidates
                asset = by_guid[guid]
                graph_obj = asset_object(asset)
                graph = read(graph_obj)
                nodes = {}
                path_ids = {}
                for ptr in graph['nodes']:
                    obj = resolve(graph_obj, ptr)
                    fields = read(obj)
                    kind = obj.read(check_read=False).m_Script.read().m_ClassName
                    path_ids[str(obj.path_id)] = str(fields['NodeId'])
                    fields['_type'] = kind
                    if kind == 'ActionPlayOverrideClipNode':
                        clip = resolve(obj, fields['AnimationClip'])
                        record(clip)
                        fields['_clipName'] = clip.read().m_Name
                    if kind == 'ActionPlayableNode':
                        playable = resolve(obj, fields['PlayablePrefab'])
                        record(playable)
                        fields['_playableName'] = playable.read(check_read=False).m_Name
                    if kind == 'ActionApplyRenderPresetNode':
                        used_presets.add(fields['PresetId'])
                    if kind == 'ActionSnapToAnchorNode':
                        used_anchors.add(fields['AnchorId'])
                    nodes[str(fields['NodeId'])] = fields
                for fields in nodes.values():
                    ports = {}
                    for port in fields.pop('ports')['values']:
                        ports[port['_fieldName']] = dict(direction=port['_direction'],
                            connections=[dict(node=path_ids[str(link['node']['m_PathID'])], port=link['fieldName'])
                                for link in port['connections'] if link['node']['m_PathID']])
                    fields['ports'] = ports
                graphs[guid] = dict(name=graph['m_Name'], nodes=nodes)
                behaviours[actor][name] = dict(definition=definition, graphGuid=guid)
        if not used_presets.issubset(presets):
            raise ValueError('An original action has no render preset')
        if not used_anchors.issubset(anchors):
            raise ValueError('An original action has no ground anchor: ' + repr(used_anchors - anchors.keys()))
        for name in used_presets:
            if presets[name]['SortingLayerName'] not in layers:
                raise ValueError('An original render preset has no sorting layer')
        raw = encode(dict(behaviours=behaviours, graphs=graphs,
            anchors={key: anchors[key] for key in anchors if key in used_anchors},
            renderPresets={key: presets[key] for key in sorted(used_presets)}, sortingLayers=layers,
            homeTimeScale=environment['HomeTimeScale']))
        source_paths = [code / 'client-source' / (name + '.cs') for name in sorted(source_types)]
        source_paths += [code / 'client-source' / name for name in (
            'HomePlayerPlayActionNode.cs', 'HomeNPCPlayActionNode.cs', 'Home/HomePlayerBehaviour.cs',
            'Home.ActorBehaviour/NodeCommonUtils.cs', 'Home.ActorBehaviour/HomeActionCompositeNodeBase.cs',
            'Home.ActorBehaviour/HomeActionGraphTargetResolver.cs',
            'Home.ActorBehaviour/DecisionConsumeForcedBehaviourNode.cs',
            'Home.ActorBehaviour/ActionNodeRuntimeUtility.cs',
            'Home.ActorBehaviour/HomeBaseGraphRunner.cs', 'HomeActionBehaviourDefinition.cs',
            'HomeEnvironmentManage.cs', 'HomeEnvironmentConfig.cs')]
        source_paths += [code / 'common-source/Common' / name for name in (
            'Profession.cs', 'ProfessionUtils.cs', 'PlayerProfessionDataEx.cs', 'RandomUtils.cs')]
        if any(actor == 'Pet' for actor, _ in selected):
            source_paths += [code / 'client-source' / name for name in (
                'Home/HomePetBehaviour.cs', 'Home.ActorBehaviour/HomeBehaviourGraphOrchestrator.cs',
                'Home.ActorBehaviour/ActionWaitPlannedDurationNode.cs')]
        sources = apk.source.verify_code_files(source_paths)
        for path in (Path(__file__), ROOT / 'scripts/official_unity_schema.py', code / 'global-metadata.dat'):
            sources[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        receipt = dict(manifest=apk.version, sources=sources, objects=records, schema_records=schemas.records,
            output=dict(path=output.relative_to(ROOT).as_posix(), sha256=sha(raw)))
        (work / output.name).write_bytes(raw)
        (work / receipt_path.name).write_bytes(encode(receipt))
        print('Recovered current forced actions:', {key: list(value) for key, value in behaviours.items()}, flush=True)


def install(work, *, output=OUTPUT, receipt_path=RECEIPT):
    from official_source import OfficialSource
    if not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    receipt = json.loads((work / receipt_path.name).read_bytes())
    raw = (work / output.name).read_bytes()
    if (receipt['manifest'] != OfficialSource().version or sha(raw) != receipt['output']['sha256']
            or receipt['output']['path'] != output.relative_to(ROOT).as_posix()):
        raise ValueError('Staged Home forced actions differ from the selected official source')
    for path, digest in receipt['sources'].items():
        if sha((ROOT / path).read_bytes()) != digest:
            raise ValueError('Official forced action input changed: ' + path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    meta(output)
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_bytes(encode(receipt))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    install(args.workspace) if args.install else build(args.workspace)
