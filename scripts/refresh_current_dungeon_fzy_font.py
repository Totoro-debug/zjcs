"""Replace only the remaining installed dungeon FZY font's same-format native fields."""
import argparse
from copy import deepcopy
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import struct

import yaml
from PIL import Image
from UnityPy.classes.PPtr import PPtr
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_source import ROOT, OfficialSource
from prepare_current_partner_native import documents
from prepare_partner_card_native import Dumper
from refresh_current_existing_sdf_fonts import SCRIPT, guid, overlay
from refresh_current_home_tip_source_objects import sha, encode
from refresh_current_weapon_meshes import same_native_fields
from replace_current_native_images import serialization_format
from stage_current_npc_skeleton_data import schema_inputs

BASE = 'unity/Assets/Official/Dungeons/884/TextMesh Pro/Assets/Fonts & Materials/'
FONT = BASE + 'FZY4K SDF - dynamic_0.asset'
MATERIAL = BASE + 'FZY4K SDF Material_2.mat'
ATLAS = BASE + 'FZY4K SDF - dynamic Atlas_0.png'
PROOF = 'assets/reference/current-dungeon-dynamic-font-material-source-manifest.json'
RECEIPT = 'assets/reference/dungeon-ui/current-legacy-fzy-font-source-manifest.json'


