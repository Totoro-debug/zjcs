"""Migrate existing SDF font fields and atlas payloads, retaining verified local TTF bindings."""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import subprocess

import yaml
from UnityPy.classes.PPtr import PPtr

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents
from prepare_partner_card_native import Dumper
from refresh_current_existing_sprites import pointer, texture_equivalent
from refresh_current_weapon_meshes import same_native_fields
from replace_current_native_images import serialization_format
from replace_current_texture_assets import retain_editor_defaults, retain_version_layout


RECEIPT = 'assets/reference/current-existing-sdf-fonts-source-manifest.json'
TTF_RECEIPT = 'assets/reference/current-existing-ttf-fonts-source-manifest.json'
SCRIPT = 'unity/Library/PackageCache/com.unity.textmeshpro@3.0.6/Scripts/Runtime/TMP_FontAsset.cs'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def guid(raw):
    return re.search(rb'(?m)^guid: ([0-9a-f]{32})', raw)[1].decode()


def overlay(previous, current):
    """Keep the installed editor envelope and serialization-version markers."""
    if isinstance(current, dict):
        result = deepcopy(previous)
        if not isinstance(result, dict):
            raise ValueError('Serialized field container changed')
        for key, value in current.items():
            if key not in result:
                raise ValueError('Serialized field added: ' + key)
            if key == 'serializedVersion' and value != result[key]:
                raise ValueError('Serialized version changed')
            result[key] = overlay(result[key], value)
        return result
    if isinstance(current, list):
        if not isinstance(previous, list):
            raise ValueError('Serialized array container changed')
        if current and not previous:
            raise ValueError('New array element schema requires format review')
        return [overlay(previous[min(i, len(previous) - 1)], value) for i, value in enumerate(current)]
    return int(current) if isinstance(current, bool) else current


