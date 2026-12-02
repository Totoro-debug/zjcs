"""Recover the actual dynamic-font Material pointer before comparing generated aliases."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct

from UnityPy.classes.PPtr import PPtr

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource


HISTORICAL = 'assets/reference/official-map/map13-native-text-font-source-manifest.json'
RECEIPT = 'assets/reference/current-font-owned-material-identities-source-manifest.json'
PATHS = (
    'unity/Assets/Official/World/Map/13/NativeText/FZY4K-Dynamic.mat',
    'unity/Assets/Official/World/Map/12/UI/Team/FZY4K-Dynamic.mat',
    'unity/Assets/Official/World/Map/14/NativeRadarTips/Font/FZY4K-Dynamic.mat',
    'unity/Assets/Official/Skills/NativeText/FZY4K-Dynamic.mat',
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def recover(work):
    source = OfficialSource()
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    raw = (ROOT / HISTORICAL).read_bytes()
    old = json.loads(raw)
    inputs = {HISTORICAL: sha(raw)}
    history = {r['path']: r for r in json.loads((work / 'existing-material-history-selection.json').read_bytes())['selected']}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        font = apk.asset('textmesh_pro_assets_fonts_&_materials', '/FZY4K SDF - dynamic.asset')
        font_raw = font.get_raw_data()
        original, = [r for r in old['inputs'] if r['source']['path_id'] == str(font.path_id)]
        assert font.type.name == 'MonoBehaviour' and sha(font_raw) == original['object_sha256']
        # The historical reader locates this PPtr at byte 56. Require the whole
        # current object to be identical before using that verified layout.
        file_id, path_id = struct.unpack_from('<iq', font_raw, 56)
        material = PPtr(m_FileID=file_id, m_PathID=path_id, assetsfile=font.assets_file).deref()
        assert material.type.name == 'Material'
        atlas, = [v.m_Texture.deref() for k, v in material.read().m_SavedProperties.m_TexEnvs if k == '_MainTex']
        assert atlas.type.name == 'Texture2D'
        origins = []
        for obj in (font, material, atlas):
            original, = [r for r in old['inputs'] if r['source']['path_id'] == str(obj.path_id)]
            assert sha(obj.get_raw_data()) == original['object_sha256']
            origins.append(dict(source=apk.provenance(obj), type=obj.type.name, object_sha256=sha(obj.get_raw_data()), historical=original))
        current = dict(source=apk.provenance(material), cab=material.assets_file.name.lower(), path_id=str(material.path_id),
            object_sha256=sha(material.get_raw_data()), fields=material.read_typetree(check_read=True))
        selection = []
        for path in PATHS:
            assert sha((ROOT / path).read_bytes()) == history[path]['previous_sha256']
            assert sha((ROOT / (path + '.meta')).read_bytes()) == history[path]['meta_sha256']
            selection.append(dict(path=path, candidates=[dict(current=current, changes=[])],
                recovered_identity=dict(receipt=RECEIPT, font_material_offset=56)))
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    inputs['scripts/recover_current_font_material_identity.py'] = sha(Path(__file__).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, native_objects=origins,
        bindings=[dict(path=path, material_source=current['source'], historical=history[path]['historical']) for path in PATHS],
        operation='Recover the actual Material owned by the current dynamic FZY4K FontAsset. The complete font, Material and atlas native objects match their historical source bytes, allowing the original verified pointer layout. Same-named static and dynamic Materials are distinct objects; use the real font pointer. Existing alias payloads and their dependencies are compared and installed separately. No font, glyph, atlas, source-TTF or runtime regeneration claims.')
    (work / 'font-owned-material-selection.json').write_bytes((json.dumps(selection, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Recovered actual dynamic-font Material pointer for four existing aliases', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    recover(parser.parse_args().work)
