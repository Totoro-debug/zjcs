"""Bind the existing SuiMo StoryShow05 Timeline through its complete native graph."""
import argparse
import json
from pathlib import Path
import subprocess

import UnityPy

from bind_current_884_shifted_ui_prefabs import canonical
from bind_current_materials import pointers
from current_native_apk import CurrentNativeApk
from current_component_schemas import CurrentSchemas
from official_source import OfficialSource, ROOT
from prepare_current_partner_native import pointer
from refresh_current_battle_bgm_assets import sha, encode

HISTORY = 'assets/reference/official-map/map14-native-entity-timeline-input-source-manifest.json'
TIMELINE = 'assets/reference/official-map/map14-native-entity-timelines-source-manifest.json'
OUTPUT = 'unity/Assets/Official/World/Map/14/NativeEntityTimelines/Timeline/SuiMo_StoryShow05.playable'
RECEIPT = 'assets/reference/official-map/current-map14-suimo-storyshow05-source-manifest.json'


def bind(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history, timeline = json.loads(read(HISTORY)), json.loads(read(TIMELINE))
    target, meta = read(OUTPUT), read(OUTPUT + '.meta')
    out, = [r for r in timeline['outputs'] if r['path'] == OUTPUT]
    assert out['sha256'] in {sha(target), sha(target.replace(b'\r\n', b'\n'))}
    assert any(r['path'] == OUTPUT + '.meta' and r['sha256'] in {sha(meta), sha(meta.replace(b'\r\n', b'\n'))}
               for r in timeline['outputs'])
    root, = [r for r in timeline['roots'] if r['name'] == 'SuiMo_StoryShow05']
    bundle, = [r for r in history['inputs'] if r['name'] == 'defaultpackage_share_c1ac95acfee50e28ab9ed5989714e14e.bundle']
    entity_source = json.loads(read('unity/Assets/Official/World/Map/14/Source/entity-timelines.json'))
    source_timeline, = [t for t in entity_source['timelines']
                        if t['asset']['fields']['m_Name'] == 'SuiMo_StoryShow05']
    old_objects = {(o['cab'].lower(), int(o['path_id'])): o
                   for o in [source_timeline['asset'], *source_timeline['objects']]}
    serialized, = [r for r in history['serialized_files']
                   if r['serialized_file'].lower() == root['source'][0].lower()]
    old_root = old_objects[(root['source'][0].lower(), root['source'][1])]
    checks, seen = [], set()
    schemas = CurrentSchemas()
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        current_objects = {(o.assets_file.name.lower(), o.path_id): o for o in apk.objects(bundle['name'])}
        queue = [old_root]
        while queue:
            old_obj = queue.pop()
            key = (old_obj['cab'].lower(), int(old_obj['path_id']))
            if key in seen:
                continue
            seen.add(key)
            current_obj = current_objects[key]
            old_fields = old_obj['fields']
            current_fields = schemas.read(current_obj) if current_obj.type.name == 'MonoBehaviour' else current_obj.read_typetree(check_read=True)
            historical_external = serialized['externals']
            assert canonical(old_fields, historical_external) == canonical(
                current_fields, [x.path for x in current_obj.assets_file.externals])
            checks.append(dict(cab=key[0], path_id=str(key[1]), type=old_obj['type'],
                historical_payload_sha256=old_obj['payload_sha256'], current_sha256=sha(current_obj.get_raw_data()),
                source=apk.provenance(current_obj)))
            for value in pointers(current_fields):
                if value['m_FileID'] == 0 and value['m_PathID']:
                    child = old_objects.get((key[0], value['m_PathID']))
                    if child is not None:
                        queue.append(child)
        assert checks and len(checks) == len(seen)
        current_bundle = apk.provenance(current_objects[(root['source'][0].lower(), root['source'][1])])
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs,
        output=dict(path=OUTPUT, sha256=sha(target), meta_sha256=sha(meta),
            historical_output=out, historical_root=root, historical_bundle=bundle,
            current_root=current_bundle),
        objects=checks,
        operation='Bind only the existing SuiMo StoryShow05 Timeline projection. The complete local native object graph reachable from the original Timeline root has identical typed fields after resolving external table paths, and each current object is authenticated to the selected current bundle. Preserve existing Timeline payload, track order, timing, curves, GUIDs, IDs and metadata without unused conversion or runtime validation; actors, localization, audio routing and runtime adapters retain independent provenance.')
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Bound SuiMo StoryShow05 complete local Timeline graph:', len(checks), 'objects')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work)
