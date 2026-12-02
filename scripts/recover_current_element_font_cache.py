"""Bind the existing prewarmed font cache to unchanged current official inputs."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_weapon_meshes import documents, same_native_fields


BASE = 'unity/Assets/Official/Combat/ElementFeedback/Resources/Combat/ElementFeedback/'
FONT = BASE + 'Font_993fe9f48bba80bc.asset'
MATERIAL = BASE + 'Material_57b7f2adeb457a8f.mat'
HISTORY = 'assets/reference/battle-hud/element-feedback-source-manifest.json'
IDENTITY = 'assets/reference/current-font-owned-material-identities-source-manifest.json'
RECEIPT = 'assets/reference/current-element-font-cache-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def recover(work):
    source = OfficialSource()
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent source edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    identity, old = json.loads(read(IDENTITY)), json.loads(read(HISTORY))
    assert identity['manifest'] == source.version and identity['apk_sha256'] == source.apk_sha256
    config = json.loads(read(BASE + 'element-feedback.json'))
    item, = config['fonts']
    assert item['key'] + '.asset' == Path(FONT).name and item['material'] + '.mat' == Path(MATERIAL).name
    raw, meta = read(FONT), read(FONT + '.meta')
    headers = re.findall(rb'(?m)^--- !u!(\d+) &(-?\d+)', raw)
    atlas_header, = [h for h in headers if h[0] == b'28']
    file_id = int(atlas_header[1])
    assert headers == [atlas_header, (b'114', b'11400000')]
    normalized = re.sub(rb'(?m)^--- !u!28 &-?\d+', b'--- !u!28 &2800000', raw)
    parsed = documents(normalized)
    font, texture = parsed[11400000]['MonoBehaviour'], parsed[2800000]['Texture2D']
    atlas_guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
    assert len(font['m_AtlasTextures']) == 1 and font['m_AtlasTextures'][0]['fileID'] == file_id
    assert font['m_AtlasTextures'][0].get('guid', atlas_guid) == atlas_guid
    material_guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(MATERIAL + '.meta'))[1].decode()
    assert font['material'] == dict(fileID=2100000, guid=material_guid, type='2')
    original_json = json.loads(item['fontJson'])
    same_native_fields(original_json['m_FaceInfo'], font['m_FaceInfo'])
    for field in ('m_GlyphTable', 'm_CharacterTable'):
        for row in original_json[field]:
            key = 'm_Index' if field == 'm_GlyphTable' else 'm_Unicode'
            retained, = [r for r in font[field] if int(r[key]) == row[key]]
            same_native_fields(row, retained)
    assert int(font['m_AtlasPopulationMode']) == item['population'] == 1
    assert int(font['m_AtlasWidth']) == int(font['m_AtlasHeight']) == item['width'] == item['height'] == 2048
    assert int(font['m_AtlasPadding']) == item['padding'] == 4
    assert int(font['m_AtlasRenderMode']) == item['renderMode'] == 4165
    assert int(texture['m_TextureFormat']) == 1 and int(texture['m_Width']) == int(texture['m_Height']) == 2048
    assert int(texture['m_MipCount']) == 1 and int(texture['m_IsReadable']) == 1
    pixels = bytes.fromhex(texture['_typelessdata'])
    assert len(pixels) == 2048 * 2048
    source_font_path = 'unity/' + item['sourcePath']
    source_font = read(source_font_path)
    assert sha(source_font) == item['sourceSha256']
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for row in identity['native_objects']:
            historical, = [r for r in old['inputs'] if r['bundle'] == row['source']['bundle'] and r['path_id'] == row['source']['path_id']]
            assert historical['sha256'] == row['object_sha256']
            apk.load(row['source']['bundle'])
            obj, = [o for o in apk.objects(row['source']['bundle']) if str(o.path_id) == row['source']['path_id']]
            assert sha(obj.get_raw_data()) == row['object_sha256']
            if row['type'] == 'Texture2D':
                origin, native = apk.provenance(obj), obj.read()
        ttf = apk.asset('textmesh_pro_fonts_fzy4k', '/FZY4K.TTF')
        assert bytes(ttf.read().m_FontData) == source_font
        initial = native.get_image_data()
        for row in original_json['m_GlyphTable']:
            r = row['m_GlyphRect']
            for y in range(r['m_Y'] - 4, r['m_Y'] + r['m_Height'] + 4):
                start = y * 2048 + r['m_X'] - 4
                end = start + r['m_Width'] + 8
                assert pixels[start:end] == initial[start:end], row['m_Index']
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    read('unity/Assets/Game/Editor/Combat/OfficialBattleElementFeedbackAssetTools.cs')
    read('scripts/recover_current_element_font_cache.py')
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        bindings=[dict(path=FONT, sha256=sha(raw), meta_sha256=sha(meta), source=origin,
            embedded=True, file_id=file_id, class_id=28,
            local_cache='Existing dynamic-font prewarming retained: official Font, owned Material and initial atlas objects are byte-identical; source TTF matches current native data; original glyph records and their padded pixels are retained. Extra generated glyphs are local cache data, not official atlas pixels.')],
        operation='Recover the exact embedded Texture2D loading identity for the existing battle font cache. Keep the already generated cache and its owner-font instance. This is a dependency adaptation proof, not replacement or certification of the whole font asset.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    selection = json.loads((work / 'font-owned-material-selection.json').read_bytes())
    selected = [dict(path=MATERIAL, candidates=selection[0]['candidates'])]
    (work / 'element-font-material-selection.json').write_text(json.dumps(selected), encoding='utf-8')
    print('Recovered existing embedded prewarmed atlas identity with unchanged current official inputs', flush=True)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    recover(parser.parse_args().work)
