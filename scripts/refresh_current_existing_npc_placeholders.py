"""Replace only installed NPC placeholder PNGs with the current same-format pixels."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess

from PIL import Image
import yaml

from current_native_apk import CurrentNativeApk
from official_manifest import read_asset_manifest
from official_source import ROOT, OfficialSource

HISTORY = 'assets/reference/dungeon-ui/884_156692/source-manifest.json'
RECEIPT = 'assets/reference/dungeon-ui/current-existing-npc-placeholders-source-manifest.json'
PREFIX = 'unity/Assets/Official/Dungeons/884_156692/AppearanceAssets/Npc/npc_middle_model/Atlas/Placeholder/'
NAMES = ('map_placeholder.png', 'npc_10904_placeholder.png', 'npc_8402_placeholder.png')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def refresh(work):
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').exists()
    assert not (ROOT / RECEIPT).exists()
    dirty = subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0')
    historical = json.loads((ROOT / HISTORY).read_bytes())
    rows = {r['path']: r for r in historical['outputs']}
    source = OfficialSource()
    inputs = {HISTORY: sha((ROOT / HISTORY).read_bytes())}
    outputs, writes = [], {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        catalog = source.manifest_bytes('DefaultPackage', apk.archive)
        locations = {r['path']: r for r in read_asset_manifest(catalog)}
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
        for name in NAMES:
            path = PREFIX + name
            assert path not in dirty and path + '.meta' not in dirty
            old = (ROOT / path).read_bytes()
            meta = (ROOT / (path + '.meta')).read_bytes()
            row = rows[path]
            assert sha(old) == row['sha256']
            assert row['meta_sha256'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n')))
            importer = yaml.safe_load(meta)['TextureImporter']
            assert importer['textureType'] == 0 and importer['textureShape'] == 1
            assert importer['nPOTScale'] == 0 and importer['mipmaps']['enableMipMap'] == 0
            assert not importer['spriteSheet']['sprites']
            original_path = 'Assets/' + row['source']
            location = locations[original_path]
            obj = apk.asset(location['bundle'], original_path)
            assert obj.type.name == 'Texture2D'
            texture = obj.read()
            assert texture.m_Name == Path(name).stem
            assert texture.m_TextureDimension == 2 and texture.m_ImageCount == texture.m_MipCount == 1
            assert texture.m_TextureFormat == importer['textureFormat']
            assert texture.m_ColorSpace == importer['mipmaps']['sRGBTexture']
            for native, local in (('m_FilterMode', 'filterMode'), ('m_Aniso', 'aniso'), ('m_MipBias', 'mipBias'),
                    ('m_WrapU', 'wrapU'), ('m_WrapV', 'wrapV'), ('m_WrapW', 'wrapW')):
                assert getattr(texture.m_TextureSettings, native) == importer['textureSettings'][local]
            with Image.open(io.BytesIO(old)) as image:
                assert image.format == 'PNG' and image.mode == 'RGBA'
                previous_size = list(image.size)
            image = texture.image
            assert image.mode == 'RGBA' and image.size == (texture.m_Width, texture.m_Height)
            assert max(image.size) <= importer['maxTextureSize']
            stream = io.BytesIO()
            image.save(stream, format='PNG')
            payload = stream.getvalue()
            with Image.open(io.BytesIO(payload)) as result:
                assert result.format == 'PNG' and result.mode == 'RGBA' and result.tobytes() == image.tobytes()
            outputs.append(dict(path=path, previous_sha256=sha(old), sha256=sha(payload), meta_sha256=sha(meta),
                source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), original_path=original_path,
                official_guid=location['guid'], previous_size=previous_size, size=list(image.size),
                texture_format=texture.m_TextureFormat, mode='RGBA', mips=1, pixels_sha256=sha(image.tobytes()),
                format_change=False))
            writes[path] = payload
            backup = work / 'npc-placeholder-preimages' / path
            backup.parent.mkdir(parents=True, exist_ok=True)
            backup.write_bytes(old)
    for path, digest in inputs.items(): assert sha((ROOT / path).read_bytes()) == digest
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        asset_catalog_sha256=sha(catalog), outputs=outputs,
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        operation='Replace only the three existing NPC placeholder textures by their exact current official asset paths. Retain PNG RGBA format, native texture format, single mip, color space, sampler, import settings, local GUIDs and uncropped texture usage. Native dimensions are pixel data; existing texture imports neither crop nor rescale them. No new or unused NPC assets are converted. Same-format replacements require no runtime validation.')
    for path, payload in writes.items(): (ROOT / path).write_bytes(payload)
    (ROOT / RECEIPT).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Replaced existing same-format NPC placeholder PNGs:', len(outputs), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', required=True, type=Path)
    refresh(p.parse_args().work.resolve())
