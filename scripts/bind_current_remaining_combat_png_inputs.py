"""Bind four installed combat PNGs to byte-identical current official inputs."""
import argparse
import io
import json
import os
from pathlib import Path
import struct
import subprocess
from PIL import Image

from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records
from official_source import ROOT, OfficialSource
from refresh_current_home_tip_source_objects import encode, sha

RECEIPT = 'assets/reference/battle-animation/current-remaining-combat-png-inputs-source-manifest.json'
EMBEDDED = 'assets/reference/battle-animation/embedded-source-actors-source-manifest.json'
STATUS = 'assets/reference/battle-hud/status-graph-portraits-source-manifest.json'
SKILL = 'assets/reference/partner-native-skill-skeletons-source-manifest.json'
SKILL_DATA = 'unity/Assets/Official/Combat/NativePartnerAssets/Resources/Combat/NativePartnerAssets/skill-skeleton-bindings.json'


def bind(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    os.utime(work, None)
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs = {}, []

    def read(path):
        assert path not in dirty, ('Preserve concurrent input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    histories = {path: json.loads(read(path)) for path in (EMBEDDED, STATUS, SKILL)}
    skill_raw = read(SKILL_DATA)
    assert any(r[0] == SKILL_DATA and r[1] == sha(skill_raw) for r in records(histories[SKILL]))
    texture = json.loads(skill_raw)['graphs'][0]['texture']
    selected = []
    row = histories[EMBEDDED]['portrait']
    selected.append(('unity/Assets/Official/Combat/EmbeddedSourcePortraits/G_3620.png', EMBEDDED,
        row['source'], row['sprite_sha256'], row['texture'], row['texture_sha256']))
    for icon in ('3331', '3665'):
        row = histories[STATUS]['portraits'][icon]
        selected.append(('unity/Assets/Official/Combat/StatusGraphPortraits/G_' + icon + '.png', STATUS,
            row['source'], row['sprite_object_sha256'], row['texture_source'], row['texture_object_sha256']))
    selected.append(('unity/Assets/Official/Combat/NativePartnerAssets/Resources/Combat/NativePartnerAssets/npc-11007-skill-high.png',
        SKILL, None, None, texture['source'], texture['object_sha256']))
    source = OfficialSource()
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        bundles = {}

        def original(origin, expected_hash, expected_type):
            bundle = origin['bundle']
            if bundle not in bundles:
                bundles[bundle] = {str(o.path_id): o for o in apk.objects(bundle)}
            obj = bundles[bundle][str(origin['path_id'])]
            assert obj.type.name == expected_type and sha(obj.get_raw_data()) == expected_hash
            current = apk.provenance(obj)
            # Object headers alone do not authenticate streamed texture pixels.
            # Require the complete actual bundle identity, including its resS.
            assert current['bundle_hash'] == origin['bundle_hash']
            old_digest = origin.get('raw_sha256', origin.get('bundle_sha256'))
            old_size = origin.get('raw_size', origin.get('bundle_size'))
            assert current.get('raw_sha256', current.get('bundle_sha256')) == old_digest
            assert current.get('raw_size', current.get('bundle_size')) == old_size
            return obj, dict(source=current, object_sha256=expected_hash, type=expected_type,
                name=obj.peek_name(), identical_historical_bundle_sha256=old_digest)

        for path, history_path, sprite_origin, sprite_hash, texture_origin, texture_hash in selected:
            raw, meta = read(path), read(path + '.meta')
            old = list(records(histories[history_path]))
            assert any(r[0] == path and r[1] == sha(raw) for r in old)
            assert any(r[0] == path + '.meta' and r[1] == sha(meta) for r in old)
            texture_obj, texture_proof = original(texture_origin, texture_hash, 'Texture2D')
            native = texture_obj.read()
            assert native.m_MipCount == 1
            encoded = native.get_image_data()
            assert encoded
            assert raw.startswith(b'\x89PNG\r\n\x1a\n') and raw[12:16] == b'IHDR'
            width, height, depth, color = struct.unpack_from('>IIBB', raw, 16)
            assert depth == 8 and color == 6
            sprite_proof = None
            if sprite_origin:
                sprite_obj, sprite_proof = original(sprite_origin, sprite_hash, 'Sprite')
                sprite = sprite_obj.read()
                actual_texture = sprite.m_RD.texture.deref()
                assert actual_texture.path_id == texture_obj.path_id and actual_texture.assets_file.name == texture_obj.assets_file.name
                assert sprite.m_Name == Path(path).stem
                # Sprite.image follows the original packed/trimmed texture rect,
                # which can be smaller than the logical Sprite.m_Rect canvas.
                pixels = sprite.image.convert('RGBA')
            else:
                assert native.m_Name == 'npc_11007'
                assert (width, height) == (native.m_Width, native.m_Height)
                assert sha(encoded) == texture['encoded_sha256']
                pixels = native.image.convert('RGBA')
            assert pixels.size == (width, height)
            assert Image.open(io.BytesIO(raw)).convert('RGBA').tobytes() == pixels.tobytes()
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(meta),
                format_change=False, source_binding=dict(sprite=sprite_proof, texture=texture_proof,
                    encoded_texture_sha256=sha(encoded), texture_stream_size=native.m_StreamData.size,
                    dimensions=[width, height], rgba_sha256=sha(pixels.tobytes()), png_bit_depth=depth, png_color_type=color),
                historical=dict(receipt=history_path, installed_output_pointers=[r[3] for r in old if r[0] == path]),
                source_proofs=dict(configuration=dict(path=SKILL_DATA, sha256=sha(skill_raw))) if not sprite_origin else {}))
            inputs.pop(path)
            print('Bound complete identical current PNG input:', path, flush=True)
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/official_source.py',
                 'scripts/official_apk.py', 'scripts/inventory_resource_source_versions.py',
                 'scripts/prepare_battle_embedded_source_actors.py', 'scripts/prepare_battle_status_graph_portraits.py',
                 'scripts/prepare_partner_native_skill_skeleton_bindings.py', Path(__file__).relative_to(ROOT).as_posix()):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    (ROOT / RECEIPT).write_bytes(encode(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs,
        operation='Bind only three existing monster portrait PNGs and the existing NPC 11007 skill texture. Authenticate each historical installed PNG/importer and its original producer, then require identical complete current official bundles, native Sprite/Texture2D objects and actual streamed texture input. This includes resS bytes rather than only serialized object headers. Keep the identical PNG bytes, GUIDs and import settings; current official provenance is recorded separately. The skill configuration is only a source anchor, not certified as wholly migrated. No runtime validation, new image conversion, unused resource expansion or old payload backup is needed for these identical inputs and formats.')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work.resolve())
