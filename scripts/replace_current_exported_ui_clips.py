"""Replace existing pointer-free UI clips from individually authenticated current exports."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from bind_current_materials import pointers
from current_native_apk import CurrentNativeApk
from official_apk import ROOT, UnityPy
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import encode, sha
from refresh_current_existing_sprites import pointer
from replace_current_native_images import serialization_format


RECEIPT = 'assets/reference/current-exported-ui-clips-source-manifest.json'


def replace(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    selected = json.loads((work / 'current-exported-animation-classification.json').read_bytes())['selected']
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, plans, loaded, originals = {}, [], {}, {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw)
        inputs[path] = sha(raw)
        return raw

    def relative(path):
        return path.relative_to(ROOT).as_posix()

    exports = json.loads(read(relative(cache / 'native-export-source-manifest.json')))
    union_raw = read(relative(cache / 'source-manifest.json'))
    union = json.loads(union_raw)
    assert union['manifest'] == exports['manifest'] == source.version
    assert union['apk_sha256'] == source.apk_sha256
    assert exports['input_manifest_sha256'] == sha(union_raw) and exports['selected_inputs'] == 'inputs'
    assert exports['exporter_sha256'] == sha(read('.tools/assetripper-1.3.14/AssetRipper.GUI.Free.exe'))
    code_sha = sha(read(relative(source.prepared_path / 'code-manifest.json')))
    exported = {r['path']: r for r in exports['outputs']}
    native_inputs = {r['name']: r for r in union['inputs'] if r.get('package') == 'DefaultPackage'}
    with CurrentNativeApk(cache, source.version) as apk:
        for row in selected:
            path, history = row['path'], row['historical']
            assert path.startswith('unity/Assets/') and path.endswith('.anim')
            receipt = json.loads(read(history['receipt']))
            historical = pointer(receipt, history['pointer'])
            assert historical == row['record'] and historical['path'] == path
            raw, meta = read(path), read(path + '.meta')
            assert historical['sha256'] in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))
            assert historical['meta_sha256'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n')))
            original_path = 'Assets/' + historical['source'].removeprefix('Assets/')
            export_path = 'ExportedProject/' + original_path
            assert export_path == row['export_path']
            native_path = original_path.removeprefix('Assets/').lower().replace('/', '_')
            bundles = [n for n in apk.index if n.startswith('defaultpackage_assets_')
                and native_path.startswith(n.removeprefix('defaultpackage_assets_').removesuffix('.bundle') + '_')]
            bundle = max(bundles, key=len)
            assert bundle == row['bundle']
            if bundle not in originals:
                originals[bundle] = [o for o in apk.objects(bundle) if o.type.name == 'AnimationClip']
                cached_row = native_inputs[bundle]
                cached_raw = read(relative(cache / cached_row['output']))
                assert sha(cached_raw) == cached_row['decoded_sha256']
                loaded[bundle] = {str(o.path_id): o for o in UnityPy.load(cached_raw).objects if o.type.name == 'AnimationClip'}
            old_docs = documents(raw.decode().replace('\r\n', '\n'))
            assert len(old_docs) == 1
            old_id, old_doc = next(iter(old_docs.items()))
            before = old_doc['AnimationClip']
            obj, = [o for o in originals[bundle] if o.peek_name() == before['m_Name']]
            assert str(obj.path_id) == row['path_id'] and obj.assets_file.name.lower() == row['cab'].lower()
            assert sha(obj.get_raw_data()) == row['object_sha256']
            cached = loaded[bundle][str(obj.path_id)]
            fields = obj.read_typetree(check_read=True)
            assert cached.get_raw_data() == obj.get_raw_data() and cached.read_typetree(check_read=True) == fields
            assert not list(pointers(fields)), 'Non-null native references require separate binding'
            payload = read(relative(cache / 'native-export' / export_path))
            assert sha(payload) == exported[export_path]['sha256']
            assert not re.findall(rb'guid: ([a-f0-9]{32})', payload)
            new_docs = documents(payload.decode().replace('\r\n', '\n'))
            assert len(new_docs) == 1
            new_id, new_doc = next(iter(new_docs.items()))
            after = new_doc['AnimationClip']
            assert before['m_Name'] == after['m_Name'] == fields['m_Name']
            assert before['m_Legacy'] == after['m_Legacy'] == fields['m_Legacy']
            assert after['m_SampleRate'] == fields['m_SampleRate'] and after['m_WrapMode'] == fields['m_WrapMode']
            assert before['serializedVersion'] == after['serializedVersion'] == 7
            settings = after['m_AnimationClipSettings']
            native_clip = obj.read()
            assert abs(settings['m_StartTime'] - native_clip.m_MuscleClip.m_StartTime) < 1e-6
            assert abs(settings['m_StopTime'] - native_clip.m_MuscleClip.m_StopTime) < 1e-6
            assert bool(settings['m_LoopTime']) == bool(native_clip.m_MuscleClip.m_LoopTime)
            payload = payload.replace(b'--- !u!74 &' + str(new_id).encode(), b'--- !u!74 &' + str(old_id).encode(), 1)
            if b'\r\n' in raw:
                payload = payload.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            assert serialization_format(raw) == serialization_format(payload)
            plans.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(payload), meta_sha256=sha(meta),
                source=apk.provenance(obj), cab=obj.assets_file.name, source_object_sha256=sha(obj.get_raw_data()),
                native_input=dict(path=relative(cache / native_inputs[bundle]['output']), sha256=native_inputs[bundle]['decoded_sha256'], path_id=str(obj.path_id)),
                native_export=dict(path=relative(cache / 'native-export' / export_path), sha256=exported[export_path]['sha256']),
                historical=dict(receipt=history['receipt'], pointer=history['pointer'], record=historical),
                format='Same pointer-free clip layout, serialized version, name and consumer mode; preserve GUID and local ID', payload=payload))
    for path in ('scripts/replace_current_exported_ui_clips.py', 'scripts/current_native_apk.py', 'scripts/official_apk.py',
            'scripts/replace_current_native_images.py', 'scripts/bind_current_materials.py', 'scripts/prepare_current_partner_native.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in plans:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    assert plans
    for row in plans:
        (ROOT / row['path']).write_bytes(row.pop('payload'))
        inputs.pop(row['path'])
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=plans,
        global_export_completed=exports['completed'], code_manifest_at_export=exports['code_manifest_sha256'],
        current_code_manifest_sha256=code_sha,
        operation='Replace only existing pointer-free UI clips. Resolve the current bundle from the historical original source folder and require one exact native clip name within that bundle. Authenticate the actual pinned current input, complete native clip bytes/typed fields and the individually recorded export at the same original path. These builtin clips do not use managed schemas. Preserve existing format, consumer mode, name, GUID and local ID. Same format: direct replacement without runtime validation or unused resource conversion. This does not certify completion of the global native export.')
    (ROOT / RECEIPT).write_bytes(encode(result))
    print('Installed existing pointer-free UI clips:', len(plans), 'changed:', sum(r['sha256'] != r['previous_sha256'] for r in plans), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    replace(parser.parse_args().work.resolve())
