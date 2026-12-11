"""Bind the existing hero-statue Animator using its complete current native graph."""
import json
from pathlib import Path
import re
import subprocess
from types import SimpleNamespace

from bind_current_materials import pointers
from current_native_apk import CurrentNativeApk
from home_bottom_bar_animator_binding import verify_controller
from official_source import OfficialSource, ROOT
from prepare_current_partner_native import documents, identity, pointer
from refresh_current_battle_bgm_assets import sha, encode

HISTORY = 'assets/reference/official-map/map14-native-hero-statues-source-manifest.json'
CLIPS = 'assets/reference/current-identical-native-payloads-source-manifest.json'
BASE = 'unity/Assets/Official/World/Map/14/NativeHeroStatues/Prefabs/Map/Common/EntityAnim/6570/'
RECEIPT = 'assets/reference/official-map/current-map14-hero-statue-controller-source-manifest.json'


def bind():
    source = OfficialSource()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history, clips = json.loads(read(HISTORY)), json.loads(read(CLIPS))
    assert clips['manifest'] == source.version and clips['apk_sha256'] == source.apk_sha256
    graph_raw = read(history['source_graph']['path'])
    assert history['source_graph']['sha256'] in {sha(graph_raw), sha(graph_raw.replace(b'\r\n', b'\n'))}
    graph = json.loads(graph_raw)
    controller_path = BASE + '6570.controller'
    raw, meta = read(controller_path), read(controller_path + '.meta')
    for name, value in ((controller_path, raw), (controller_path + '.meta', meta)):
        row, = [r for r in history['outputs'] if r['path'] == name]
        assert row['sha256'] in {sha(value), sha(value.replace(b'\r\n', b'\n'))}
    docs = documents(raw.decode('utf-8-sig').replace('\r\n', '\n'))
    root, = [oid for oid, value in docs.items() if 'AnimatorController' in value]
    original, = [r for r in graph['objects'] if r['type'] == 'AnimatorController' and r.get('name') == '6570']
    dependencies = []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        native, = [o for o in apk.objects(original['input']) if str(o.path_id) == original['path_id']
                   and o.assets_file.name == original['cab']]
        assert sha(native.get_raw_data()) == original['payload_sha256']
        binding = SimpleNamespace(recovery=SimpleNamespace(fields=lambda o: o.read_typetree(check_read=True)), objects={})
        subassets = verify_controller(binding, native, docs, root)
        assert {identity(pointer(p, native)) for p in pointers(native.read_typetree(check_read=True))} == {
            identity(o) for o in binding.objects.values()}
        for guid, clip in binding.objects.items():
            historical, = [r for r in graph['objects'] if r['cab'] == clip.assets_file.name
                            and r['path_id'] == str(clip.path_id) and r['type'] == 'AnimationClip']
            assert sha(clip.get_raw_data()) == historical['payload_sha256']
            path = BASE + clip.read().m_Name + '.anim'
            payload, metadata = read(path), read(path + '.meta')
            current, = [r for r in clips['outputs'] if r['path'] == path]
            assert sha(payload) == current['sha256'] and sha(metadata) == current['meta_sha256']
            assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', metadata)[1].decode() == guid
            assert not list(pointers(clip.read_typetree(check_read=True)))
            dependencies.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(metadata),
                source=apk.provenance(clip), object_sha256=sha(clip.get_raw_data()), current_receipt=CLIPS))
        origin = apk.provenance(native)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs,
        outputs=[dict(path=controller_path, sha256=sha(raw), meta_sha256=sha(meta), source=origin,
            object_sha256=original['payload_sha256'], native_subassets=subassets, dependencies=dependencies)],
        operation='Bind only the installed hero-statue Animator. Current complete native controller bytes equal the original object graph record; all states, parameters, ordered transitions, conditions, default/entry/exit branches and animation targets match the installed projection. Both actual referenced clips have complete current native identity and authenticated installed payloads. Retain same-format controller, GUID, IDs and importer without conversion or runtime validation. Statue prefab hierarchy and gameplay retain independent provenance.')
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Bound the existing hero-statue controller and its current motion identities.')


if __name__ == '__main__':
    bind()