def refresh(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    os.utime(work, None)
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent font input change', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    before, metadata = read(FONT), read(FONT + '.meta')
    old = documents(before.decode().replace('\r\n', '\n'))[11400000]['MonoBehaviour']
    proof = json.loads(read(PROOF))
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    material_row, = [r for r in proof['outputs'] if r['path'] == MATERIAL]
    material_source, = material_row['sources']
    atlas_row, = [r for r in proof['textures'] if r['path'] == ATLAS]
    material_raw, material_meta = read(MATERIAL), read(MATERIAL + '.meta')
    atlas_raw, atlas_meta = read(ATLAS), read(ATLAS + '.meta')
    for row, raw, meta in ((material_row, material_raw, material_meta), (atlas_row, atlas_raw, atlas_meta)):
        assert sha(raw) == row['sha256'] and sha(meta) == row['meta_sha256']
    assert old['material'] == dict(fileID=2100000, guid=guid(material_meta), type=2)
    assert old['m_AtlasTextures'] == [dict(fileID=2800000, guid=guid(atlas_meta), type=3)]
    material = documents(material_raw.decode().replace('\r\n', '\n'))[2100000]['Material']
    assert material['m_SavedProperties']['m_TexEnvs']['_MainTex']['m_Texture'] == old['m_AtlasTextures'][0]
    read(SCRIPT)
    script_pointer = dict(fileID=11500000, guid=guid(read(SCRIPT + '.meta')), type=3)
    for item in schema_inputs(source):
        assert sha(read(item['path'])) == item['sha256']
    managed = source.prepared_path / 'native-conversion/changed-inputs/Managed'
    if not managed.is_dir():
        managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for path in sorted(managed.glob('*.dll')):
        read(path.relative_to(ROOT).as_posix())
    schemas = CurrentSchemas()
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        font, = [o for o in apk.objects(material_source['source']['bundle'])
                 if o.type.name == 'MonoBehaviour' and str(o.path_id) == '-1054575886599457342']
        fields = schemas.read(font)
        assert fields['m_Name'] == old['m_Name'] and fields['m_Version'] == old['m_Version']
        native_script = PPtr(**fields['m_Script'], assetsfile=font.assets_file).deref()
        typ = native_script.read()
        assert (typ.m_Namespace, typ.m_ClassName) == ('TMPro', 'TMP_FontAsset')
        native_material = PPtr(**fields['material'], assetsfile=font.assets_file).deref()
        assert str(native_material.path_id) == material_source['source']['path_id']
        assert sha(native_material.get_raw_data()) == material_source['object_sha256']
        atlas, = [PPtr(**p, assetsfile=font.assets_file).deref() for p in fields['m_AtlasTextures']]
        assert str(atlas.path_id) == atlas_row['source']['path_id'] and sha(atlas.get_raw_data()) == atlas_row['object_sha256']
        native_atlas = dict(native_material.read().m_SavedProperties.m_TexEnvs)['_MainTex'].m_Texture.deref()
        assert (native_atlas.assets_file.name, native_atlas.path_id) == (atlas.assets_file.name, atlas.path_id)
        texture = atlas.read(check_read=False)
        png = Image.open(BytesIO(atlas_raw)).convert('RGBA').transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        # A PNG stores Alpha8 as white RGB plus native alpha; UnityPy's image
        # convenience decoder uses black RGB. Compare the actual native bytes.
        assert texture.m_TextureFormat == 1 and texture.m_MipCount == 1
        native_pixels = bytes(texture.image_data)
        assert len(native_pixels) == texture.m_Width * texture.m_Height
        assert png.size == (texture.m_Width, texture.m_Height)
        assert png.tobytes() == b''.join(bytes((255, 255, 255, alpha)) for alpha in native_pixels)
        assert sha(native_pixels) == atlas_row['pixels_sha256']
        importer = yaml.safe_load(atlas_meta)['TextureImporter']
        settings, sampler = importer['textureSettings'], texture.m_TextureSettings
        assert settings['filterMode'] == sampler.m_FilterMode and settings['aniso'] == sampler.m_Aniso
        assert struct.pack('<f', settings['mipBias']) == struct.pack('<f', sampler.m_MipBias)
        assert all(settings['wrap' + axis] == getattr(sampler, 'm_Wrap' + axis) for axis in 'UVW')
        assert importer['mipmaps']['enableMipMap'] == 0 and importer['mipmaps']['sRGBTexture'] == texture.m_ColorSpace
        assert len(fields['m_GlyphTable']) == len(old['m_GlyphTable']) == 2
        assert len(fields['m_CharacterTable']) == len(old['m_CharacterTable']) == 2
        assert not fields['m_SourceFontFile']['m_PathID'] and not old['m_SourceFontFile']['fileID']

        def relocate(value):
            if isinstance(value, dict):
                if value.keys() == {'m_FileID', 'm_PathID'}:
                    if not value['m_PathID']:
                        return dict(fileID=0)
                    obj = PPtr(**value, assetsfile=font.assets_file).deref()
                    for original, local in ((native_script, script_pointer), (native_material, old['material']), (atlas, old['m_AtlasTextures'][0])):
                        if (obj.assets_file.name, obj.path_id) == (original.assets_file.name, original.path_id):
                            return deepcopy(local)
                    raise ValueError('Additional native font dependency needs explicit binding')
                return {k: relocate(v) for k, v in value.items()}
            if isinstance(value, list):
                return [relocate(v) for v in value]
            return value

        current = relocate(fields)
        merged = overlay(old, current)
        payload = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\n' +
                   yaml.dump(dict(MonoBehaviour=merged), Dumper=Dumper, allow_unicode=True, sort_keys=False, width=1000000)).encode()
        if b'\r\n' in before:
            payload = payload.replace(b'\n', b'\r\n')
        assert serialization_format(before) == serialization_format(payload), 'Changed format needs separate validation'
        same_native_fields(current, documents(payload.decode().replace('\r\n', '\n'))[11400000]['MonoBehaviour'])
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
        output = dict(path=FONT, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(metadata),
                      source=apk.provenance(font), object_sha256=sha(font.get_raw_data()), guid=guid(metadata),
                      script_pointer=script_pointer, material_path=MATERIAL, atlas_path=ATLAS,
                      native_glyphs=2, native_characters=2, format_change=False, validation_required=False,
                      historical=dict(git_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip(), sha256=sha(before)))
    for path in ('official-source.json', 'scripts/current_component_schemas.py', 'scripts/current_native_apk.py',
                 'scripts/refresh_current_existing_sdf_fonts.py', 'scripts/prepare_partner_card_native.py',
                 'scripts/refresh_current_weapon_meshes.py', 'scripts/replace_current_native_images.py'):
        read(path)
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    inputs.pop(FONT)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    assert (ROOT / FONT).read_bytes() == before
    assert not subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '--', FONT, FONT + '.meta']).strip()
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=[output],
                  schemas=schemas.records, source_proofs=dict(current_material=material_row, current_png=atlas_row),
                  operation='Replace only the existing FZY font with all current native initial fields. Preserve its GUID, local object ID, current owned Material and identical current PNG atlas. Remap the legacy DLL font script to the actual installed TMP_FontAsset with the same serialized field layout. Same format: direct replacement without runtime validation; convert no unused resources.')
    (work / 'current-dungeon-fzy-font-plan.json').write_bytes(encode(result))
    (ROOT / FONT).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes(encode(result))
    print('Installed current FZY font; same format, existing current PNG/material retained', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    refresh(args.work.resolve())
