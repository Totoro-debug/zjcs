"""Bind the installed Map12 team portrait to the identical current APK texture."""
import hashlib
import io
import json
from pathlib import Path
import subprocess

from PIL import Image

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource

HISTORY = 'assets/reference/official-map/map12-team-panel-prefabs-source-manifest.json'
NATIVE = 'unity/Assets/Official/World/Map/12/Source/native-team-ui-prefabs.json'
PNG = 'unity/Assets/Official/World/Map/12/UI/Team/Sprites/DefaultPortrait-679de31627.png'
RECEIPT = 'assets/reference/official-map/current-map12-default-portrait-source-manifest.json'
IDENTITY = 'CAB-52859016095a1efab4fd5e850bda8122:-315167730358365888'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent change', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history, native = json.loads(read(HISTORY)), json.loads(read(NATIVE))
    dependency, = [r for r in history['dependencies'] if r.get('identity') == IDENTITY and r.get('path') == PNG]
    reference, = [r for r in native['externalReferences'] if r['identity'] == IDENTITY]
    expected = {r['path']: r['sha256'] for r in history['outputs']}
    payload, meta = read(PNG), read(PNG + '.meta')
    assert sha(payload) == dependency['sha256'] == expected[PNG]
    assert sha(meta) == expected[PNG + '.meta']
    source = OfficialSource()
    previous = reference['source']
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        apk.load(previous['bundle'])
        obj, = [o for o in apk.objects(previous['bundle']) if str(o.path_id) == previous['path_id']]
        assert obj.type.name == 'Texture2D' and obj.read().m_Name == 'DefaultPortrait'
        provenance = apk.provenance(obj)
        assert provenance['raw_sha256'] == previous['raw_sha256']
        assert sha(obj.get_raw_data()) == reference['payload_sha256']
        settings = obj.read_typetree()['m_TextureSettings']
        assert {k: settings[v] for k, v in [('filter', 'm_FilterMode'), ('aniso', 'm_Aniso'),
            ('mipBias', 'm_MipBias'), ('wrapU', 'm_WrapU'), ('wrapV', 'm_WrapV'), ('wrapW', 'm_WrapW')]} == dependency['textureSampler']
        image = obj.read().image
        with Image.open(io.BytesIO(payload)) as existing:
            assert image.mode == existing.mode == 'RGBA'
            assert image.size == existing.size == (dependency['decodedPixels']['width'], dependency['decodedPixels']['height'])
            assert image.tobytes() == existing.tobytes()
            assert sha(existing.tobytes()) == dependency['decodedPixels']['rgba_sha256']
        proof = dict(source=provenance, object_sha256=sha(obj.get_raw_data()),
                     pixels_sha256=sha(image.tobytes()), mode=image.mode, size=list(image.size), sampler=settings)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        generator=dict(path='scripts/bind_current_map12_default_portrait.py', sha256=sha(Path(__file__).read_bytes())),
        inputs=inputs, source=proof, outputs=[dict(path=PNG, sha256=sha(payload), meta_sha256=sha(meta))],
        operation='Bind the existing team portrait to the byte-identical current APK bundle and native texture; preserve the installed RGBA PNG and importer after comparing complete pixels and sampler. Other team UI resources are sourced independently.')
    (ROOT / RECEIPT).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Bound current Map12 team default portrait', flush=True)


if __name__ == '__main__':
    main()
