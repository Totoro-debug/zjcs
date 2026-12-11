"""Update the remaining installed common-button idle clips, retaining their identity."""
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records
from official_source import OfficialSource, ROOT
from replace_current_remaining_normal_clips import CANONICAL, CURRENT, clip, same_format
from refresh_current_battle_bgm_assets import sha, encode

RECEIPT = 'assets/reference/current-existing-common-normal-clips-source-manifest.json'
TARGETS = {
    'unity/Assets/Official/ProfessionUI/Native/Animation/UI/Common/Normal.anim':
        'assets/reference/profession-ui/detail-resources-source-manifest.json',
    'unity/Assets/Official/World/Map/13/NativeMiniMapMarkDialogs/Animation/UI/Common/Normal.anim':
        'assets/reference/official-map/map13-native-minimap-mark-dialogs-source-manifest.json',
}


def replace():
    source = OfficialSource()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    current = json.loads(read(CURRENT))
    assert current['manifest'] == source.version and current['apk_sha256'] == source.apk_sha256
    record, = [r for r in current['outputs'] if r['path'] == CANONICAL]
    replacement = read(CANONICAL)
    assert sha(replacement) == record['sha256']
    assert sha(read(CANONICAL + '.meta')) == record['meta_sha256']
    new = clip(replacement)
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        obj, = [o for o in apk.objects(record['source']['bundle'])
                if str(o.path_id) == record['source']['path_id'] and o.assets_file.name == record['cab']]
        assert sha(obj.get_raw_data()) == record['original_sha256']
        assert obj.type.name == 'AnimationClip' and obj.read().m_Name == 'Normal'
        origin = apk.provenance(obj)
    outputs, replacements = [], {}
    for path, receipt in TARGETS.items():
        history = json.loads(read(receipt))
        raw, meta = read(path), read(path + '.meta')
        assert any(p == path and digest in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
                   for p, digest, _, _, _ in records(history))
        if 'installation' in history:
            installed, = [r for r in history['installation'] if r['installed']['path'] == path]
            assert installed['native_relative_path'] == 'Animation/UI/Common/Normal.anim'
            assert installed['source']['sha256'] == installed['original_transformed_sha256']
        else:
            exported, = [r for r in history['exported_inputs'] if r['relative'] == 'Animation/UI/Common/Normal.anim']
            assert exported['native_input_sha256'] == exported['export_sha256']
            assert any(r['name'] == record['source']['bundle'] for r in history['bundle_inputs'])
        old = clip(raw)
        assert old['m_Name'] == new['m_Name'] == 'Normal'
        assert old['serializedVersion'] == new['serializedVersion'] and old['m_Legacy'] == new['m_Legacy']
        assert same_format(old, new), ('Changed clip format requires validation', path)
        assert not re.findall(rb'guid: [a-f0-9]{32}', raw + replacement)
        identity = re.search(rb'(?m)^--- !u!74 &(-?\d+)', raw)[1]
        converted = re.sub(rb'(?m)^(--- !u!74 &)-?\d+', lambda m: m[1] + identity, replacement)
        converted = converted.replace(b'\r\n', b'\n')
        if b'\r\n' in raw:
            converted = converted.replace(b'\n', b'\r\n')
        assert clip(converted) == new
        replacements[path] = converted
        outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(converted), meta_sha256=sha(meta),
            source=origin, object_sha256=record['original_sha256'], historical_receipt=receipt,
            current_conversion=dict(receipt=CURRENT, path=CANONICAL, sha256=sha(replacement)),
            changed_fields=[k for k in old if old[k] != new[k]], format_change=False))
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Input changed', path)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs, outputs=outputs,
        operation='Replace only the existing common-button Normal clips in profession details and map minimap mark dialogs with the complete authenticated current conversion. Both sides have the same AnimationClip field schema and playback mode; retain local object IDs, metadata and loading paths. No unused resource conversion or same-format runtime validation; containing prefab fields and other animation clips retain independent provenance.')
    for path, raw in replacements.items():
        (ROOT / path).write_bytes(raw)
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Replaced two existing common-button Normal clips from the current native input.')


if __name__ == '__main__':
    replace()
