"""Install only current texture objects required by already installed Materials."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import uuid

from UnityPy.classes.PPtr import PPtr

from bind_current_weapon_materials import material
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_existing_sprites import pointer, texture_equivalent
from replace_current_native_images import serialization_format
from replace_current_texture_assets import retain_editor_defaults, retain_version_layout


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare(work, selection, destination):
    source = OfficialSource()
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert destination.resolve().is_relative_to((ROOT / 'assets/reference').resolve()) and not destination.exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, documents = {}, {}

    def read(path):
        assert path not in dirty or path == Path(__file__).relative_to(ROOT).as_posix(), path
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def document(path):
        if path not in documents:
            documents[path] = json.loads(read(path))
        return documents[path]

    candidates = {r['path']: r for r in json.loads((work / 'pending-material-rebinding-selection.json').read_bytes())}
    histories = {r['path']: r for r in json.loads((work / 'existing-material-history-selection.json').read_bytes())['selected']}
    cache = source.prepared_path / 'native-conversion/all-assets/windows-textures'
    inventory = document((cache / 'source-manifest.json').relative_to(ROOT).as_posix())
    assert inventory['manifest'] == source.version and inventory['completed']
    assert sha(read((cache.parent / 'inventory.json').relative_to(ROOT).as_posix())) == inventory['inventory_sha256']
    bank = {(r['source']['cab'].lower(), str(r['source']['path_id'])): r for r in inventory['textures']}
    reference = 'unity/Assets/Official/Combat/Summons/3193.texture.asset'
    reference_raw = read(reference)
    outputs, prepared = {}, {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for row in json.loads(selection.read_bytes()):
            mat_path, path = row['path'], row['destination']
            target_path = (ROOT / path).resolve()
            assert target_path.is_relative_to((ROOT / 'unity/Assets').resolve()) and target_path.parent.is_dir()
            assert not target_path.exists() and not Path(str(target_path) + '.meta').exists()
            raw, meta = read(mat_path), read(mat_path + '.meta')
            history = histories[mat_path]
            assert sha(raw) == history['previous_sha256'] and sha(meta) == history['meta_sha256']
            for original in history['historical']:
                digest = pointer(document(original['receipt']), original['pointer'])
                assert digest == original['sha256'] and digest in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))
            choices = candidates[mat_path]['candidates']
            online = [r for r in choices if r['current']['source'].get('origin') == 'official_cdn']
            choices = online or choices
            assert len(choices) == 1
            candidate = choices[0]['current']
            apk.load(candidate['source']['bundle'])
            obj = apk.env.get_cab(candidate['cab'].lower()).objects[int(candidate['path_id'])]
            assert obj.type.name == 'Material' and sha(obj.get_raw_data()) == candidate['object_sha256']
            native = obj.read_typetree(check_read=True)
            assert native['m_Name'] == material(raw)['m_Name']
            property_name = row['field'].split('/')[-2]
            target = PPtr(**dict(native['m_SavedProperties']['m_TexEnvs'])[property_name]['m_Texture'], assetsfile=obj.assets_file).deref()
            assert target.type.name == 'Texture2D'
            origin = apk.provenance(target)
            assert origin == row['source']
            texture = bank[(target.assets_file.name.lower(), str(target.path_id))]
            assert sha(target.get_raw_data()) == texture['source']['object_sha256']
            converted, = [r for r in texture['outputs'] if r['path'].endswith('.asset')]
            cached = read((cache / converted['path']).relative_to(ROOT).as_posix())
            assert sha(cached) == converted['sha256'] and texture['native_format'] == 4
            pixels = bytes.fromhex(re.search(rb'(?m)^  _typelessdata: [\'\"]?([0-9a-f]+)[\'\"]?\r?$', cached)[1].decode())
            assert len(pixels) == texture['pixel_bytes'] and sha(pixels) == texture['pixels_sha256']
            total = 0
            for mip in texture['mips']:
                size = mip.get('native_size', mip.get('rgba_size'))
                digest = mip.get('native_sha256', mip.get('rgba_sha256'))
                assert size == mip['width'] * mip['height'] * 4
                assert mip['native_offset'] == total and sha(pixels[total:total + size]) == digest
                total += size
            assert total == len(pixels)
            payload = retain_version_layout(reference_raw, retain_editor_defaults(reference_raw, cached))
            assert serialization_format(reference_raw) == serialization_format(payload)
            assert texture_equivalent(payload, cached)
            guid = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs/current-material-dependency/' + path).hex
            texture_meta = ('fileFormatVersion: 2\nguid: ' + guid + '\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 2800000\n  userData: \n  assetBundleName: \n  assetBundleVariant: \n').encode()
            consumer = dict(path=mat_path, field=row['field'], source=apk.provenance(obj),
                previous_pointer=material(raw)['m_SavedProperties']['m_TexEnvs'][property_name]['m_Texture'])
            if row.get('previous_png'):
                png = row['previous_png']
                assert png.endswith('.png') and (ROOT / png).is_file()
                png_meta = read(png + '.meta')
                assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', png_meta)[1].decode() == consumer['previous_pointer']['guid']
                read(png)
                consumer['previous_png'] = png
            if path in outputs:
                assert prepared[path] == (payload, texture_meta) and outputs[path]['source'] == origin
                outputs[path]['consumers'].append(consumer)
                continue
            outputs[path] = dict(path=path, sha256=sha(payload), meta_sha256=sha(texture_meta), guid=guid,
                source=origin, cab=target.assets_file.name, object_sha256=sha(target.get_raw_data()),
                cached_output=converted, pixels_sha256=texture['pixels_sha256'], mips=texture['mips'], consumers=[consumer],
                format_reference=reference, format='Existing native Texture2D class/version/field layout and complete RGBA32 mip payload')
            prepared[path] = payload, texture_meta
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    for name in ('scripts/prepare_current_material_dependency_textures.py', 'scripts/bind_current_weapon_materials.py',
                 'scripts/refresh_current_existing_sprites.py', 'scripts/replace_current_texture_assets.py',
                 'scripts/replace_current_native_images.py', 'scripts/current_native_apk.py'):
        read(name)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    pattern = r'^guid: (' + '|'.join(r['guid'] for r in outputs.values()) + r')\r?$'
    collision = subprocess.run(['rg', '-l', '--glob', '*.meta', pattern, 'unity/Assets'], cwd=ROOT, stdout=subprocess.PIPE)
    assert collision.returncode == 1, collision.stdout.decode('utf-8')
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=list(outputs.values()),
        validation_required=any('previous_png' in c for row in outputs.values() for c in row['consumers']),
        operation='Install only missing texture dependencies actually referenced by the selected existing native Materials, retaining complete official mip chains in the established native Texture2D format. Existing other texture consumers keep their source files. PNG-to-native container changes require a separate import/GPU/consumer validation receipt before completion. No unused texture selection or conversion; current Material references are installed separately.')
    for path, (payload, meta) in prepared.items():
        assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
        (ROOT / path).write_bytes(payload)
        (ROOT / (path + '.meta')).write_bytes(meta)
    destination.write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Installed required current texture objects:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--selection', required=True, type=Path)
    parser.add_argument('--receipt', required=True, type=Path)
    args = parser.parse_args()
    prepare(args.work, args.selection, args.receipt)
