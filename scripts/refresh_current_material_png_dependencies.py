"""Replace existing single-mip PNG dependencies of recorded current Materials."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess

from PIL import Image
from UnityPy.classes.PPtr import PPtr
import yaml

from bind_current_weapon_materials import material
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_existing_sprites import pointer


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def refresh(work, selection, destination):
    source = OfficialSource()
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert destination.resolve().is_relative_to((ROOT / 'assets/reference').resolve()) and not destination.exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, documents = {}, {}

    def read(path):
        assert path not in dirty, path
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def document(path):
        if path not in documents:
            documents[path] = json.loads(read(path))
        return documents[path]

    selected = json.loads(selection.read_bytes())
    candidates = {r['path']: r for r in json.loads((work / 'pending-material-rebinding-selection.json').read_bytes())}
    histories = {r['path']: r for r in json.loads((work / 'existing-material-history-selection.json').read_bytes())['selected']}
    paths = json.loads((work / 'material-dependency-source-candidates.json').read_bytes())['paths']
    cache = source.prepared_path / 'native-conversion/all-assets/windows-textures'
    manifest = document((cache / 'source-manifest.json').relative_to(ROOT).as_posix())
    assert manifest['manifest'] == source.version and manifest['completed']
    assert sha(read((cache.parent / 'inventory.json').relative_to(ROOT).as_posix())) == manifest['inventory_sha256']
    bank = {(r['source']['cab'].lower(), str(r['source']['path_id'])): r for r in manifest['textures']}
    outputs, replacements = [], []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for selected_row in selected:
            path, mat_path = selected_row['path'], selected_row['material']
            assert path.endswith('.png') and (ROOT / path).is_file()
            mat_raw, mat_meta = read(mat_path), read(mat_path + '.meta')
            history = histories[mat_path]
            assert sha(mat_raw) == history['previous_sha256'] and sha(mat_meta) == history['meta_sha256']
            for original in history['historical']:
                digest = pointer(document(original['receipt']), original['pointer'])
                assert digest == original['sha256'] and digest in (sha(mat_raw), sha(mat_raw.replace(b'\r\n', b'\n')))
            choices = candidates[mat_path]['candidates']
            online = [r for r in choices if r['current']['source'].get('origin') == 'official_cdn']
            choices = online or choices
            assert len(choices) == 1
            candidate = choices[0]['current']
            apk.load(candidate['source']['bundle'])
            obj = apk.env.get_cab(candidate['cab'].lower()).objects[int(candidate['path_id'])]
            assert obj.type.name == 'Material' and sha(obj.get_raw_data()) == candidate['object_sha256']
            native = obj.read_typetree(check_read=True)
            old_material = material(mat_raw)
            assert native['m_Name'] == old_material['m_Name']
            property_name = selected_row['field'].split('/')[-2]
            prior = old_material['m_SavedProperties']['m_TexEnvs'][property_name]['m_Texture']
            assert paths[prior['guid']] == [path]
            target = PPtr(**dict(native['m_SavedProperties']['m_TexEnvs'])[property_name]['m_Texture'], assetsfile=obj.assets_file).deref()
            assert target.type.name == 'Texture2D'
            origin = apk.provenance(target)
            assert origin == selected_row['source']
            row = bank[(target.assets_file.name.lower(), str(target.path_id))]
            assert row == selected_row['cached'] and sha(target.get_raw_data()) == row['source']['object_sha256']
            texture = target.read()
            assert texture.m_MipCount == len(row['mips']) == 1 and texture.m_ImageCount == 1 and texture.m_TextureDimension == 2
            converted, = [r for r in row['outputs'] if r['path'].endswith('.asset')]
            payload = read((cache / converted['path']).relative_to(ROOT).as_posix())
            assert sha(payload) == converted['sha256']
            native_pixels = bytes.fromhex(re.search(rb'(?m)^  _typelessdata: [\'\"]?([0-9a-f]+)[\'\"]?\r?$', payload)[1].decode())
            assert sha(native_pixels) == row['pixels_sha256']
            assert row['native_format'] in (1, 4)
            pixels = b''.join(bytes((255, 255, 255, a)) for a in native_pixels) if row['native_format'] == 1 else native_pixels
            raw, meta = read(path), read(path + '.meta')
            original_png = next(r for r in selected_row['historical'] if r.get('record', {}).get('sha256') == sha(raw))
            assert pointer(document(original_png['receipt']), original_png['pointer']) == original_png['record']
            assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() == prior['guid']
            importer = yaml.safe_load(meta)['TextureImporter']
            assert importer['mipmaps']['enableMipMap'] == 0 and importer['textureShape'] == 1
            image = Image.open(io.BytesIO(raw)).convert('RGBA').transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            stream = io.BytesIO()
            Image.frombytes('RGBA', (texture.m_Width, texture.m_Height), pixels).transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(stream, format='PNG')
            png = raw if image.size == (texture.m_Width, texture.m_Height) and image.tobytes() == pixels else stream.getvalue()
            assert Image.open(io.BytesIO(png)).convert('RGBA').transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes() == pixels
            settings = texture.m_TextureSettings
            values = dict(filterMode=settings.m_FilterMode, aniso=settings.m_Aniso, mipBias=settings.m_MipBias,
                wrapU=settings.m_WrapU, wrapV=settings.m_WrapV, wrapW=settings.m_WrapW)
            expected = yaml.safe_load(meta)
            updated = meta
            for field, value in values.items():
                assert field in importer['textureSettings']
                pattern = rb'(?m)^(    ' + field.encode() + rb': )[^\r\n]*(\r?)$'
                updated, count = re.subn(pattern, lambda m: m[1] + str(value).encode() + m[2], updated)
                assert count == 1
                expected['TextureImporter']['textureSettings'][field] = value
            updated, count = re.subn(rb'(?m)^(    sRGBTexture: )\d+(\r?)$', lambda m: m[1] + str(texture.m_ColorSpace).encode() + m[2], updated)
            assert count == 1
            expected['TextureImporter']['mipmaps']['sRGBTexture'] = texture.m_ColorSpace
            assert yaml.safe_load(updated) == expected
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(png), previous_meta_sha256=sha(meta), meta_sha256=sha(updated),
                source=origin, cab=target.assets_file.name, object_sha256=sha(target.get_raw_data()), pixels_sha256=row['pixels_sha256'],
                cached_output=converted, historical=original_png, material=dict(path=mat_path, source=apk.provenance(obj), property=property_name),
                texture_parameters=dict(width=texture.m_Width, height=texture.m_Height, filter=settings.m_FilterMode,
                    wrapU=settings.m_WrapU, wrapV=settings.m_WrapV, aniso=settings.m_Aniso, bias=settings.m_MipBias, sRGB=bool(texture.m_ColorSpace)),
                format='Existing single-mip PNG and TextureImporter layout retained; complete current pixels and sampler values'))
            replacements.extend(((path, png), (path + '.meta', updated)))
            inputs.pop(path)
            inputs.pop(path + '.meta')
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    texture_outputs = {r['path']: r for r in outputs}
    for config in ('unity/Assets/Official/Combat/HudMaterials/Resources/Combat/battle-hud-materials.json',
                   'unity/Assets/Official/Combat/Timeline/Resources/Combat/battle-timeline.json'):
        before = read(config)
        data = json.loads(before)
        changed = []
        for index, row in enumerate(data['textures']):
            key = 'unity/' + row['path']
            if key not in texture_outputs:
                continue
            output = texture_outputs[key]
            assert row['sha256'] == output['previous_sha256']
            row['sha256'] = output['sha256']
            for field, value in output['texture_parameters'].items():
                if field in row:
                    row[field] = value
            changed.append('/textures/' + str(index))
        assert changed
        after = (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
        if b'\r\n' in before:
            after = after.replace(b'\n', b'\r\n')
        outputs.append(dict(path=config, previous_sha256=sha(before), sha256=sha(after), changed_fields=changed))
        replacements.append((config, after))
        inputs.pop(config)
    for name in ('scripts/refresh_current_material_png_dependencies.py', 'scripts/bind_current_weapon_materials.py',
                 'scripts/refresh_current_existing_sprites.py', 'scripts/current_native_apk.py'):
        read(name)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        operation='Replace only existing single-mip PNG dependencies of installed Materials, resolving the actual current native Material pointer and historical local reference. Preserve GUIDs, PNG/importer formats and other importer data; install complete current pixels and sampler values and update their existing runtime texture records. No new or unused resources, mip truncation or same-format runtime validation.')
    for path, payload in replacements:
        (ROOT / path).write_bytes(payload)
    destination.write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Updated current single-mip PNG material dependencies:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--selection', required=True, type=Path)
    parser.add_argument('--receipt', required=True, type=Path)
    args = parser.parse_args()
    refresh(args.work, args.selection, args.receipt)
