"""Replace the existing report/element PNG carriers from recorded native identities."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess

from PIL import Image
import yaml
from current_native_apk import CurrentNativeApk
from official_source import OfficialSource, ROOT
from refresh_current_battle_bgm_assets import sha, encode

MODULES = {
    'report': ('report-graphics', 'BattleReport/Graphics', ('08bed3d34131c6f4', '53995e743aa5f4d7')),
    'element-feedback': ('element-feedback', 'ElementFeedback/Resources/Combat/ElementFeedback',
                         ('01203c820e107bfd', '5100748872e5a73c', 'cd9cbaa861506e25')),
}


def refresh(module):
    source = OfficialSource()
    name, directory, identities = MODULES[module]
    history_path = 'assets/reference/battle-hud/' + name + '-source-manifest.json'
    receipt_path = 'assets/reference/battle-hud/current-' + module + '-remaining-pngs-source-manifest.json'
    assert not (ROOT / receipt_path).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, staged = {}, [], {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw)
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(history_path))
    previous = {r['path']: r for r in history.get('native_assets', history['outputs'])}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        for identity in identities:
            path = 'unity/Assets/Official/Combat/' + directory + '/Texture_' + identity + '.png'
            raw, meta = read(path), read(path + '.meta')
            assert sha(raw) == previous[path]['sha256']
            if path + '.meta' in previous:
                assert previous[path + '.meta']['sha256'] in {sha(meta), sha(meta.replace(b'\r\n', b'\n'))}
            old, = [r for r in history['inputs'] if r.get('object_sha256', r.get('sha256', '')).startswith(identity)]
            obj, = [o for o in apk.objects(old['bundle']) if str(o.path_id) == old['path_id']]
            assert obj.type.name == 'Texture2D'
            native = obj.read()
            assert native.m_ImageCount == 1 and native.m_TextureDimension == 2
            image = native.image
            installed = Image.open(BytesIO(raw))
            assert installed.format == 'PNG' and image.size == installed.size and image.mode == installed.mode == 'RGBA'
            importer = yaml.safe_load(meta)['TextureImporter']
            assert importer['mipmaps']['enableMipMap'] == 0
            values = dict(sRGBTexture=native.m_ColorSpace,
                filterMode=native.m_TextureSettings.m_FilterMode, aniso=native.m_TextureSettings.m_Aniso,
                mipBias=native.m_TextureSettings.m_MipBias,
                **{'wrap' + a: getattr(native.m_TextureSettings, 'm_Wrap' + a) for a in 'UVW'})
            updated_meta = meta
            for key, value in values.items():
                assert value is not None
                pattern = rb'(?m)^(    ' + key.encode() + rb': )[^\r\n]+'
                updated_meta, count = re.subn(pattern, lambda m: m[1] + str(value).encode(), updated_meta)
                assert count == 1, key
            updated_importer = yaml.safe_load(updated_meta)['TextureImporter']
            assert updated_importer['mipmaps']['sRGBTexture'] == native.m_ColorSpace
            assert all(updated_importer['textureSettings'][k] == v for k, v in values.items() if k != 'sRGBTexture')
            assert re.search(rb'(?m)^guid: \w+', updated_meta)[0] == re.search(rb'(?m)^guid: \w+', meta)[0]
            stream = BytesIO()
            image.save(stream, format='PNG')
            payload = raw if image.tobytes() == installed.tobytes() else stream.getvalue()
            staged[path] = payload
            staged[path + '.meta'] = updated_meta
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(payload), meta_sha256=sha(updated_meta),
                previous_meta_sha256=sha(meta), sampler=values,
                source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), native_name=native.m_Name,
                pixels_sha256=sha(image.tobytes()), size=list(image.size), mode=image.mode,
                format='Existing single-layer RGBA PNG, dimensions, importer layout, GUID and loading path retained; sampler and color space synchronized to current native fields'))
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Input changed', path)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator_sha256=sha(Path(__file__).read_bytes()),
        inputs=[dict(path=p, sha256=h) for p, h in inputs.items()], outputs=outputs,
        format_changed=False,
        operation='Replace only existing PNG carriers identified by historical full native-object hashes and installed output hashes. Decode the recorded current native objects; retain identical PNG bytes and importer layout, synchronizing sampling/color-space values. Only the installed single layer is represented, without adding unused mip containers. Sprite geometry, font state and other consumers maintain independent provenance. Same format: no runtime validation.')
    for path, payload in staged.items():
        if sha(payload) != inputs[path]:
            (ROOT / path).write_bytes(payload)
    (ROOT / receipt_path).write_bytes(encode(proof))
    print('Current', module, 'PNG carriers:', len(outputs), 'changed:', sum(r['previous_sha256'] != r['sha256'] for r in outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--module', choices=MODULES, required=True)
    refresh(parser.parse_args().module)
