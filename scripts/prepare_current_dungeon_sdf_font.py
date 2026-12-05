"""Update the installed legacy dungeon TMP font, reusing its current material/atlas."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import re
import subprocess

import yaml
from UnityPy.classes.PPtr import PPtr
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_source import ROOT, OfficialSource
from prepare_current_partner_native import documents
from prepare_partner_card_native import Dumper
from refresh_current_existing_sdf_fonts import overlay, guid, SCRIPT
from refresh_current_weapon_meshes import same_native_fields
from refresh_current_home_tip_source_objects import sha, encode
from replace_current_native_images import serialization_format
from stage_current_npc_skeleton_data import schema_inputs

BASE = 'unity/Assets/Official/Dungeons/884_156692/TextMesh Pro/Assets/Fonts & Materials/'
FONT = BASE + 'MPLUSRounded1c-Medium SDF.asset'
PNG = BASE + 'MPLUSRounded1c-Medium Atlas.png'
MATERIAL = BASE + 'MPLUSRounded1c-Medium Atlas Material.mat'
PROOF = 'assets/reference/current-material-dependency-aliases-source-manifest.json'
RECEIPT = 'assets/reference/dungeon-ui/current-legacy-sdf-font-source-manifest.json'
PLAN = 'dungeon-font-plan.json'


def prepare(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (work / PLAN).exists() and not (ROOT / RECEIPT).exists()
    os.utime(work, None)
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent input edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    previous, metadata = read(FONT), read(FONT + '.meta')
    old = documents(previous.decode('utf-8-sig').replace('\r\n', '\n'))[11400000]['MonoBehaviour']
    proof = json.loads(read(PROOF))
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    material_row, = [r for r in proof['outputs'] if r['path'] == MATERIAL]
    material_raw, material_meta = read(MATERIAL), read(MATERIAL + '.meta')
    assert sha(material_raw) == material_row['sha256'] and sha(material_meta) == material_row['meta_sha256']
    material = documents(material_raw.decode().replace('\r\n', '\n'))[2100000]['Material']
    textures = material['m_SavedProperties']['m_TexEnvs']
    if isinstance(textures, list):
        textures = {k: v for entry in textures for k, v in entry.items()}
    atlas_pointer = textures['_MainTex']['m_Texture']
    material_source, = material_row['sources']
    atlas_binding, = [r for r in material_source['references'] if r['field'].endswith('/_MainTex/m_Texture')]
    assert atlas_binding['pointer'] == atlas_pointer
    atlas_raw, atlas_meta = read(atlas_binding['path']), read(atlas_binding['path'] + '.meta')
    assert guid(atlas_meta) == atlas_pointer['guid']
    assert guid(material_meta) == old['material']['guid']
    assert guid(read(PNG + '.meta')) == old['m_AtlasTextures'][0]['guid']
    read(PNG)
    read(SCRIPT)
    script_pointer = dict(fileID=11500000, guid=guid(read(SCRIPT + '.meta')), type=3)
    schemas = CurrentSchemas()
    for row in schema_inputs(source):
        assert sha(read(row['path'])) == row['sha256']
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        font, = [o for o in apk.objects(material_source['source']['bundle'])
                 if o.type.name == 'MonoBehaviour' and str(o.path_id) == '-1377676961714441466']
        fields = schemas.read(font)
        assert fields['m_Name'] == old['m_Name'] and fields['m_Version'] == old['m_Version']
        assert not fields['m_SourceFontFile']['m_PathID'] and not old['m_SourceFontFile']['fileID']
        native_script = PPtr(**fields['m_Script'], assetsfile=font.assets_file).deref()
        typ = native_script.read()
        assert (typ.m_Namespace, typ.m_ClassName) == ('TMPro', 'TMP_FontAsset')
        native_material = PPtr(**fields['material'], assetsfile=font.assets_file).deref()
        assert str(native_material.path_id) == material_source['source']['path_id']
        assert sha(native_material.get_raw_data()) == material_source['object_sha256']
        atlas, = [PPtr(**p, assetsfile=font.assets_file).deref() for p in fields['m_AtlasTextures']]
        assert str(atlas.path_id) == atlas_binding['source']['path_id']
        material_atlas = dict(native_material.read().m_SavedProperties.m_TexEnvs)['_MainTex'].m_Texture.deref()
        assert material_atlas.path_id == atlas.path_id and material_atlas.assets_file.name == atlas.assets_file.name
        native_texture = atlas.read(check_read=False)
        installed_texture = documents(atlas_raw.decode().replace('\r\n', '\n'))[2800000]['Texture2D']
        assert native_texture.m_Width == native_texture.m_Height == 0
        assert native_texture.m_TextureFormat == 1 and not bytes(native_texture.image_data)
        assert installed_texture['m_Width'] == installed_texture['m_Height'] == 0
        assert installed_texture['m_TextureFormat'] == 1 and not installed_texture['_typelessdata']

        def relocate(value):
            if isinstance(value, dict):
                if value.keys() == {'m_FileID', 'm_PathID'}:
                    if not value['m_PathID']:
                        return dict(fileID=0)
                    obj = PPtr(**value, assetsfile=font.assets_file).deref()
                    for original, target in ((native_script, script_pointer), (native_material, old['material']), (atlas, atlas_pointer)):
                        if obj.path_id == original.path_id and obj.assets_file.name == original.assets_file.name:
                            return deepcopy(target)
                    raise ValueError('Additional font dependency needs explicit binding')
                return {k: relocate(v) for k, v in value.items()}
            if isinstance(value, list):
                return [relocate(v) for v in value]
            return value

        current = relocate(fields)
        merged = overlay(old, current)
        raw = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\n' +
               yaml.dump(dict(MonoBehaviour=merged), Dumper=Dumper, allow_unicode=True, sort_keys=False, width=1000000)).encode()
        if b'\r\n' in previous:
            raw = raw.replace(b'\n', b'\r\n')
        same_native_fields(current, documents(raw.decode().replace('\r\n', '\n'))[11400000]['MonoBehaviour'])
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
        output = dict(path=FONT, previous_sha256=sha(previous), sha256=sha(raw), meta_sha256=sha(metadata), guid=guid(metadata),
                      source=apk.provenance(font), object_sha256=sha(font.get_raw_data()),
                      material_path=MATERIAL, atlas_path=atlas_binding['path'],
                      native_glyphs=len(fields['m_GlyphTable']), native_characters=len(fields['m_CharacterTable']),
                      font_field_format_changed=serialization_format(previous) != serialization_format(raw),
                      validation_required=True, previous_atlas_pointer=old['m_AtlasTextures'][0],
                      atlas_pointer=atlas_pointer, script_pointer=script_pointer,
                      historical=dict(git_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip(), sha256=sha(previous)))
        dependency = dict(atlas_binding, sha256=sha(atlas_raw), meta_sha256=sha(atlas_meta),
                          object_sha256=sha(atlas.get_raw_data()), reused=True)
    for path in ('official-source.json', 'scripts/prepare_current_dungeon_sdf_font.py',
                 'scripts/current_component_schemas.py', 'scripts/current_native_apk.py',
                 'scripts/refresh_current_existing_sdf_fonts.py', 'scripts/prepare_partner_card_native.py',
                 'scripts/refresh_current_weapon_meshes.py', 'scripts/replace_current_native_images.py'):
        if path == 'scripts/prepare_current_dungeon_sdf_font.py':
            inputs[path] = sha((ROOT / path).read_bytes())
        else:
            read(path)
    inputs.pop(FONT)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    (work / 'staged.asset').write_bytes(raw)
    (work / PLAN).write_bytes(encode(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=[output], schemas=schemas.records, atlas_dependency=dependency,
        retained_previous_outputs={p: inputs[p] for p in (PNG, PNG + '.meta')},
        operation='Replace the installed legacy font with all current native initial fields. Preserve its GUID, object ID and current native-owned Material; use the exact existing native atlas already referenced by that Material. Remap the legacy font DLL script to the installed TMP_FontAsset. Validate the PNG-to-native atlas change before installation; convert no additional fonts or textures.')))
    print('Staged current dungeon font; glyphs:', output['native_glyphs'], 'characters:', output['native_characters'],
          'field format changed:', output['font_field_format_changed'], flush=True)


def install(work):
    proof = json.loads((work / PLAN).read_bytes())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    validation = proof['validation']
    assert validation['status'] == 'passed' and validation['visual_review']['passed'] is True
    for path, digest in {**proof['inputs'], **validation['inputs']}.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    row, = proof['outputs']
    assert sha((ROOT / FONT).read_bytes()) == row['previous_sha256']
    raw = (work / 'staged.asset').read_bytes()
    assert sha(raw) == row['sha256']
    (ROOT / FONT).write_bytes(raw)
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Installed current dungeon font', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else prepare)(args.work.resolve())
