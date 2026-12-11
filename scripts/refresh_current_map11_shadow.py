"""Replace the existing Map11 monster shadow PNG from its current native texture."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import subprocess

from PIL import Image
from current_native_apk import CurrentNativeApk
from official_source import OfficialSource, ROOT


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def refresh():
    source = OfficialSource()
    history = ROOT / 'assets/reference/official-map/map11-world-monsters-source-manifest.json'
    history_raw = history.read_bytes()
    previous = json.loads(history_raw)['shadow_prefab']['texture_output']
    target = ROOT / previous['path']
    receipt = ROOT / 'assets/reference/official-map/current-map11-shadow-image-source-manifest.json'
    assert not receipt.exists()
    assert not subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '--',
        str(history), str(target), str(target) + '.meta'], cwd=ROOT)
    old, meta = target.read_bytes(), Path(str(target) + '.meta').read_bytes()
    assert sha(old) == previous['output_sha256']
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        origin = previous['source_provenance']
        obj, = [obj for obj in apk.objects(origin['bundle']) if str(obj.path_id) == origin['path_id']
                and obj.type.name == 'Texture2D']
        value = obj.read()
        assert value.m_Name == 'shadow'
        image = value.image
        with Image.open(BytesIO(old)) as installed:
            assert image.size == installed.size == tuple(previous['size'])
            assert image.mode == installed.mode == previous['mode']
            identical = image.tobytes() == installed.tobytes()
        stream = BytesIO()
        image.save(stream, format='PNG')
        payload = old if identical else stream.getvalue()
        proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, format_changed=False,
            generator_sha256=sha(Path(__file__).read_bytes()), native_union=apk.native_union_identity,
            historical_receipt=dict(path=history.relative_to(ROOT).as_posix(), sha256=sha(history_raw)),
            outputs=[dict(path=previous['path'], previous_sha256=sha(old), sha256=sha(payload),
                meta_sha256=sha(meta), source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                pixels_sha256=sha(image.tobytes()), size=list(image.size), mode=image.mode)],
            operation='Replace only the installed monster shadow PNG from its recorded bundle and native Texture2D identity. Preserve PNG dimensions, channels, importer, GUID and loading path. Identical pixels retain installed bytes. Prefab, animation and shadow-follow rules have separate provenance.')
    assert history.read_bytes() == history_raw and target.read_bytes() == old
    assert Path(str(target) + '.meta').read_bytes() == meta
    if payload != old:
        target.write_bytes(payload)
    receipt.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('Current Map11 shadow image installed; changed:', payload != old, flush=True)


if __name__ == '__main__':
    refresh()
