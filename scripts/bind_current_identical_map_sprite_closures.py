"""Bind existing Windows image closures inside changed current source bundles."""
import argparse
import json
from pathlib import Path
import subprocess

import UnityPy

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_battle_bgm_assets import encode, sha


RECEIPT = 'assets/reference/official-map/current-identical-map-sprite-closures-source-manifest.json'
PRIOR = 'assets/reference/official-map/current-identical-map-sprite-bundles-source-manifest.json'
TEXTURE_FIELDS = {'m_TextureFormat', 'm_CompleteImageSize', 'image data', 'm_StreamData', 'm_PlatformBlob'}


def bind(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, pending = {}, [], []

    def read(path):
        assert path not in dirty, path
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw)
        inputs[path] = sha(raw)
        return raw

    previous = json.loads(read(PRIOR))
    selected = {row['path'] for row in previous['pending']}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for map_id in (13, 14):
            history_path = f'assets/reference/official-map/map{map_id}-native-entity-sprites-source-manifest.json'
            history = json.loads(read(history_path))
            installed = {row['path']: row['sha256'] for row in history['outputs']}
            for ordinal, package in enumerate(history['packages']):
                path = package['output']['path']
                if path not in selected:
                    continue
                raw, meta = read(path), read(path + '.meta')
                assert sha(raw) == package['output']['sha256'] == installed[path]
                assert installed[path + '.meta'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n')))
                old = {str(obj.path_id): obj for obj in UnityPy.load(raw).objects}
                objects = {str(obj.path_id): obj for obj in apk.objects(package['bundle'])}
                assert len({obj.assets_file.name for obj in objects.values()}) == 1
                original_bundle, = [obj for obj in objects.values() if obj.type.name == 'AssetBundle']
                # Native containers deliberately repeat a path for its Texture2D
                # and Sprite subasset. Preserve both identities rather than
                # collapsing the list into a dictionary keyed only by path.
                roots = {(name, entry['asset']['m_FileID'], entry['asset']['m_PathID'])
                    for name, entry in original_bundle.read_typetree(check_read=True)['m_Container']}
                textures = {row['identity'].rsplit(':', 1)[1]: row for row in package['textures']}
                records, reasons = [], []
                for row in package['native_objects']:
                    pid = row['identity'].rsplit(':', 1)[1]
                    installed_obj, current = old[pid], objects.get(pid)
                    if current is None or current.type.name != row['type']:
                        reasons.append('Existing object identity/type is absent: ' + row['identity'])
                        continue
                    assert installed_obj.type.name == row['type']
                    assert int(installed_obj.assets_file.target_platform) == 19
                    assert installed_obj.assets_file.unity_version == current.assets_file.unity_version == package['source_unity_version']
                    record = dict(identity=row['identity'], type=row['type'], source=apk.provenance(current),
                        object_sha256=sha(current.get_raw_data()))
                    if row['type'] in ('Sprite', 'SpriteAtlas'):
                        if sha(current.get_raw_data()) != row['original_payload_sha256']:
                            reasons.append('Existing complete native sprite/atlas fields changed: ' + row['identity'])
                    elif row['type'] == 'Texture2D':
                        a, b = installed_obj.read_typetree(check_read=True), current.read_typetree(check_read=True)
                        if {k: v for k, v in a.items() if k not in TEXTURE_FIELDS} != {k: v for k, v in b.items() if k not in TEXTURE_FIELDS}:
                            reasons.append('Existing texture metadata/layout changed: ' + row['identity'])
                            continue
                        texture = current.read(check_read=True)
                        spec = textures[pid]
                        assert texture.m_TextureFormat == spec['original_format'] and not texture.m_PlatformBlob
                        assert sha(installed_obj.read(check_read=True).get_image_data()) == spec['rgba_sha256']
                        pixels, offset, mip_records = texture.get_image_data(), 0, []
                        for mip in spec['mips']:
                            start = mip.get('astc_offset', mip.get('source_offset'))
                            size = mip.get('astc_size', mip.get('source_size'))
                            digest = mip.get('astc_sha256', mip.get('source_sha256'))
                            assert start == offset
                            block = pixels[start:start + size]
                            if len(block) != size or sha(block) != digest:
                                reasons.append('Existing complete texture mip contents changed: ' + row['identity'])
                            mip_records.append(dict(level=mip['level'], offset=start, size=size, sha256=sha(block)))
                            offset += size
                        assert len(spec['mips']) == texture.m_MipCount
                        if offset != len(pixels):
                            reasons.append('Current texture mip payload length changed: ' + row['identity'])
                        record.update(mips=mip_records, retained_windows_pixels_sha256=spec['rgba_sha256'])
                    elif row['type'] == 'AssetBundle':
                        body = installed_obj.read_typetree(check_read=True)
                        for name, entry in body['m_Container']:
                            if name.startswith('__zjcs/'):
                                continue
                            if (name, entry['asset']['m_FileID'], entry['asset']['m_PathID']) not in roots:
                                reasons.append('Existing original addressable root changed: ' + name)
                    else:
                        raise AssertionError('Unexpected installed image closure type: ' + row['type'])
                    records.append(record)
                if reasons:
                    pending.append(dict(path=path, bundle=package['bundle'], reasons=sorted(set(reasons))))
                    print('Image closure requires separate migration:', map_id, package['bundle'],
                        sorted(set(reasons))[:3], flush=True)
                    inputs.pop(path)
                    continue
                assert len(records) == len(old) == len(package['native_objects'])
                outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(meta),
                    map_class_id=map_id, source=apk.provenance(original_bundle), objects=records,
                    historical=dict(receipt=history_path, package_pointer='/packages/' + str(ordinal)),
                    format='Existing complete Windows image closure, native object IDs, type trees, local aliases, metadata and converted texture mip bytes retained'))
                inputs.pop(path)
                print('Authenticated unchanged existing image closure:', map_id, package['bundle'], flush=True)
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for path in ('scripts/bind_current_identical_map_sprite_closures.py', 'scripts/current_native_apk.py', 'scripts/official_apk.py'):
        read(path)
    assert outputs
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256'], row['path']
    (ROOT / RECEIPT).write_bytes(encode(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs, pending=pending,
        operation='Bind only existing image closures selected from changed official source packages. Require the complete current native Sprite/Atlas bytes, every texture metadata field outside the documented Windows encoding fields, every complete compressed source mip, existing original root-to-object bindings, Unity version and object types to match the historically authenticated Windows output. Retain exact Windows pixels and bundle bytes, local IDs/GUIDs/aliases and paths. New source objects are neither converted nor installed. Changes to other source-package objects do not certify those unused resources. Catalog consumer labels retain their own bindings; no runtime validation is required for these unchanged contents and formats.')))
    print('Bound unchanged image closures:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work.resolve())
