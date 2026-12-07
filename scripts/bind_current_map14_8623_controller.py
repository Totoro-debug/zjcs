"""Bind the installed map 14 roadblock controller to identical 911 objects."""
import argparse
import json
from pathlib import Path
import re
import subprocess
from types import SimpleNamespace

from bind_current_materials import pointers
from current_native_apk import CurrentNativeApk
from home_bottom_bar_animator_binding import verify_controller
from official_source import ROOT, OfficialSource
from prepare_current_partner_native import documents, identity, pointer
from refresh_current_home_tip_source_objects import encode, sha

HISTORY = 'assets/reference/npc-assistance/roadblock-native-source-manifest.json'
CURRENT_CLIPS = 'assets/reference/dungeon-ui/current-884-ui-motion-clips-source-manifest.json'
BASE = 'unity/Assets/Official/World/Map/14/NativeRoadblocks/Prefabs/Map/Common/EntityAnim/8623/'
BUNDLE = 'defaultpackage_assets_prefabs_map_common_entityanim.bundle'
CAB = 'CAB-bf83731e5894550948fa63834ea3f4bd'
CONTROLLER = '4222380671346620276'
RECEIPT = 'assets/reference/npc-assistance/current-roadblock-controller-source-manifest.json'


def generate():
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent modification', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    source = OfficialSource()
    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692'
    graph_info = history['source_graph']
    graph_raw = read(graph_info['path'])
    assert graph_info['sha256'] in (sha(graph_raw), sha(graph_raw.replace(b'\r\n', b'\n')))
    graph = json.loads(graph_raw)
    # The 884 roadblock conversion reused the authenticated 871 entity graph.
    assert graph['manifest'] == '871_156598'
    recorded = {row['path']: row['sha256'] for row in history['outputs']}
    current = json.loads(read(CURRENT_CLIPS))
    assert current['manifest'] == source.version and current['apk_sha256'] == source.apk_sha256
    current_clips = {row['path']: row for row in current['outputs']}

    def installed(path):
        raw, meta = read(path), read(path + '.meta')
        expected = current_clips.get(path, {}).get('sha256', recorded[path])
        assert expected in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))), path
        assert recorded[path + '.meta'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n'))), path + '.meta'
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
        return raw, meta, guid

    path = BASE + '8623.controller'
    raw, meta, guid = installed(path)
    docs = documents(raw.decode('utf-8-sig').replace('\r\n', '\n'))
    root, = [oid for oid, doc in docs.items() if 'AnimatorController' in doc]
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        obj, = [o for o in apk.objects(BUNDLE) if str(o.path_id) == CONTROLLER]

        def same_native(native):
            rows = [r for r in graph['objects'] if r['cab'] == CAB and str(r['path_id']) == str(native.path_id)
                    and r['input'] == BUNDLE and r['type'] == native.type.name]
            row, = rows
            assert row['payload_sha256'] == sha(native.get_raw_data())
            assert row['name'] == native.read().m_Name
            return row

        same_native(obj)
        binding = SimpleNamespace(recovery=SimpleNamespace(fields=lambda value: value.read_typetree(check_read=True)), objects={})
        subassets = verify_controller(binding, obj, docs, root)
        referenced = {identity(pointer(value, obj)) for value in pointers(obj.read_typetree(check_read=True))}
        assert referenced == {identity(clip) for clip in binding.objects.values()}
        outputs = []
        for old_guid, clip in sorted(binding.objects.items()):
            row = same_native(clip)
            clip_path = BASE + row['name'] + '.anim'
            clip_raw, clip_meta, clip_guid = installed(clip_path)
            if clip_path in current_clips:
                proof = current_clips[clip_path]
                assert proof['source'] == apk.provenance(clip) and proof['object_sha256'] == sha(clip.get_raw_data())
                assert proof['meta_sha256'] in (sha(clip_meta), sha(clip_meta.replace(b'\r\n', b'\n')))
            assert clip_guid == old_guid
            clip_docs = documents(clip_raw.decode('utf-8-sig').replace('\r\n', '\n'))
            clip_root, = [d['AnimationClip'] for d in clip_docs.values() if 'AnimationClip' in d]
            assert len(clip_docs) == 1 and clip_root['m_Name'] == row['name'] and clip_root['m_Legacy'] == 0
            outputs.append(dict(path=clip_path, sha256=sha(clip_raw), meta_sha256=sha(clip_meta), guid=clip_guid,
                                source=apk.provenance(clip), object_sha256=sha(clip.get_raw_data()), format_change=False))
        outputs.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), guid=guid,
                            source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), format_change=False,
                            native_subassets=subassets, motion_guids=sorted(binding.objects)))
    for dependency in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/home_bottom_bar_animator_binding.py',
                       'scripts/prepare_current_partner_native.py', 'scripts/bind_current_materials.py'):
        read(dependency)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    return dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
                generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
                operation='Bind existing map 14 roadblock controller and clips to byte-identical current native objects; preserve installed serialized resources, GUIDs, and importer metadata.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    assert args.output.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not args.output.exists()
    args.output.write_bytes(encode(generate()))
    print('Bound controller and three installed clips:', args.output)
