"""Bind existing Map15/16 player-view descriptors to identical current prefab fields."""
import argparse
import json
from pathlib import Path
import subprocess

from official_source import ROOT, OfficialSource
from current_native_apk import CurrentNativeApk
from current_component_schemas import CurrentSchemas
from prepare_unity_map10_battle_data import json_bytes
from prepare_unity_map16_battle_data import sha

RECEIPT = 'assets/reference/official-map/current-map15-map16-player-views-source-manifest.json'


def owned(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT


def stage(work):
    owned(work)
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs = {}
    def read(name):
        assert name not in dirty or name == Path(__file__).relative_to(ROOT).as_posix(), ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw
    code_path = source.prepared_path / 'code-manifest.json'
    code = json.loads(read(code_path.relative_to(ROOT).as_posix()))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    schemas = CurrentSchemas(managed)
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        def component(root, kind):
            return next(pair.component.deref() for pair in root.read().m_Component if pair.component.type.name == kind)
        def child(root, name):
            return next(ref.read().m_GameObject.deref() for ref in component(root, 'Transform').read().m_Children
                        if ref.read().m_GameObject.read().m_Name == name)
        def script(root, name):
            return next(pair.component.deref() for pair in root.read().m_Component
                        if pair.component.type.name == 'MonoBehaviour'
                        and pair.component.deref().read(check_read=False).m_Script.read().m_ClassName == name)
        player = apk.asset('defaultpackage_assets_prefabs_ecentity_mapworld_worldmapcharacter.bundle', '/3001.prefab')
        model = player
        for name in ('3001_view', 'Model', 'Offset', 'Player_Model_Map'):
            model = child(model, name)
        transform, renderer = component(model, 'Transform'), component(model, 'MeshRenderer')
        offset = transform.read().m_Father.deref()
        vector = lambda value: {axis: getattr(value, axis) for axis in 'xyz'}
        view = dict(modelScale=vector(transform.read().m_LocalScale), modelOffset=vector(offset.read().m_LocalPosition),
                    sortingOrder=renderer.read().m_SortingLayer * 1000 + renderer.read().m_SortingOrder,
                    sortingLayerId=renderer.read().m_SortingLayerID, nativeSortingOrder=renderer.read().m_SortingOrder)
        root = apk.asset('defaultpackage_assets_prefabs_map_common_entityui.bundle', '/WorldCamera.prefab')
        controller = child(root, 'controller')
        adaptor = script(controller, 'OrthographicCameraResolutionAdaptor')
        camera = component(child(root, 'Main Camera'), 'Camera')
        follow = script(child(controller, 'followVCam'), 'FollowCameraController')
        fields, follow_fields = schemas.read(adaptor), schemas.read(follow)
        view.update(cameraSafeExtents=fields['mySafeArea']['m_Extent'], cameraAdaptPriority=fields['mAdapterPriority'],
                    cameraDefaultSize=camera.read().orthographic_size, cameraNear=camera.read().near_clip_plane,
                    cameraFar=camera.read().far_clip_plane, cameraZ=follow_fields['mZOffset'])
        originals = {name: dict(apk.provenance(obj), object_sha256=sha(obj.get_raw_data())) for name, obj in
            dict(player=player, model=model, transform=transform, offset=offset, renderer=renderer,
                 cameraRoot=root, camera=camera, adaptor=adaptor, followController=follow).items()}
        outputs = []
        for map_id in (15, 16):
            history_name = f'assets/reference/official-map/map{map_id}-world-view-source-manifest.json'
            history = json.loads(read(history_name))
            assert history['manifest'] == '884_156692' and history['mapClassId'] == map_id
            name = f'unity/Assets/Game/Resources/Map{map_id}/BaseGround/player-view.json'
            raw, meta = read(name), read(name + '.meta')
            assert sha(raw) == next(row['sha256'] for row in history['outputs'] if row['path'] == name)
            assert json.loads(raw) == view, ('Current player/camera field change needs migration', map_id)
            outputs.append(dict(path=name, sha256=sha(raw), meta_sha256=sha(meta)))
            print('Current official player/camera fields match existing Map', map_id, flush=True)
    official_code = source.verify_code_files([source.prepared_path / 'official-code/client-source' / (name + '.cs')
        for name in ('OrthographicCameraResolutionAdaptor', 'FollowCameraController')])
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(), 'scripts/current_component_schemas.py',
                 'scripts/official_unity_schema.py', 'scripts/prepare_mainline_map15_world_view.py'):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest
    folder = work / 'mainline-player-views-current'
    folder.mkdir(exist_ok=True)
    (folder / 'plan.json').write_bytes(json_bytes(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        format_changed=False, inputs=inputs, original_objects=originals, official_code=official_code,
        schemas=schemas.records, fields=view, outputs=outputs,
        operation='Bind only the two existing Map15/16 descriptors to current common 3001 player and WorldCamera prefab fields. Complete descriptor equality includes model scale/offset, native sorting and projection/adaptor/follow-camera settings; preserve existing payload bytes and metadata.')))


def install(work):
    owned(work)
    plan = json.loads((work / 'mainline-player-views-current/plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not plan['format_changed'] and not (ROOT / RECEIPT).exists()
    for name, expected in dict(plan['inputs'], **plan['official_code']).items():
        assert sha((ROOT / name).read_bytes()) == expected, name
    for row in plan['outputs']:
        target = ROOT / row['path']
        raw = target.read_bytes()
        assert sha(raw) == row['sha256'] and json.loads(raw) == plan['fields']
        assert sha(Path(str(target) + '.meta').read_bytes()) == row['meta_sha256']
        target.write_bytes(raw)
    (ROOT / RECEIPT).write_bytes(json_bytes(dict(plan, installed=True)))
    print('Bound current existing Map15/16 player-view resources, preserving bytes and GUIDs.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    (stage if args.mode == 'stage' else install)(args.work.resolve())
