"""Recover selected player host configuration and original ground binding data."""
from official_source import current_version
import hashlib
import json
from pathlib import Path

from current_component_schemas import CurrentSchemas
from official_apk import Apk, ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_home_auto_increase_runtime import metadata

PAYLOAD = ROOT / 'unity/Assets/Game/Resources/Home/ActorGraphs/player-host.json'
RECEIPT = ROOT / 'assets/reference/home-player-graph-host-source-manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare():
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Use the selected official player host source')
    code = source.prepared_path / 'official-code/client-source'
    consumed = [code / name for name in ('Home/HomePlayerBehaviour.cs', 'HomeEnvironmentManage.cs', 'BaseTimeDriver.cs',
        'HomeEnvironmentConfig.cs', 'Home.ActorBehaviour/HomeActorRenderStateService.cs',
        'Home.ActorBehaviour/HomeRenderRuleAsset.cs', 'Home.ActorBehaviour/HomeActorRenderPresetDefinition.cs')]
    inputs = source.verify_code_files(consumed)
    schedule_proof = ROOT / 'assets/reference/home-actor-schedule-source-manifest.json'
    schedule = json.loads(schedule_proof.read_bytes())
    grounds_proof = ROOT / 'assets/reference/home-ground-native-source-manifest.json'
    grounds = json.loads(grounds_proof.read_bytes())
    if schedule['manifest'] != source.version or grounds['manifest'] != source.version:
        raise ValueError('Reuse only the verified current scene data')
    names = {row['name'] for row in grounds['prefabs'] if row['name'].startswith('Ground')}
    schemas = CurrentSchemas()
    evidence = {}
    with Apk.current() as apk:
        records = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
        def asset(leaf):
            row, = [row for row in records if row['path'].endswith('/'+leaf)]
            obj, = [ptr.deref() for path, ptr in apk.container(row['bundle'])
                if path.casefold() == row['path'].casefold()]
            evidence[leaf] = dict(source=apk.provenance(obj), object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest())
            return schemas.read(obj)
        render = asset('HomeRenderRuleAsset.asset')
        environment = asset('HomeEnvironmentConfig.asset')
        payload = dict(DefaultSpace=schedule['configuration']['default_space'],
            DefaultRoute=schedule['configuration']['default_route'],
            PutOnSleepClothes=environment['PutOnSleepClothesTime'],
            PutOffSleepClothes=environment['PutOffSleepClothesTime'],
            ActorRenderPresets=render['ActorRenderPresets'], Grounds=[])
        roots = {}
        for path, ptr in apk.container('defaultpackage_assets_prefabs_home_dynamic_theme_ground.bundle'):
            if ptr.type.name != 'GameObject':
                continue
            obj = ptr.deref(); name = obj.read().m_Name
            if name in names:
                roots[name] = obj
        if set(roots) != names:
            raise ValueError('Every selectable original ground needs its exact binding data')
        def normalize(value):
            if isinstance(value, dict):
                return {key: bool(item) if key == 'IsRouteNode' else normalize(item) for key, item in value.items()}
            if isinstance(value, list):
                return [normalize(item) for item in value]
            return value
        for name, root in sorted(roots.items()):
            bindings = []; pending = [root]
            while pending:
                go = pending.pop().read()
                for entry in go.m_Component:
                    obj = entry.component.deref()
                    if obj.type.name == 'Transform':
                        pending.extend(child.read().m_GameObject.deref() for child in obj.read().m_Children)
                    elif obj.type.name == 'MonoBehaviour':
                        mono = obj.read(check_read=False)
                        if mono.m_Script.read().m_ClassName != 'HomeBindingAuthoring':
                            continue
                        transform, = [part.component.read() for part in go.m_Component if part.component.type.name == 'Transform']
                        chain = []
                        while transform:
                            chain.append(dict(Name=transform.m_GameObject.read().m_Name,
                                Position={key: getattr(transform.m_LocalPosition, key) for key in 'xyz'},
                                Rotation={key: getattr(transform.m_LocalRotation, key) for key in 'xyzw'},
                                Scale={key: getattr(transform.m_LocalScale, key) for key in 'xyz'}))
                            transform = transform.m_Father.read() if transform.m_Father.path_id else None
                        bindings.append(dict(Fields=json.dumps(normalize(schemas.read(obj)), ensure_ascii=False), Chain=chain,
                            Source=apk.provenance(obj), ObjectSha256=hashlib.sha256(obj.get_raw_data()).hexdigest()))
            if not bindings:
                raise ValueError('Original ground bindings are missing: '+name)
            payload['Grounds'].append(dict(Name=name, Bindings=bindings))
    PAYLOAD.write_text(json.dumps(payload, ensure_ascii=False, indent=2)+'\n', 'utf8', newline='\n')
    outputs = {path.relative_to(ROOT).as_posix(): sha(path) for path in (PAYLOAD, metadata(PAYLOAD))}
    for path in (Path(__file__), schedule_proof, grounds_proof,
        ROOT / 'assets/reference/home-actor-graph-runtime-source-manifest.json',
        ROOT / 'assets/reference/home-sleep-appearance-source-manifest.json',
        ROOT / 'assets/reference/home-house-native-source-manifest.json',
        ROOT / 'assets/reference/home-house-outside-native-source-manifest.json',
        ROOT / 'assets/reference/home-bed-native-source-manifest.json',
        ROOT / 'scripts/fixtures/home_player_graph_validation.cs',
        ROOT / 'scripts/prepare_home_player_graph_validation.py', ROOT / 'scripts/test_home_player_graph.ps1',
        ROOT / 'scripts/current_component_schemas.py'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    for leaf in ('HomePlayerGraphHost.cs',):
        path = ROOT / 'unity/Assets/Game/Runtime/Official/HomeActorGraphs' / leaf
        outputs[path.relative_to(ROOT).as_posix()] = sha(path)
        meta = metadata(path); outputs[meta.relative_to(ROOT).as_posix()] = sha(meta)
    for relative in ('Presentation/Home/HomePlayerGraphRuntime.cs', 'Presentation/Home/HomePlayerActorView.cs',
        'Presentation/Home/HomeEnvironmentView.cs', 'Presentation/Home/HomeFeatureRuntime.cs',
        'Presentation/Home/HomeFeatureRuntime.NativeStorage.cs', 'Presentation/Home/HomeFeatureRuntime.DecorationPreview.cs',
        'Presentation/Home/HomeFeatureRuntime.RoomEnvironment.cs',
        'Presentation/Home/Zjcs.Presentation.Home.asmdef', 'Offline/ProfessionUI/ProfessionNativeAppearanceSkeleton.cs',
        'Offline/ProfessionUI/ProfessionNativeMeshBatches.cs', 'Offline/ProfessionUI/ProfessionNativeSceneRenderer.cs'):
        path = ROOT / 'unity/Assets/Game/Runtime' / relative
        outputs[path.relative_to(ROOT).as_posix()] = sha(path)
        meta = metadata(path); outputs[meta.relative_to(ROOT).as_posix()] = sha(meta)
    RECEIPT.write_text(json.dumps(dict(manifest=source.version, inputs=inputs, configuration=evidence, outputs=outputs,
        adaptation='Original player orchestration uses the shared native actor rendering boundary. Ground authoring is recovered as configuration with its complete original transform chain; actual room and furniture providers supply their own bindings.'),
        ensure_ascii=False, indent=2)+'\n', 'utf8', newline='\n')
    print('Recovered selected player host:', len(payload['Grounds']), 'ground definitions;',len(render['ActorRenderPresets']), 'render presets', flush=True)


if __name__ == '__main__':
    prepare()
