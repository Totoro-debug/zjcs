"""Bind the installed story Timeline catalog to identical current source fields."""
import argparse
import json
from pathlib import Path
import subprocess

from UnityPy.classes import PPtr
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from refresh_current_home_tip_source_objects import encode, sha

HISTORY = 'assets/reference/official-map/story-timeline-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-story-timeline-bindings-source-manifest.json'
TARGET = 'unity/Assets/Official/StoryUI/Timeline/Resources/StoryUI/Timeline/bindings.json'
CONSUMER = 'unity/Assets/Game/Runtime/Presentation/World/NativeStoryTimelineHost.cs'
CHAPTER = 'unity/Assets/Official/World/Map/12/Source/stories.json'
ASSET_PATH = 'Assets/Prefabs/Playables/DisplayPackage/Story/Timeline/Map12/Earthquake1.prefab'


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'story-timeline-bindings-source-proof'
    assert not folder.exists() and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692'
    previous = {row['path']: row['sha256'] for row in history['installed']}
    before, meta, consumer, consumer_meta = read(TARGET), read(TARGET + '.meta'), read(CONSUMER), read(CONSUMER + '.meta')
    assert sha(before) == previous[TARGET] and sha(meta) == previous[TARGET + '.meta']
    old = json.loads(before)
    assert old['manifest'] == history['manifest'] and set(old) == {'manifest', 'assets', 'defaultCameraZ', 'cameraZList'}
    chapter_raw = read(CHAPTER)
    assert sha(chapter_raw) == history['chapterRequestCompatibility']['input']['sha256']
    original_request = json.loads(chapter_raw)['FirstMeetMecna']['nodes']['16']
    source = OfficialSource()
    assert source.version == '911_156995'
    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, record in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == record['decoded_sha256']
    metadata = (source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata)) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        manifest_bytes = source.manifest_bytes('DefaultPackage', apk.archive)
        assets = [row for row in read_asset_manifest(manifest_bytes) if row['path'].lower() == ASSET_PATH.lower()]
        asset, = assets
        assert old['assets'] == [dict(guid=asset['guid'], path='StoryUI/Timeline/Earthquake1')]
        prefab = apk.asset(asset['bundle'], '/Earthquake1.prefab')
        assert prefab.type.name == 'GameObject' and prefab.read().m_Name == 'Earthquake1'
        settings = apk.asset('scriptableconfig_modules_render', '/ZSettings.asset')
        settings_fields = schemas.read(settings)
        assert old['defaultCameraZ'] == settings_fields['mDefaultCameraZ']
        assert old['cameraZList'] == settings_fields['mCameraZList']
        graph, = [obj for obj in apk.objects('defaultpackage_assets_scriptableconfig_story_map12story.bundle')
                  if obj.type.name == 'MonoBehaviour' and obj.read(check_read=False).m_Name == 'FirstMeetMecna']
        nodes = [PPtr(**value, assetsfile=graph.assets_file).deref() for value in schemas.read(graph)['nodes']]
        decoded = {schemas.read(obj)['NodeId']: (obj, schemas.read(obj)) for obj in nodes}
        node, request = decoded[16]
        fields = ('NodeId', 'NeedMask', 'PlayableScene', 'OptionTime', 'TimeOutSafeEnd', 'StoryPrefabGuid')
        assert all(original_request[field] == request[field] for field in fields)
        assert request['StoryPrefabGuid']['mAssetGuid'] == asset['guid']
        current_ids = {obj.path_id: str(key) for key, (obj, _) in decoded.items()}
        ports = {port['_fieldName']: dict(direction=port['_direction'], flow=port.get('_flowConnectionType', 0),
                 connections=[dict(node=current_ids[value['node']['m_PathID']], port=value['fieldName'])
                              for value in port['connections'] if value['node']['m_PathID']])
                 for port in request['ports']['values']}
        previous_ports = {name: dict(value, connections=[row for row in value['connections'] if row['node']])
                          for name, value in original_request['ports'].items()}
        assert ports == previous_ports
        native = dict(asset_manifest_sha256=sha(manifest_bytes), asset=asset,
                      prefab=dict(source=apk.provenance(prefab), sha256=sha(prefab.get_raw_data())),
                      settings=dict(source=apk.provenance(settings), sha256=sha(settings.get_raw_data()),
                                    defaultCameraZ=settings_fields['mDefaultCameraZ'], cameraZList=settings_fields['mCameraZList']),
                      graph=dict(source=apk.provenance(graph), sha256=sha(graph.get_raw_data())),
                      node=dict(source=apk.provenance(node), sha256=sha(node.get_raw_data()),
                                fields={field: request[field] for field in fields}, ports=ports))
    assert before.count(b'884_156692') == 1 and consumer.count(b'"884_156692"') == 1
    payload = before.replace(b'884_156692', source.version.encode())
    current_consumer = consumer.replace(b'"884_156692"', b'"911_156995"')
    current = json.loads(payload)
    current['manifest'] = old['manifest']
    assert current == old
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                 'scripts/official_unity_schema.py', 'scripts/official_apk.py', 'scripts/official_manifest.py',
                 'scripts/prepare_story_timeline.py', Path(__file__).relative_to(ROOT).as_posix()):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    folder.mkdir()
    (folder / Path(TARGET).name).write_bytes(payload)
    (folder / Path(CONSUMER).name).write_bytes(current_consumer)
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                native_inputs=native, schemas=schemas.records, format_changed=False,
                outputs=[dict(path=TARGET, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta)),
                         dict(path=CONSUMER, previous_sha256=sha(consumer), sha256=sha(current_consumer),
                              meta_sha256=sha(consumer_meta))],
                operation='Verify the current official Timeline address, selected story request, ports and camera settings. Preserve identical binding data and metadata while synchronizing its version. The referenced Timeline prefab has separate resource provenance.')
    (folder / 'plan.json').write_bytes(encode(plan))
    print('Staged identical current story Timeline bindings.')


def install(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'story-timeline-bindings-source-proof'
    plan = json.loads((folder / 'plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in plan['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    for row in plan['outputs']:
        payload = (folder / Path(row['path']).name).read_bytes()
        assert sha(payload) == row['sha256'] and sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    for row in plan['outputs']:
        (ROOT / row['path']).write_bytes((folder / Path(row['path']).name).read_bytes())
    (ROOT / RECEIPT).write_bytes(encode(plan))
    print('Installed current story Timeline binding version and gate.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    (stage if args.mode == 'stage' else install)(args.work)