def stage(work):
    source = OfficialSource()
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    selection = json.loads((work / 'remaining-standalone-font-selection.json').read_bytes())
    owners = json.loads((work / 'standalone-font-guid-owners.json').read_bytes())
    for key, paths in json.loads((work / 'font-source-ttf-guid-owners.json').read_bytes()).items():
        assert key not in owners or owners[key] == paths
        owners[key] = paths
    covered = {r['path']: r for r in json.loads((work / 'whole-repository-old-resource-selection.json').read_bytes())['covered']}
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, pending, proof_cache = {}, {}, [], {}

    def read(path):
        assert path not in dirty, ('Concurrent source edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def owner(reference):
        paths = owners[reference['guid']]
        assert len(paths) == 1, ('Ambiguous installed GUID', reference)
        path, = paths
        assert guid(read(path + '.meta')) == reference['guid']
        return path

    script_raw, script_meta = read(SCRIPT), read(SCRIPT + '.meta')
    assert re.search(rb'\bclass\s+TMP_FontAsset\b', script_raw)
    script_guid = guid(script_meta)
    ttf_proof = json.loads(read(TTF_RECEIPT))
    assert ttf_proof['manifest'] == source.version and ttf_proof['apk_sha256'] == source.apk_sha256
    ttf_rows = {r['font_name']: r for r in ttf_proof['outputs']}
    cache = source.prepared_path / 'native-conversion/all-assets/windows-textures'
    texture_manifest = json.loads(read((cache / 'source-manifest.json').relative_to(ROOT).as_posix()))
    assert texture_manifest['manifest'] == source.version and texture_manifest['completed']
    inventory_raw = read((cache.parent / 'inventory.json').relative_to(ROOT).as_posix())
    assert sha(inventory_raw) == texture_manifest['inventory_sha256']
    inventory = json.loads(inventory_raw)
    union_path = (source.prepared_path / 'native-conversion/source-manifest.json').relative_to(ROOT).as_posix()
    assert inventory['manifest'] == source.version and inventory['input_manifest_sha256'] == sha(read(union_path))
    textures = {(r['source']['cab'].lower(), str(r['source']['path_id'])): r for r in texture_manifest['textures']}
    schemas = CurrentSchemas()
    read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix())
    read((source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix())
    managed = source.prepared_path / 'native-conversion/changed-inputs/Managed'
    if not managed.is_dir():
        managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for path in sorted(managed.glob('*.dll')):
        read(path.relative_to(ROOT).as_posix())

    def queue(path, before, payload, metadata, **details):
        record = dict(path=path, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(metadata), **details)
        if path in outputs:
            assert outputs[path]['sha256'] == record['sha256'], ('Shared font dependency split', path)
            return
        target = work / 'sdf-fonts-staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        outputs[path] = record
        inputs.pop(path, None)

    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        config = apk.asset('textmesh_pro_rawfonts_fontassetfontconfig', '/FontAssetFontConfig.json')
        font_config = json.loads(config.read().m_Script)['FontAssetInfoDict']
        for row in selection:
            path = row['path']
            if any(p in dirty for p in [path, path + '.meta', row['identity']['receipt'], *[h['receipt'] for h in row['historical']]]):
                pending.append(dict(path=path, reason='Concurrent font or historical source edit'))
                continue
            before, metadata = read(path), read(path + '.meta')
            assert len(re.findall(rb'(?m)^--- !u!', before)) == 1
            old = documents(before.decode('utf-8-sig').replace('\r\n', '\n'))[11400000]['MonoBehaviour']
            assert old['m_Script'] == dict(fileID=11500000, guid=script_guid, type=3)
            history = []
            for prior in row['historical']:
                recorded = pointer(json.loads(read(prior['receipt'])), prior['pointer'])
                digest = recorded['sha256'] if isinstance(recorded, dict) else recorded
                assert digest == prior['sha256']
                if digest in (sha(before), sha(before.replace(b'\r\n', b'\n'))):
                    history.append(prior)
            assert history, ('Installed font differs from its historical output', path)
            identity = row['identity']
            assert pointer(json.loads(read(identity['receipt'])), identity['pointer']) == identity['record']
            origin = identity['source']
            font, = [o for o in apk.objects(origin['bundle']) if o.type.name == 'MonoBehaviour' and str(o.path_id) == str(origin['path_id'])]
            fields = schemas.read(font)
            assert fields['m_Name'] == old['m_Name'] and fields['m_Version'] == old['m_Version']
            actual_script = PPtr(**fields['m_Script'], assetsfile=font.assets_file).deref()
            typ = actual_script.read()
            assert (typ.m_Namespace, typ.m_ClassName) == ('TMPro', 'TMP_FontAsset')
            material = PPtr(**fields['material'], assetsfile=font.assets_file).deref()
            assert len(fields['m_AtlasTextures']) == len(old['m_AtlasTextures']) == 1
            atlas = PPtr(**fields['m_AtlasTextures'][0], assetsfile=font.assets_file).deref()
            material_path, atlas_path = owner(old['material']), owner(old['m_AtlasTextures'][0])
            if any(p in dirty for p in (material_path, material_path + '.meta', atlas_path, atlas_path + '.meta')):
                pending.append(dict(path=path, reason='Concurrent font material or atlas edit'))
                continue
            material_raw, material_meta = read(material_path), read(material_path + '.meta')
            installed_material = documents(material_raw.decode().replace('\r\n', '\n'))[2100000]['Material']
            tex_envs = installed_material['m_SavedProperties']['m_TexEnvs']
            if isinstance(tex_envs, list):
                tex_envs = {k: v for entry in tex_envs for k, v in entry.items()}
            assert tex_envs['_MainTex']['m_Texture'] == old['m_AtlasTextures'][0], ('Preserve font/Material atlas instance', path)
            native_texture = dict(material.read().m_SavedProperties.m_TexEnvs)['_MainTex'].m_Texture.deref()
            assert native_texture.path_id == atlas.path_id and native_texture.assets_file.name == atlas.assets_file.name
            material_matches = []
            for proof in covered.get(material_path, {}).get('proofs', []):
                receipt = proof['receipt']
                if receipt not in proof_cache:
                    proof_cache[receipt] = json.loads(read(receipt))
                doc = proof_cache[receipt]
                assert doc['manifest'] == source.version
                installed = pointer(doc, proof['pointer'])
                assert installed['path'] == material_path and installed['sha256'] == sha(material_raw)
                candidates = [installed] + [r for r in doc.get('sources', []) if isinstance(r, dict) and r.get('path') == material_path]
                for candidate in candidates:
                    for record in candidate.get('sources', [candidate]):
                        native_origin = record.get('source', {})
                        if native_origin.get('bundle') == apk.provenance(material)['bundle'] and str(native_origin.get('path_id')) == str(material.path_id):
                            expected = record.get('object_sha256', record.get('original_sha256'))
                            assert not expected or expected == sha(material.get_raw_data())
                            material_matches.append(dict(receipt=receipt, pointer=proof['pointer'], source=native_origin))
            if not material_matches:
                pending.append(dict(path=path, reason='Current font-owned material identity requires binding', material=material_path))
                continue
            local_ttf = old.get('m_SourceFontFile', {})
            ttf_binding = None
            if local_ttf.get('fileID'):
                ttf_path = owner(local_ttf)
                payload = read(ttf_path)
                current_ttf = ttf_rows[fields['m_Name']]
                item = font_config[fields['m_Name']]
                assert current_ttf['config'] == item and sha(payload) == current_ttf['sha256']
                assert len(payload) == item['Length'] and hashlib.md5(payload).hexdigest() == item['Hash']
                assert local_ttf['fileID'] == 12800000 and old['m_SourceFontFileGUID'] == local_ttf['guid']
                assert old.get('m_SourceFontFile_EditorRef', local_ttf) == local_ttf
                ttf_binding = dict(path=ttf_path, sha256=sha(payload), pointer=local_ttf, current_font_source=current_ttf['source'], config=item)

            def relocate(value, field=()):
                if isinstance(value, dict):
                    if value.keys() == {'m_FileID', 'm_PathID'}:
                        if not value['m_PathID']:
                            return deepcopy(local_ttf) if ttf_binding and field == ('m_SourceFontFile',) else dict(fileID=0)
                        obj = PPtr(**value, assetsfile=font.assets_file).deref()
                        for original, target in ((material, old['material']), (atlas, old['m_AtlasTextures'][0]), (actual_script, old['m_Script'])):
                            if obj.path_id == original.path_id and obj.assets_file.name == original.assets_file.name:
                                return deepcopy(target)
                        raise ValueError('Additional current font dependency requires binding')
                    return {k: relocate(v, field + (k,)) for k, v in value.items()}
                if isinstance(value, list):
                    return [relocate(v, field + (str(i),)) for i, v in enumerate(value)]
                if ttf_binding and field == ('m_SourceFontFileGUID',):
                    return local_ttf['guid']
                return value

            try:
                current_fields = relocate(fields)
                merged = overlay(old, current_fields)
            except ValueError as error:
                pending.append(dict(path=path, reason=str(error)))
                continue
            font_payload = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\n' +
                yaml.dump(dict(MonoBehaviour=merged), Dumper=Dumper, allow_unicode=True, sort_keys=False, width=1000000)).encode()
            if b'\r\n' in before:
                font_payload = font_payload.replace(b'\n', b'\r\n')
            if serialization_format(before) != serialization_format(font_payload):
                pending.append(dict(path=path, reason='Font serialized field layout changed; validation required'))
                continue
            parsed = documents(font_payload.decode().replace('\r\n', '\n'))[11400000]['MonoBehaviour']
            same_native_fields(current_fields, parsed)
            tex = textures[(atlas.assets_file.name.lower(), str(atlas.path_id))]
            assert tex['source']['object_sha256'] == sha(atlas.get_raw_data())
            converted, = [r for r in tex['outputs'] if r['path'].endswith('.asset')]
            texture_payload = read((cache / converted['path']).relative_to(ROOT).as_posix())
            assert sha(texture_payload) == converted['sha256']
            atlas_before, atlas_meta = read(atlas_path), read(atlas_path + '.meta')
            assert len(re.findall(rb'(?m)^--- !u!', atlas_before)) == 1
            local_id = re.search(rb'(?m)^--- !u!28 &(-?\d+)', atlas_before)[1]
            texture_payload, count = re.subn(rb'(?m)^--- !u!28 &-?\d+', b'--- !u!28 &' + local_id, texture_payload)
            assert count == 1
            texture_payload = retain_version_layout(atlas_before, retain_editor_defaults(atlas_before, texture_payload))
            if serialization_format(atlas_before) != serialization_format(texture_payload):
                pending.append(dict(path=path, reason='Atlas serialized layout or texture format changed; validation required'))
                continue
            assert texture_equivalent(texture_payload, (cache / converted['path']).read_bytes())
            pixels = bytes.fromhex(re.search(rb'(?m)^  _typelessdata: [\'\"]?([0-9a-f]*)[\'\"]?\r?$', texture_payload)[1].decode())
            assert sha(pixels) == tex['pixels_sha256']
            offset = 0
            for mip in tex['mips']:
                size = mip.get('native_size', mip.get('rgba_size'))
                assert sha(pixels[offset:offset + size]) == mip.get('native_sha256', mip.get('rgba_sha256'))
                offset += size
            assert offset == len(pixels)
            if b'\r\n' in atlas_before:
                texture_payload = texture_payload.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            queue(path, before, font_payload, metadata, source=apk.provenance(font), object_sha256=sha(font.get_raw_data()),
                historical=history, material_path=material_path, material_proofs=material_matches, atlas_path=atlas_path,
                local_ttf_binding=ttf_binding, native_glyphs=len(fields['m_GlyphTable']), native_characters=len(fields['m_CharacterTable']),
                format='Same standalone TMP_FontAsset schema, version, GUID and native-owned Material/atlas instances; complete current initial fields with verified local editor TTF binding retained')
            queue(atlas_path, atlas_before, texture_payload, atlas_meta, source=apk.provenance(atlas), object_sha256=sha(atlas.get_raw_data()),
                pixels_sha256=tex['pixels_sha256'], mips=tex['mips'], cached_output=converted,
                dependency_for=path, format='Same standalone Texture2D serialization layout and native format; complete current atlas fields and mip payload')
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for name in ('scripts/refresh_current_existing_sdf_fonts.py', 'scripts/prepare_partner_card_native.py', 'scripts/prepare_unity_map13_native_sprite_yaml.py', 'scripts/current_component_schemas.py',
                 'scripts/official_unity_schema.py', 'scripts/current_native_apk.py', 'scripts/official_apk.py',
                 'scripts/prepare_current_partner_native.py', 'scripts/refresh_current_weapon_meshes.py',
                 'scripts/replace_current_native_images.py', 'scripts/replace_current_texture_assets.py',
                 'scripts/refresh_current_existing_sprites.py'):
        read(name)
    assert outputs
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=list(outputs.values()), pending=pending,
        schemas=schemas.records, operation='Migrate only existing standalone SDF font/atlas pairs to complete current native initial fields and pixels. Keep the same serialized font version, field layout, texture format, loading GUIDs and local file IDs. Preserve existing editor/runtime TTF references only after matching complete current configured TTF bytes, length and MD5; verify the actual font-owned Material and same local atlas instance. Same format: direct replacement without runtime validation. Additional dependencies, cached font owners and changed formats remain separate scopes; no unused resources are converted.')
    (work / 'current-existing-sdf-fonts-plan.json').write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Staged existing font/atlas assets:', len(outputs), 'changed:', sum(r['sha256'] != r['previous_sha256'] for r in outputs.values()), 'pending:', len(pending), flush=True)


def install(work):
    assert not (ROOT / RECEIPT).exists()
    proof = json.loads((work / 'current-existing-sdf-fonts-plan.json').read_bytes())
    source = OfficialSource()
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    for path, digest in proof['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in proof['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha((work / 'sdf-fonts-staged' / row['path']).read_bytes()) == row['sha256']
    for row in proof['outputs']:
        if row['previous_sha256'] != row['sha256']:
            (ROOT / row['path']).write_bytes((work / 'sdf-fonts-staged' / row['path']).read_bytes())
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('Installed current existing SDF font/atlas assets:', len(proof['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else stage)(args.work)
