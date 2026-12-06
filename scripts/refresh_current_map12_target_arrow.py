"""Replace the installed target arrow with the current logical Sprite image."""
import hashlib
import io
import json
import struct
import subprocess
from pathlib import Path

from PIL import Image

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource

HISTORY = 'assets/reference/official-map/map12-team-target-prefabs-source-manifest.json'
GEOMETRY = 'unity/Assets/Official/World/Map/12/Source/team-target-sprite-geometry.json'
NATIVE = 'unity/Assets/Official/World/Map/12/Source/native-team-ui-prefabs.json'
PNG = 'unity/Assets/Official/World/Map/12/UI/Team/Sprites/ImgArrow-c6743d23bd.png'
RECEIPT = 'assets/reference/official-map/current-map12-target-arrow-source-manifest.json'
IDENTITY = 'CAB-b162472e6e43e3e3d8cef5582d2f004d:7644751697196712385'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    source = OfficialSource()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent change', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    geometry = json.loads(read(GEOMETRY))
    native = json.loads(read(NATIVE))
    row, = [r for r in geometry['sprites'] if r['identity'] == IDENTITY]
    reference, = [r for r in native['externalReferences'] if r['identity'] == IDENTITY]
    old_png = read(PNG)
    old_meta = read(PNG + '.meta')
    expected = {r['path']: r['sha256'] for r in history['outputs']}
    assert sha(old_png) == expected[PNG] and sha(old_meta) == expected[PNG + '.meta']
    sprite_path = 'unity/' + row['path']
    carrier, carrier_meta = read(sprite_path), read(sprite_path + '.meta')
    original = reference['source']
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        apk.load(original['bundle'])
        obj, = [o for o in apk.objects(original['bundle']) if str(o.path_id) == original['path_id']]
        assert obj.type.name == 'Sprite'
        data = obj.read_typetree()
        assert data['m_Name'] == row['name']
        assert data['m_Rect']['width'] == row['rect']['width'] and data['m_Rect']['height'] == row['rect']['height']
        assert data['m_Border'] == row['border'] and data['m_PixelsToUnits'] == row['ppu']
        assert data['m_Pivot'] == {'x': row['pivot']['x'] / row['rect']['width'], 'y': row['pivot']['y'] / row['rect']['height']}
        rd = data['m_RD']
        assert rd['m_VertexData']['m_VertexCount'] == len(row['vertices'])
        assert bytes(rd['m_IndexBuffer']) == b''.join(struct.pack('<H', i) for i in row['triangles'])
        positions = b''.join(struct.pack('<fff', v['x'], v['y'], 0) for v in row['vertices'])
        assert bytes(rd['m_VertexData']['m_DataSize']).startswith(positions)
        assert not data['m_PhysicsShape'] and not data['m_Bones']
        image = obj.read().image
        with Image.open(io.BytesIO(old_png)) as previous:
            assert image.mode == previous.mode == 'RGBA' and image.size == previous.size == (38, 22)
        buf = io.BytesIO()
        image.save(buf, format='PNG')
        payload = buf.getvalue()
        proof = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                     pixels_sha256=sha(image.tobytes()), mode=image.mode, size=list(image.size))
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    receipt = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        generator=dict(path='scripts/refresh_current_map12_target_arrow.py', sha256=sha(Path(__file__).read_bytes())),
        inputs=inputs, source=proof, outputs=[dict(path=PNG, previous_sha256=sha(old_png), sha256=sha(payload),
            meta_sha256=sha(old_meta))], carrier=dict(path=sprite_path, sha256=sha(carrier), meta_sha256=sha(carrier_meta)),
        operation='Replace only the existing logical arrow PNG using the current referenced Sprite and atlas. Preserve RGBA dimensions, importer, Sprite carrier, GUID and geometry; atlas packing is resolved before extraction.')
    (ROOT / PNG).write_bytes(payload)
    (ROOT / RECEIPT).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Updated installed Map12 target arrow', flush=True)


if __name__ == '__main__':
    main()
