"""Replace two existing fade clips from individually authenticated current exports."""
import json
from pathlib import Path
import re
import subprocess

from bind_current_materials import pointers
from current_native_apk import CurrentNativeApk
from official_apk import ROOT, UnityPy
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import sha, encode
from replace_current_native_images import serialization_format


RECEIPT = 'assets/reference/official-map/current-map13-fade-clips-source-manifest.json'
HISTORY = 'assets/reference/official-map/map13-ui-binding-source-manifest.json'
BUNDLE = 'defaultpackage_assets_animation_ui.bundle'


def replace():
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw)
        inputs[path] = sha(raw)
        return raw

    def relative(path):
        return path.relative_to(ROOT).as_posix()

    original = json.loads(read(HISTORY))
    exports = json.loads(read(relative(cache / 'native-export-source-manifest.json')))
    union_raw = read(relative(cache / 'source-manifest.json'))
    union = json.loads(union_raw)
    assert exports['manifest'] == union['manifest'] == source.version
    assert union['apk_sha256'] == source.apk_sha256
    assert exports['input_manifest_sha256'] == sha(union_raw)
    # Managed-source extraction coverage can change without changing the APK.
    # These pointer-free builtin clips are authenticated by complete raw input
    # bytes and typed fields below; they do not consume managed type schemas.
    current_code_manifest_sha256 = sha(read(relative(source.prepared_path / 'code-manifest.json')))
    exporter = '.tools/assetripper-1.3.14/AssetRipper.GUI.Free.exe'
    assert exports['exporter_sha256'] == sha(read(exporter))
    assert exports['selected_inputs'] == 'inputs'
    input_row, = [r for r in union['inputs'] if r.get('name') == BUNDLE and r.get('package') == 'DefaultPackage']
    native_input = read(relative(cache / input_row['output']))
    assert sha(native_input) == input_row['decoded_sha256']
    cached = {str(o.path_id): o for o in UnityPy.load(native_input).objects}
    export_outputs = {r['path']: r for r in exports['outputs']}
    historical_outputs = {r['path']: r for r in original['outputs']}
    plans = []
    with CurrentNativeApk(cache, source.version) as apk:
        for name in ('UIPanelFade_Show', 'UIPanelFade_Hide'):
            path = 'unity/Assets/Game/Resources/Map13/UI/' + name + '.anim'
            raw, meta = read(path), read(path + '.meta')
            historical = historical_outputs[path]
            assert sha(raw.replace(b'\r\n', b'\n')) == historical['sha256']
            assert sha(meta.replace(b'\r\n', b'\n')) == historical['meta_sha256']
            obj, = [o for o in apk.objects(BUNDLE) if o.type.name == 'AnimationClip' and o.peek_name() == name]
            converted = cached[str(obj.path_id)]
            assert converted.type.name == obj.type.name
            assert converted.get_raw_data() == obj.get_raw_data()
            fields = obj.read_typetree(check_read=True)
            assert converted.read_typetree(check_read=True) == fields
            assert not list(pointers(fields)), 'Bind non-null animation references separately'
            export_path = 'ExportedProject/Assets/Animation/UI/' + name + '.anim'
            payload = read(relative(cache / 'native-export' / export_path))
            assert sha(payload) == export_outputs[export_path]['sha256']
            assert not re.findall(rb'guid: ([a-f0-9]{32})', payload)
            old_docs, new_docs = documents(raw.decode()), documents(payload.decode())
            assert list(old_docs) == list(new_docs) == [7400000]
            before, after = old_docs[7400000]['AnimationClip'], new_docs[7400000]['AnimationClip']
            assert before['m_Name'] == after['m_Name'] == fields['m_Name'] == name
            assert before['m_Legacy'] == after['m_Legacy'] == fields['m_Legacy']
            assert after['m_SampleRate'] == fields['m_SampleRate']
            assert after['m_WrapMode'] == fields['m_WrapMode']
            assert before['serializedVersion'] == after['serializedVersion'] == 7
            if b'\r\n' in raw:
                payload = payload.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            assert serialization_format(raw) == serialization_format(payload), 'Changed clip format requires validation'
            plans.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(payload), meta_sha256=sha(meta),
                source=apk.provenance(obj), source_object_sha256=sha(obj.get_raw_data()),
                native_input=dict(path=relative(cache / input_row['output']), sha256=sha(native_input), path_id=str(obj.path_id)),
                native_export=dict(path=relative(cache / 'native-export' / export_path), sha256=export_outputs[export_path]['sha256']),
                sample_rate=after['m_SampleRate'], wrap_mode=after['m_WrapMode'],
                historical=dict(receipt=HISTORY, output=historical), payload=payload))
    for path in ('scripts/replace_current_map13_fade_clips.py', 'scripts/current_native_apk.py',
            'scripts/official_apk.py', 'scripts/replace_current_native_images.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in plans:
        payload = row.pop('payload')
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        (ROOT / row['path']).write_bytes(payload)
        inputs.pop(row['path'])
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=plans,
        global_export_completed=exports['completed'],
        code_manifest_at_export=exports['code_manifest_sha256'], current_code_manifest_sha256=current_code_manifest_sha256,
        operation='Replace only the two existing named, pointer-free fade clips. Authenticate the selected current APK/native input and its complete clip bytes/typed fields, then bind their individually recorded native-export outputs. Preserve existing format, consumer mode, name, GUID and local ID. Use current official frame rate, wrap mode and full curves. Same format: no runtime validation. This does not certify completion of the global native export.')
    (ROOT / RECEIPT).write_bytes(encode(result))
    print('Installed complete current existing Map13 fade clips:', len(plans), flush=True)


if __name__ == '__main__':
    replace()
