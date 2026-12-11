"""Bind installed entity Timeline files whose complete original bundles are unchanged."""
from collections import defaultdict
import json
from pathlib import Path
import subprocess

from current_native_apk import CurrentNativeApk
from bind_current_remaining_animation_inputs import historical_snapshot
from official_source import OfficialSource, ROOT
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import sha, encode

HISTORY = 'assets/reference/official-map/map14-native-entity-timelines-source-manifest.json'
FIELDS = 'assets/reference/official-map/map14-entity-timeline-native-fields-source-manifest.json'
NATIVE = 'assets/reference/official-map/map14-native-entity-timeline-input-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-map14-unchanged-entity-timelines-source-manifest.json'
BASE = 'unity/Assets/Official/World/Map/14/NativeEntityTimelines/'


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

    history, fields, native = [json.loads(read(p)) for p in (HISTORY, FIELDS, NATIVE)]
    assert any(r['path'] == FIELDS and r['sha256'] in {inputs[FIELDS], sha((ROOT / FIELDS).read_bytes().replace(b'\r\n', b'\n'))}
               for r in history['dependencies'])
    original_native, = [r for r in fields['inputs'] if r['path'] == NATIVE]
    snapshot = None
    if original_native['sha256'] not in {inputs[NATIVE], sha((ROOT / NATIVE).read_bytes().replace(b'\r\n', b'\n'))}:
        raw, revision = historical_snapshot(NATIVE, original_native['sha256'])
        assert raw is not None
        native = json.loads(raw)
        snapshot = dict(path=NATIVE, revision=revision, sha256=sha(raw))
    old_bundles = {r['name']: r for r in native['inputs']}
    files = {r['serialized_file'].lower(): r for r in native['serialized_files']}
    installed = {r['path']: r for r in history['outputs']}
    templates = {r['path']: r for r in history['templates']}
    prefix, = {r['path'].split('ExportedProject/Assets/')[0] + 'ExportedProject/Assets/' for r in history['roots']}
    groups = defaultdict(list)
    for binding in fields['bindings']:
        assert binding['path'].startswith(prefix)
        path = BASE + binding['path'][len(prefix):]
        if path in installed:
            groups[path].append(binding)
    outputs, bundles = [], {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        inventory = json.loads(read(apk.native_union_identity['path']))
        current = {r.get('name'): r for r in inventory['inputs']}
        for path, bindings in sorted(groups.items()):
            names = {files[b['cab']]['source'] for b in bindings}
            if any(name not in current or current[name]['raw_sha256'] != old_bundles[name]['raw_sha256']
                   or current[name]['hash'] != old_bundles[name]['raw_md5'] for name in names):
                continue
            if path in dirty or path + '.meta' in dirty:
                continue
            template = bindings[0]['path']
            assert all(b['path'] == template for b in bindings)
            assert template in templates and template + '.meta' in templates
            raw, meta = read(path), read(path + '.meta')
            assert installed[path]['sha256'] in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
            assert installed[path + '.meta']['sha256'] in {sha(meta), sha(meta.replace(b'\r\n', b'\n'))}
            docs = documents(raw.decode('utf-8-sig').replace('\r\n', '\n'))
            assert set(docs) - {100100000} == {b['fileId'] for b in bindings}, ('Incomplete subasset mapping', path)
            objects = []
            for binding in bindings:
                name = files[binding['cab']]['source']
                if name not in bundles:
                    loaded = apk.objects(name)
                    bundles[name] = {(o.assets_file.name.lower(), o.path_id): o for o in loaded}
                obj = bundles[name][binding['cab'], binding['path_id']]
                origin = apk.provenance(obj)
                assert origin['raw_sha256'] == old_bundles[name]['raw_sha256']
                assert obj.type.name == ('MonoBehaviour' if docs[binding['fileId']].get('MonoBehaviour') else 'AnimationClip')
                objects.append(dict(source=origin, object_sha256=sha(obj.get_raw_data()),
                    local_id=binding['fileId'], type=binding['type'],
                    historical_binding=binding, historical_bundle=old_bundles[name]))
            outputs.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), objects=objects,
                historical_template=templates[template],
                historical_template_meta=templates[template + '.meta'],
                format='Identical complete official bundle bytes and exact installed native conversion; every serialized object mapped, existing script aliases and external dependency GUIDs retained'))
    assert outputs
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Input changed', path)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs, outputs=outputs,
        historical_native_input_snapshot=snapshot,
        operation='Bind only installed entity Timeline clips, tracks and playable files from unchanged complete official bundles. The original field/export receipt maps every local subasset and authenticates the original conversion templates; installed payloads and metadata still equal the native installation receipt. Retain same-format files, IDs, GUIDs, ordered tracks, timing, curves and script projections without unused conversion or runtime validation. External dependency payloads, actors, localization, runtime script implementations and the entity Timeline catalog retain independent provenance; changed bundles remain separate.')
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Bound existing entity Timeline files from unchanged current complete bundles:', len(outputs))


if __name__ == '__main__':
    bind()
