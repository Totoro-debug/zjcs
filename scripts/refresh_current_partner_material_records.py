"""Certify existing partner material JSON and its recorded current texture data."""
import json
import io
import argparse
import re
from pathlib import Path
import subprocess

from PIL import Image
from UnityPy.classes import PPtr
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from refresh_current_battle_bgm_assets import sha, encode


HISTORY = 'assets/reference/partner-native-battle-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-partner-material-records-source-manifest.json'
PREFIX = 'unity/Assets/Official/Combat/NativePartners/'


def refresh(work):
    work = work.resolve()
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    work.mkdir(parents=True, exist_ok=True)
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, sources = {}, [], {}
    replacements = {}
    requires_validation = []
    dependencies = {}

    def read(path):
        assert path not in dirty, ('Concurrent partner material record edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    source = OfficialSource()
    history = json.loads(read(HISTORY))
    installed = {row['path']: row for row in history['installed']}
    schemas = CurrentSchemas()
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        locations = {row['path']: row for row in read_asset_manifest(source.manifest_bytes('DefaultPackage', apk.archive))}
        by_guid = {row['guid']: row for row in locations.values() if row['guid']}

        def record(obj):
            key = obj.assets_file.name + ':' + str(obj.path_id)
            value = dict(source=apk.provenance(obj), type=obj.type.name, object_sha256=sha(obj.get_raw_data()))
            assert key not in sources or sources[key] == value
            sources[key] = value
            return key

        def pointer(owner, value):
            obj = PPtr(**value, assetsfile=owner.assets_file).deref()
            record(obj)
            return obj

        def texture(obj, old, *, consumer, runtime=False):
            data = obj.read()
            pixels = data.image.convert('RGBA')
            expected = dict(source=record(obj), name=data.m_Name, encoded_sha256=sha(data.get_image_data()),
                rgba_sha256=sha(pixels.tobytes()), width=data.m_Width, height=data.m_Height,
                mip_count=data.m_MipCount, color_space=data.m_ColorSpace)
            if runtime:
                settings = data.m_TextureSettings
                expected.update(is_readable=data.m_IsReadable, filter_mode=settings.m_FilterMode, aniso=settings.m_Aniso,
                    mip_bias=settings.m_MipBias, wrap_u=settings.m_WrapU, wrap_v=settings.m_WrapV, wrap_w=settings.m_WrapW)
            else:
                expected['format'] = int(data.m_TextureFormat)
            old.update(expected)
            path = PREFIX + old['file']
            previous = read(path)
            with Image.open(ROOT / path) as image:
                assert image.format == 'PNG' and image.mode == 'RGBA', ('Review changed installed texture channel layout', path)
                if image.size != pixels.size or image.tobytes() != pixels.tobytes():
                    assert installed[path]['sha256'] in (sha(previous), sha(previous.replace(b'\r\n', b'\n'))), ('Preserve a separately modified texture', path)
                    buffer = io.BytesIO()
                    pixels.save(buffer, format='PNG')
                    payload = buffer.getvalue()
                    # The old empty texture was shared by several distinct
                    # native objects. Keep it for remaining consumers and bind
                    # this existing material to its actual current dependency.
                    target = Path(path).with_name('current-' + sha(payload)[:16] + '.png').as_posix()
                    old['file'] = target.removeprefix(PREFIX)
                    if target not in dependencies:
                        assert not (ROOT / target).exists() and not (ROOT / (target + '.meta')).exists(), target
                        metadata = read(path + '.meta')
                        guid = sha(('current-partner-material:' + target).encode())[:32]
                        metadata, count = re.subn(rb'(?m)^guid: [a-f0-9]{32}', b'guid: ' + guid.encode(), metadata)
                        assert count == 1
                        replacements[target] = payload
                        replacements[target + '.meta'] = metadata
                        settings = data.m_TextureSettings
                        outputs.extend((dict(path=target, sha256=sha(payload), previous_sha256=None, meta_sha256=sha(metadata),
                            source_key=record(obj), original_shared_path=path,
                            rgba_sha256=sha(pixels.tobytes()), width=data.m_Width, height=data.m_Height,
                            color_space=data.m_ColorSpace, filter_mode=settings.m_FilterMode, aniso=settings.m_Aniso,
                            mip_bias=settings.m_MipBias, wrap_u=settings.m_WrapU, wrap_v=settings.m_WrapV, wrap_w=settings.m_WrapW,
                            is_readable=data.m_IsReadable,
                            format='Required current RGBA8 PNG dependency for an existing material; original shared PNG retained'),
                            dict(path=target + '.meta', sha256=sha(metadata), previous_sha256=None,
                                format='Existing texture importer settings with a new required dependency GUID')))
                        dependencies[target] = dict(path=target, consumers=[], source_key=record(obj))
                        requires_validation.append(dict(path=target, original_shared_path=path,
                            previous_dimensions=list(image.size), current_dimensions=list(pixels.size),
                            reason='Current native texture separates an old shared image; verify import, binding and sampling'))
                    dependencies[target]['consumers'].append(consumer)

        done = set()
        for fighter in history['fighters']:
            for part in (fighter, *fighter['parts']):
                path = PREFIX + part['materials']
                if path in done:
                    continue
                done.add(path)
                raw, meta = read(path), read(path + '.meta')
                assert installed[path]['sha256'] in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))), path
                old_materials = json.loads(raw)
                original = part['textureLoader']['path']
                loader = apk.asset(locations[original]['bundle'], original)
                record(loader)
                fields = schemas.read(loader)
                atlas = pointer(loader, fields['atlasAsset'])
                materials = schemas.read(atlas)['materials']
                assert len(materials) == len(old_materials)
                mappings = {record(pointer(loader, row['placeholderTexture'])): row for row in fields['placeholderMap']}
                for reference, old in zip(materials, old_materials, strict=True):
                    material = pointer(atlas, reference)
                    current = json.loads(json.dumps(material.read_typetree(), allow_nan=False))
                    assert current == old['fields'], ('Complete current native material differs', path)
                    data = material.read()
                    shader = data.m_Shader.deref()
                    record(shader)
                    assert shader.read().m_ParsedForm.m_Name == old['shader']
                    textures = [(key, environment.m_Texture.deref()) for key, environment in data.m_SavedProperties.m_TexEnvs if environment.m_Texture.path_id]
                    assert len(textures) == len(old['textures'])
                    actual_runtime = []
                    for (property_name, obj), previous in zip(textures, old['textures'], strict=True):
                        assert previous['property'] == property_name
                        texture(obj, previous, consumer=path)
                        if property_name != '_MainTex':
                            continue
                        placeholder = record(obj)
                        mapping = mappings[placeholder]
                        for field, target_property in (('targetTextureReference', '_MainTex'), ('dyeTextureReference', '_DyeTex')):
                            guid = mapping[field]['AssetReference']['mAssetGuid']
                            if not guid:
                                continue
                            location = by_guid[guid]
                            target = apk.asset(location['bundle'], location['path'])
                            actual_runtime.append((target, dict(property=target_property, guid=guid, path=location['path'], placeholder=placeholder)))
                    assert len(actual_runtime) == len(old['runtimeTextures'])
                    for (obj, expected), previous in zip(actual_runtime, old['runtimeTextures'], strict=True):
                        assert all(previous[key] == value for key, value in expected.items())
                        texture(obj, previous, consumer=path, runtime=True)
                current_json = json.dumps(old_materials, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
                payload = raw if json.loads(raw) == old_materials else current_json
                replacements[path] = payload
                outputs.append(dict(path=path, sha256=sha(payload), previous_sha256=sha(raw), meta_sha256=sha(meta),
                    format='Existing complete material JSON fields, shader names and texture record layout; current native texture identities/metadata and full pixel records, with original GUID retained'))
    for name in ('code-manifest.json', 'official-code/global-metadata.dat'):
        read((source.prepared_path / name).relative_to(ROOT).as_posix())
    for path in (source.prepared_path / 'native-conversion/changed-inputs/Managed').glob('*.dll'):
        read(path.relative_to(ROOT).as_posix())
    for name in ('refresh_current_partner_material_records.py', 'current_component_schemas.py', 'official_unity_schema.py', 'current_native_apk.py'):
        read('scripts/' + name)
    for row in outputs:
        inputs.pop(row['path'], None)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        if row['previous_sha256'] is None:
            assert not (ROOT / row['path']).exists()
        else:
            assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        target = work / 'staged' / row['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(replacements[row['path']])
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs, native_objects=sources, schemas=schemas.records,
        requires_validation=requires_validation,
        pending=[], required_dependencies=list(dependencies.values()),
        operation='Refresh only installed partner material JSON and its existing texture files: complete current native material fields, actual atlas/material/loader references, shader names and every recorded native texture property and full RGBA payload. Retain identical records; update changed texture metadata or PNG pixels with the existing field/channel layout and GUIDs. Dimension changes require validation before installation. Referenced material assets, shader programs and presentation graphs keep their separately maintained output proofs.')
    (work / 'current-partner-material-records-plan.json').write_bytes(encode(proof))
    if requires_validation:
        print('Staged current partner material records/textures:', len(outputs), 'current texture bindings requiring validation:', len(requires_validation), flush=True)
        return
    for row in outputs:
        if row['sha256'] != row['previous_sha256']:
            (ROOT / row['path']).write_bytes(replacements[row['path']])
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Current partner material records/textures:', len(outputs), 'changed:', sum(row['sha256'] != row['previous_sha256'] for row in outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    refresh(parser.parse_args().work)
