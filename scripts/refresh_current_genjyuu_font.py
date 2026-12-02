"""Recover the existing GenJyuu font's actual current empty atlas and local binding."""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import subprocess

from UnityPy.classes.PPtr import PPtr

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_weapon_meshes import documents, same_native_fields
from replace_current_native_images import serialization_format


BASE = 'unity/Assets/Official/Dungeons/884_156692/TextMesh Pro/Assets/Fonts & Materials/'
FONT = BASE + 'GenJyuuGothic-P-Medium SDF.asset'
MATERIAL = BASE + 'GenJyuuGothic-P-Medium SDF Material.mat'
ATLAS = BASE + 'GenJyuuGothic-P-Medium SDF Atlas.texture.asset'
HISTORY = 'assets/reference/dungeon-ui/884_156692/source-manifest.json'
RECEIPT = 'assets/reference/current-genjyuu-font-atlas-source-manifest.json'
REFERENCE = 'unity/Assets/Official/World/Map/13/NativeText/FZY4K-Dynamic.asset'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def guid(raw):
    return re.search(rb'(?m)^guid: ([a-f0-9]{32})', raw)[1].decode()


def refresh(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    source = OfficialSource()
    assert not (ROOT / RECEIPT).exists() and not (ROOT / ATLAS).exists() and not (ROOT / (ATLAS + '.meta')).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent source edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    before, font_meta = read(FONT), read(FONT + '.meta')
    original, = [r for r in history['outputs'] if r['path'] == FONT]
    assert sha(before) == original['sha256'] and sha(font_meta) == original['meta_sha256']
    old = documents(before)[11400000]['MonoBehaviour']
    material_meta = read(MATERIAL + '.meta')
    read(MATERIAL)
    assert old['material']['guid'] == guid(material_meta)
    assert len(old['m_AtlasTextures']) == 1
    pointer = old['m_AtlasTextures'][0]
    assert pointer['fileID'] == 2800000 and pointer['type'] == '3'
    atlas_guid = pointer['guid']
    collision = subprocess.run(['rg', '-l', '-F', 'guid: ' + atlas_guid, 'unity/Assets', '-g', '*.meta'], cwd=ROOT, capture_output=True)
    assert collision.returncode == 1, ('Existing atlas loading identity requires recovery', collision.stdout.decode())
    reference_script = documents(read(REFERENCE))[11400000]['MonoBehaviour']['m_Script']
    assert reference_script['fileID'] == 11500000 and reference_script['type'] == '3'
    schemas = CurrentSchemas()
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        font = apk.asset('textmesh_pro_assets_fonts_&_materials', '/GenJyuuGothic-P-Medium SDF.asset')
        fields = schemas.read(font)
        owned = PPtr(**fields['material'], assetsfile=font.assets_file).deref()
        atlas = PPtr(**fields['m_AtlasTextures'][0], assetsfile=font.assets_file).deref()
        assert font.type.name == 'MonoBehaviour' and owned.type.name == 'Material' and atlas.type.name == 'Texture2D'
        assert fields['m_GlyphTable'] == fields['m_CharacterTable'] == [] and fields['m_AtlasPopulationMode'] == 1
        actual_script = PPtr(**fields['m_Script'], assetsfile=font.assets_file).read()
        assert actual_script.m_ClassName == 'TMP_FontAsset' and actual_script.m_Namespace == 'TMPro'

        def relocate(value):
            if isinstance(value, dict):
                if set(value) == {'m_FileID', 'm_PathID'}:
                    if not value['m_PathID']:
                        return dict(fileID=0)
                    obj = PPtr(**value, assetsfile=font.assets_file).deref()
                    if obj is owned:
                        return deepcopy(old['material'])
                    if obj is atlas:
                        return deepcopy(pointer)
                    if obj.path_id == actual_script.object_reader.path_id and obj.type.name == 'MonoScript':
                        return deepcopy(old['m_Script'])
                    raise ValueError('Unexpected current font dependency: ' + str(obj.path_id))
                return {k: relocate(v) for k, v in value.items()}
            if isinstance(value, list):
                return [relocate(v) for v in value]
            return value

        same_native_fields(relocate(fields), old)
        texture = atlas.read()
        assert texture.m_Width == texture.m_Height == 0 and texture.m_TextureFormat == 1 and texture.m_IsReadable
        assert texture.image_data == b'' and texture.m_StreamData.size == 0 and not texture.m_StreamData.path
        cache = source.prepared_path / 'native-conversion/all-assets/windows-textures'
        inventory = json.loads(read((cache / 'source-manifest.json').relative_to(ROOT).as_posix()))
        assert inventory['manifest'] == source.version and inventory['completed']
        assert sha(read((cache.parent / 'inventory.json').relative_to(ROOT).as_posix())) == inventory['inventory_sha256']
        converted, = [r for r in inventory['textures'] if r['source']['cab'].lower() == atlas.assets_file.name.lower()
            and str(r['source']['path_id']) == str(atlas.path_id)]
        assert converted['source']['object_sha256'] == sha(atlas.get_raw_data())
        output, = [r for r in converted['outputs'] if r['path'].endswith('.asset')]
        texture_payload = read((cache / output['path']).relative_to(ROOT).as_posix())
        assert sha(texture_payload) == output['sha256'] and converted['pixels_sha256'] == sha(b'')
        font_payload = re.sub(rb'(?m)^  m_Script: [^\r\n]*',
            ('  m_Script: {fileID: 11500000, guid: ' + reference_script['guid'] + ', type: 3}').encode(), before)
        font_payload, count = re.subn(rb'(guid: ' + atlas_guid.encode() + rb', type: )3', rb'\g<1>2', font_payload)
        assert count == 1 and serialization_format(before) == serialization_format(font_payload)
        atlas_meta = ('fileFormatVersion: 2\nguid: ' + atlas_guid + '\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 2800000\n  userData: \n  assetBundleName: \n  assetBundleVariant: \n').encode()
        objects = [dict(type=o.type.name, source=apk.provenance(o), object_sha256=sha(o.get_raw_data())) for o in (font, owned, atlas)]
        config = apk.asset('textmesh_pro_rawfonts_fontassetfontconfig', '/FontAssetFontConfig.json')
        item = json.loads(config.read().m_Script)['FontAssetInfoDict'][fields['m_Name']]
        ttf = apk.asset('textmesh_pro_fonts_genjyuugothic-p-medium', '/' + Path(item['FontPath']).name)
        ttf_data = bytes(ttf.read().m_FontData)
        assert len(ttf_data) == item['Length'] and hashlib.md5(ttf_data).hexdigest() == item['Hash']
        # Validation-only current source font. Do not add an unused TTF to the game.
        (work / 'GenJyuuGothic-P-Medium.ttf').write_bytes(ttf_data)
        ttf_proof = dict(source=apk.provenance(ttf), object_sha256=sha(ttf.get_raw_data()), sha256=sha(ttf_data), bytes=len(ttf_data), config=item,
            config_source=apk.provenance(config), config_object_sha256=sha(config.get_raw_data()))
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
        material_selection = [dict(path=MATERIAL, candidates=[dict(current=dict(source=apk.provenance(owned),
            cab=owned.assets_file.name.lower(), path_id=str(owned.path_id), object_sha256=sha(owned.get_raw_data()),
            fields=owned.read_typetree()), changes=[])])]
    read('scripts/refresh_current_genjyuu_font.py')
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    inputs.pop(FONT)
    outputs = [dict(path=FONT, previous_sha256=sha(before), sha256=sha(font_payload), meta_sha256=sha(font_meta),
        source=objects[0]['source'], object_sha256=objects[0]['object_sha256'],
        adaptation='Complete current native fields match; bind the existing common TMP_FontAsset script and retain the atlas GUID with native Texture2D PPtr type'),
        dict(path=ATLAS, sha256=sha(texture_payload), meta_sha256=sha(atlas_meta), source=objects[2]['source'],
            object_sha256=objects[2]['object_sha256'], cab=converted['source']['cab'], pixels_sha256=sha(b''), cached_output=output,
            dependency_for=[FONT, MATERIAL], format='Actual official 0x0 readable Alpha8 dynamic atlas; existing missing-PNG GUID recovered')]
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        native_objects=objects, validation_font=ttf_proof, outputs=outputs, validation_required=True,
        operation='Recover only the missing atlas required by the existing GenJyuu font/Material, using its actual current native pointers. Preserve its empty dynamic state and loading GUID, and bind the common existing TMP script. PNG-reference to native Texture2D format change requires actual Unity import, dynamic glyph rendering and cache lifecycle validation. The current configured source TTF is extracted only into the isolated validation directory.')
    assert (ROOT / FONT).read_bytes() == before
    (ROOT / ATLAS).write_bytes(texture_payload)
    (ROOT / (ATLAS + '.meta')).write_bytes(atlas_meta)
    (ROOT / FONT).write_bytes(font_payload)
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    (work / 'genjyuu-material-selection.json').write_text(json.dumps(material_selection), encoding='utf-8')
    print('Recovered current GenJyuu font and required empty native atlas; changed-container Unity validation required', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    refresh(parser.parse_args().work)
