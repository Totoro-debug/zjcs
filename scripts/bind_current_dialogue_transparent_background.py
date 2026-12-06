"""Bind the installed user-adapted dialogue image to its current official Sprite."""
import hashlib
import io
import json
from pathlib import Path
import subprocess

from PIL import Image

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource

HISTORY = 'assets/reference/official-map/dialogue-transparent-background-source-manifest.json'
CURRENT = 'assets/reference/current-remaining-pngs-source-manifest.json'
ORIGINAL = 'unity/Assets/Official/World/Map/14/UI/Sprites/ImgBg_Talk-6b92d03dd9.png'
OUTPUT = 'unity/Assets/Official/StoryUI/Resources/Story/TransparentDialogueBackground.png'
RECEIPT = 'assets/reference/official-map/current-dialogue-transparent-background-source-manifest.json'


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

    history, current = json.loads(read(HISTORY)), json.loads(read(CURRENT))
    assert history['manifest'] == '884_156692'
    source = OfficialSource()
    assert current['manifest'] == source.version and current['apk_sha256'] == source.apk_sha256
    current_row, = [r for r in current['outputs'] if r['path'] == ORIGINAL]
    original_raw, original_meta = read(ORIGINAL), read(ORIGINAL + '.meta')
    output_raw, output_meta = read(OUTPUT), read(OUTPUT + '.meta')
    assert sha(original_raw) == current_row['sha256'] == history['decoded_sha256']
    assert current_row['original_sha256'] == history['raw_sha256']
    expected = {r['path']: r['sha256'] for r in history['outputs']}
    assert sha(output_raw) == expected[OUTPUT]
    assert expected[OUTPUT + '.meta'] in (sha(output_meta), sha(output_meta.replace(b'\r\n', b'\n')))
    assert current_row['meta_sha256'] in (sha(original_meta), sha(original_meta.replace(b'\r\n', b'\n')))
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        previous = history['source']
        apk.load(previous['bundle'])
        obj, = [o for o in apk.objects(previous['bundle']) if str(o.path_id) == previous['path_id']]
        assert obj.type.name == 'Sprite' and obj.read().m_Name == 'ImgBg_Talk'
        provenance = apk.provenance(obj)
        assert provenance['raw_sha256'] == previous['raw_sha256']
        assert sha(obj.get_raw_data()) == history['raw_sha256'] == current_row['original_sha256']
        image = obj.read().image.convert('RGBA')
        with Image.open(io.BytesIO(original_raw)) as installed_original:
            assert installed_original.mode == image.mode and installed_original.size == image.size
            assert installed_original.tobytes() == image.tobytes()
        pixels = bytearray(image.tobytes())
        removed = 0
        for i in range(0, len(pixels), 4):
            if max(pixels[i:i + 3]) < 64:
                removed += pixels[i + 3] != 0
                pixels[i + 3] = 0
        with Image.open(io.BytesIO(output_raw)) as installed:
            assert installed.format == 'PNG' and installed.mode == image.mode and installed.size == image.size
            assert installed.tobytes() == bytes(pixels)
        assert removed == history['removed_pixels']
        native = dict(source=provenance, object_sha256=sha(obj.get_raw_data()),
            pixels_sha256=sha(image.tobytes()), projected_pixels_sha256=sha(pixels),
            mode=image.mode, size=list(image.size), removed_pixels=removed)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    receipt = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        generator=dict(path='scripts/bind_current_dialogue_transparent_background.py', sha256=sha(Path(__file__).read_bytes())),
        inputs=inputs, source=native, outputs=[dict(path=OUTPUT, sha256=sha(output_raw), meta_sha256=sha(output_meta))],
        operation='The current official Sprite and its full bundle match the historical 884 input. Preserve the installed RGBA PNG and importer after reproducing the user-requested shadow transparency on every current pixel; no unused image is converted.')
    (ROOT / RECEIPT).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Bound existing dialogue background to unchanged current Sprite', flush=True)


if __name__ == '__main__':
    main()
