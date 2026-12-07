"""Bind existing performance cameras to their current native scene components."""
import argparse
import json
from pathlib import Path
import subprocess

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_source import ROOT, OfficialSource
from refresh_current_home_tip_source_objects import encode, sha
from refresh_current_weapon_meshes import same_native_fields
from UnityPy.classes.PPtr import PPtr

HISTORY = 'assets/reference/battle-scenes/performance-camera-source-manifest.json'
RECEIPT = 'assets/reference/battle-scenes/current-performance-camera-source-manifest.json'
TARGET = 'unity/Assets/Game/Resources/Combat/performance-camera-bindings.json'


def zero(value):
    if isinstance(value, dict):
        return {key: zero(child) for key, child in value.items()}
    if isinstance(value, list):
        return [zero(child) for child in value]
    return 0.0 if isinstance(value, float) and value == 0 else value


def clean(value):
    return {key: item for key, item in value.items()
            if not key.startswith(('m_Object', 'm_Corresponding', 'm_Prefab', 'm_Editor'))
            and key not in ('m_GameObject', 'm_Script', 'm_Name', 'm_ComponentOwner', 'm_Follow', 'm_LookAt')}


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'performance-cameras-current-stage'
    assert not folder.exists() and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        data = (ROOT / path).read_bytes()
        inputs[path] = sha(data)
        return data

    source = OfficialSource()
    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692'
    before, meta = read(TARGET), read(TARGET + '.meta')
    expected = {row['path']: row['sha256'] for row in history['outputs']}
    assert sha(before) == expected[TARGET] and sha(meta) == expected[TARGET + '.meta']
    generator = history['generator']
    assert sha(read(generator['path'])) == generator['sha256']
    old = json.loads(before)
    assert old['manifest'] == history['manifest'] and len(old['cameras']) == len(history['inputs']) == 231
    assert {Path(row['path']).stem for row in history['inputs']} == {row['sceneName'] for row in old['cameras']}
    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, record in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == record['decoded_sha256']
    metadata = (source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata)) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    scenes = []

    def pointer(owner, value):
        return PPtr(**value, assetsfile=owner.assets_file).deref()

    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']

        def proof(obj):
            return dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), type=obj.type.name)

        for rec in old['cameras']:
            name = rec['sceneName']
            assert name.startswith('game_') and name[5:].isdigit()
            bundle = 'defaultpackage_assets_prefabs_ecentity_fight_fightstage_' + name[5:] + '.bundle'
            all_objects = apk.objects(bundle)
            owners = []
            for obj in all_objects:
                if obj.type.name == 'MonoBehaviour':
                    script = obj.read(check_read=False).m_Script.read()
                    if script.m_ClassName == 'GameCameraController':
                        owners.append(obj)
            owner, = owners
            binding = schemas.read(owner)['mPerformanceCamera']
            assert binding['FramingTransposerProxy']['m_PathID'] == binding['RecomposerProxy']['m_PathID'] == 0
            camera, offset = pointer(owner, binding['VirtualCamera']), pointer(owner, binding['CameraOffset'])
            assert camera.read(check_read=False).m_Script.read().m_ClassName == 'CinemachineVirtualCamera'
            assert offset.read(check_read=False).m_Script.read().m_ClassName == 'CinemachineCameraOffset'
            cam_fields, offset_fields = schemas.read(camera), schemas.read(offset)
            assert cam_fields['m_Follow']['m_PathID'] == cam_fields['m_LookAt']['m_PathID'] == 0
            go = pointer(camera, cam_fields['m_GameObject'])
            components = [entry.component.deref() for entry in go.read().m_Component]
            assert len(components) == 3 and {obj.path_id for obj in components} >= {camera.path_id, offset.path_id}
            transform, = [obj for obj in components if obj.type.name == 'Transform']
            pipeline = pointer(camera, cam_fields['m_ComponentOwner'])
            pipe_fields = pipeline.read_typetree(check_read=True)
            assert not pipe_fields['m_Children']
            pipe_go = pointer(pipeline, pipe_fields['m_GameObject']).read()
            pipe_scripts = [entry.component.deref().read(check_read=False).m_Script.read().m_ClassName
                            for entry in pipe_go.m_Component if entry.component.deref().type.name == 'MonoBehaviour']
            assert pipe_scripts == ['CinemachinePipeline']
            hierarchy, transforms = [], []
            while True:
                fields = transform.read_typetree(check_read=True)
                if not fields['m_Father']['m_PathID']:
                    break
                game_object = pointer(transform, fields['m_GameObject'])
                original = game_object.read()
                hierarchy.append(dict(name=original.m_Name, active=original.m_IsActive,
                                      position=fields['m_LocalPosition'], rotation=fields['m_LocalRotation'],
                                      scale=fields['m_LocalScale']))
                transforms.append(dict(transform=proof(transform), game_object=proof(game_object)))
                transform = pointer(transform, fields['m_Father'])
            hierarchy.reverse()
            transforms.reverse()
            same_native_fields(zero(hierarchy), rec['transforms'])
            cam_data, cam_expected = clean(cam_fields), json.loads(rec['cameraJson'])
            if cam_expected['m_LockStageInInspector'] is None and cam_data['m_LockStageInInspector'] == []:
                cam_expected['m_LockStageInInspector'] = []
            same_native_fields(zero(cam_data), cam_expected)
            same_native_fields(zero(clean(offset_fields)), json.loads(rec['offsetJson']))
            scenes.append(dict(scene=name, controller=proof(owner), camera=proof(camera), offset=proof(offset),
                               camera_object=proof(go), pipeline=proof(pipeline), hierarchy=transforms))
            if len(scenes) % 25 == 0:
                print('Current native performance cameras matched:', len(scenes), flush=True)
    assert len(scenes) == 231 and before.count(b'884_156692') == 1
    payload = before.replace(b'884_156692', source.version.encode())
    current = json.loads(payload)
    assert current['manifest'] == source.version
    current['manifest'] = old['manifest']
    assert current == old
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                 'scripts/official_unity_schema.py', 'scripts/official_apk.py', 'scripts/refresh_current_weapon_meshes.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    folder.mkdir()
    (folder / 'performance-camera-bindings.json').write_bytes(payload)
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, scenes=scenes,
                  outputs=[dict(path=TARGET, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta), format_change=False)],
                  generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
                  operation='Bind only the 231 existing performance cameras after matching current native controller, camera, offset, pipeline and complete selected transform hierarchy. Preserve existing camera values and format; normalize signed zero and Unity YAML empty-array notation for comparison.')
    (folder / 'plan.json').write_bytes(encode(result))
    print('Staged current source for 231 existing performance cameras.')


def install(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'performance-cameras-current-stage'
    plan = json.loads((folder / 'plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not (ROOT / RECEIPT).exists() and sha(Path(__file__).read_bytes()) == plan['generator']['sha256']
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in plan['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    row, = plan['outputs']
    payload = (folder / 'performance-camera-bindings.json').read_bytes()
    assert sha(payload) == row['sha256'] and sha((ROOT / TARGET).read_bytes()) == row['previous_sha256']
    assert sha((ROOT / (TARGET + '.meta')).read_bytes()) == row['meta_sha256']
    (ROOT / TARGET).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes(encode(plan))
    print('Installed current performance camera source version.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    (stage if args.mode == 'stage' else install)(args.work)
