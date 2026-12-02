"""Refresh installed Sprite objects through current render keys and real atlas pointers."""
from __future__ import annotations

import argparse
from collections import defaultdict
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import struct
import traceback
import uuid

import yaml

from official_apk import ROOT, canonical_bundle_name
from official_source import OfficialSource
from current_native_apk import CurrentNativeApk
from prepare_unity_profession_skill_icons import ProfessionSprites
from prepare_unity_profession_reward_sprites import Dumper
from refresh_current_weapon_meshes import documents, same_native_fields
from replace_current_native_images import serialization_format
from replace_current_texture_assets import retain_editor_defaults, retain_version_layout
from PIL import Image


DEPENDENCIES = 'unity/Assets/Official/CurrentSpriteDependencies/'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def guid(raw):
    return re.search(rb'(?m)^guid: ([a-f0-9]{32})', raw)[1].decode()


def pointer(document, path):
    for part in path.lstrip('/').split('/'):
        part = part.replace('~1', '/').replace('~0', '~')
        document = document[int(part)] if isinstance(document, list) else document[part]
    return document


def vertex_format(data):
    value = data['m_RD']['m_VertexData']
    return [tuple(int(channel[key]) for key in ('stream', 'offset', 'format', 'dimension'))
        for channel in value['m_Channels']]


def typed_editor_defaults(value, key=''):
    """Keep empty editor descriptors as native YAML numbers and nulls."""
    if isinstance(value, dict):
        return {name: typed_editor_defaults(child, name) for name, child in value.items()}
    if isinstance(value, list):
        return [typed_editor_defaults(child, key) for child in value]
    if value == 'null':
        return None
    if key in ('m_IndexBuffer', '_typelessdata'):
        return value
    if isinstance(value, str) and re.fullmatch(r'-?\d+', value):
        return int(value)
    if isinstance(value, str) and re.fullmatch(r'-?\d+\.\d*(?:e[+-]?\d+)?', value, re.I):
        return float(value)
    return value


def texture_equivalent(before, after):
    """Compare complete texture data, retaining a generated atlas loading alias."""
    old = next(iter(documents(before).values()))['Texture2D']
    new = next(iter(documents(after).values()))['Texture2D']
    alias = all(value['m_Name'].startswith('sactx-') for value in (old, new))

    def canonical(value, key=''):
        if isinstance(value, dict):
            result = {}
            for name, child in value.items():
                if name == 'm_Name' and alias:
                    continue
                if name == 'm_ImageContentsHash' and str(child.get('Hash', '')).strip('0') == '' and int(child['serializedVersion']) == 2:
                    continue
                if name in ('m_VTOnly', 'm_AlphaIsTransparency') and str(child) in ('0', 'false'):
                    continue
                result[name] = canonical(child, name)
            return result
        if isinstance(value, list):
            return [canonical(child, key) for child in value]
        if key == '_typelessdata':
            return sha(value.lower().encode())
        if key == 'm_MipBias':
            return struct.pack('<f', float(value)).hex()
        if key not in ('m_Name', 'path', 'm_PlatformBlob', 'Hash'):
            if value in ('false', 'true'):
                return int(value == 'true')
            if isinstance(value, str) and re.fullmatch(r'-?\d+', value):
                return int(value)
        return value

    return canonical(old) == canonical(new)


def stage(selection, history, texture_paths, work, *, allow_png_container_change=False, allow_sprite_format_change=False):
    generator_sha256 = sha(Path(__file__).read_bytes())
    work = work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    converted = cache / 'all-assets/windows-textures'
    inputs, json_cache = {}, {}

    def read(path):
        name = path.relative_to(ROOT).as_posix()
        if name not in json_cache:
            raw = path.read_bytes()
            inputs[name] = sha(raw)
            json_cache[name] = json.loads(raw)
        return json_cache[name]

    native = read(cache / 'source-manifest.json')
    inventory = read(cache / 'all-assets/inventory.json')
    textures = read(converted / 'source-manifest.json')
    assert native['manifest'] == inventory['manifest'] == textures['manifest'] == source.version
    assert native['apk_sha256'] == source.apk_sha256 and textures['completed']
    assert inventory['input_manifest_sha256'] == inputs[(cache / 'source-manifest.json').relative_to(ROOT).as_posix()]
    assert textures['inventory_sha256'] == inputs[(cache / 'all-assets/inventory.json').relative_to(ROOT).as_posix()]
    bank = {(r['source']['cab'].lower(), str(r['source']['path_id'])): r for r in textures['textures']}
    histories = {r['path']: r for r in json.loads(history.read_bytes())['selected']}
    old_textures = json.loads(texture_paths.read_bytes())
    selected = json.loads(selection.read_bytes())
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    current_textures = defaultdict(list)
    for receipt in ('current-existing-native-textures-source-manifest.json',
                    'current-additional-native-textures-source-manifest.json',
                    'current-actor-native-textures-source-manifest.json'):
        document = read(ROOT / 'assets/reference' / receipt)
        assert document['manifest'] == source.version
        for row in document['outputs']:
            current_textures[(row['source']['cab'].lower(), str(row['source']['path_id']))].append(row)
    payload_cache, existing_cache, pending = {}, {}, []

    def existing(path):
        if path not in existing_cache:
            assert path not in dirty and path + '.meta' not in dirty, ('Concurrent texture change', path)
            raw, meta = (ROOT / path).read_bytes(), (ROOT / (path + '.meta')).read_bytes()
            inputs[path], inputs[path + '.meta'] = sha(raw), sha(meta)
            existing_cache[path] = (raw, meta)
        return existing_cache[path]

    def cached_texture(record):
        output, = [r for r in record['outputs'] if r['path'].endswith('.asset')]
        if output['path'] not in payload_cache:
            raw = (converted / output['path']).read_bytes()
            assert sha(raw) == output['sha256']
            payload_cache[output['path']] = raw
        return payload_cache[output['path']], output

    with CurrentNativeApk(cache, source.version) as apk:
        class Images(ProfessionSprites):
            def __init__(self):
                super().__init__(apk)
                self.outputs.clear()
                self.target = None
                self.required = {}
                self.texture_records = {}

            def required_texture(self, payload, operation):
                name = DEPENDENCIES + sha(payload)[:32] + '.asset'
                metadata = ('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL,
                    'zjcs/current-existing-sprite-texture/' + name).hex
                    + '\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 2800000\n').encode()
                if (ROOT / name).exists():
                    current, current_meta = existing(name)
                    assert current == payload and current_meta == metadata
                else:
                    assert not (ROOT / (name + '.meta')).exists()
                    self.required[name], self.required[name + '.meta'] = payload, metadata
                return name, payload, metadata, operation

            def texture(self, obj):
                identity = (obj.assets_file.name.lower(), str(obj.path_id))
                old_guid = self.target['data']['m_RD']['texture']['guid']
                key = identity + (old_guid,)
                if key in self.textures:
                    self.target['validation_required'] = self.textures[key].get('format_changed', False)
                    return self.textures[key]
                record = bank[identity]
                assert sha(obj.get_raw_data()) == record['source']['object_sha256']
                raw, output = cached_texture(record)
                provenance = apk.provenance(obj)
                old_path, = old_textures[old_guid]
                old_raw, old_meta = existing(old_path)
                chosen = None
                format_changed = False
                # Existing PNG dependencies can be retained only when their
                # complete single mip and rendering sampler equal this source.
                if old_path.endswith('.png'):
                    texture = obj.read()
                    importer = yaml.safe_load(old_meta)['TextureImporter']
                    settings = importer['textureSettings']
                    original = texture.m_TextureSettings
                    sampler = (settings['filterMode'] == original.m_FilterMode
                        and settings['aniso'] == original.m_Aniso and settings['mipBias'] == original.m_MipBias
                        and all(settings['wrap' + axis] == getattr(original, 'm_Wrap' + axis) for axis in 'UVW')
                        and importer['mipmaps']['enableMipMap'] == 0
                        and importer['mipmaps']['sRGBTexture'] == texture.m_ColorSpace)
                    # PNG rows run top-to-bottom; native Unity texture buffers
                    # use the opposite row order (UnityPy's default PNG flip).
                    image = Image.open(io.BytesIO(old_raw)).convert('RGBA').transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                    match = re.search(rb'(?m)^  _typelessdata: ([0-9a-f]+)', raw)
                    format_match = re.search(rb'(?m)^  m_TextureFormat: (\d+)', raw)
                    pixels = bytes.fromhex(match[1].decode()) if match else b''
                    if format_match and int(format_match[1]) == 1:
                        pixels = b''.join(bytes((255, 255, 255, alpha)) for alpha in pixels)
                    if (texture.m_MipCount == 1 and sampler and image.size == (texture.m_Width, texture.m_Height)
                            and image.tobytes() == pixels):
                        chosen = (old_path, old_raw, old_meta, 'Retain existing PNG with identical complete mip and sampler')
                    else:
                        if not allow_png_container_change:
                            raise ValueError('Current PNG texture dependency requires its own replacement/format validation: ' + old_path)
                        chosen = self.required_texture(raw, 'Replace the existing Sprite PNG dependency with its actual current complete native texture; container change requires runtime validation')
                        format_changed = True
                else:
                    compatible = retain_version_layout(old_raw, retain_editor_defaults(old_raw, raw))
                    old_header = re.search(rb'(?m)^--- !u!28 &(-?\d+)', old_raw)
                    assert old_header is not None
                    comparison = re.sub(rb'(?m)^--- !u!28 &-?\d+', b'--- !u!28 &' + old_header[1], compatible)
                    if old_raw.replace(b'\r\n', b'\n') == comparison or texture_equivalent(old_raw, comparison):
                        chosen = (old_path, old_raw, old_meta, 'Retain equivalent complete current texture; preserve generated atlas loading alias and zero editor defaults')
                    choices = sorted(current_textures.get(identity, []), key=lambda row: row['path'] != old_path)
                    for row in choices:
                        if chosen is not None:
                            break
                        candidate, metadata = existing(row['path'])
                        if (sha(candidate) == row['sha256'] and sha(metadata) == row['meta_sha256']
                                and row['source']['object_sha256'] == record['source']['object_sha256']
                                and row['cached_output']['sha256'] == output['sha256']):
                            chosen = (row['path'], candidate, metadata, 'Reuse verified installed current full-mip texture')
                            break
                    actual = chosen[1] if chosen is not None else compatible
                    comparison = retain_version_layout(old_raw, retain_editor_defaults(old_raw, actual))
                    comparison = re.sub(rb'(?m)^--- !u!28 &-?\d+', b'--- !u!28 &' + old_header[1], comparison)
                    if serialization_format(old_raw) != serialization_format(comparison):
                        raise ValueError('Texture dependency format changes; module validation required: ' + old_path)
                    if chosen is None:
                        # Add only an atlas actually reached by this existing
                        # Sprite; shared old atlases remain for other consumers.
                        chosen = self.required_texture(compatible, 'Current atlas dependency of an existing Sprite; use verified conversion only')
                path, payload, metadata, operation = chosen
                texture_record = dict(path=path, sha256=sha(payload), meta_sha256=sha(metadata), guid=guid(metadata),
                    identity=obj.assets_file.name + ':' + str(obj.path_id), source=provenance,
                    object_sha256=sha(obj.get_raw_data()), cached_output=output, operation=operation,
                    format_changed=format_changed, previous_dependency=old_path)
                self.target['validation_required'] = format_changed
                self.texture_records[(path, identity)] = texture_record
                self.textures[key] = texture_record
                return texture_record

            def write(self, kind, obj, data):
                assert kind == 'Sprite'
                target = self.target
                old, previous = target['data'], target['raw']
                comparison_old = deepcopy(old)
                for key in ('m_AtlasName', 'm_PackingTag', 'm_SpriteID'):
                    if key in old and key not in data:
                        assert old[key] in (None, '', 'null'), (target['path'], key)
                        data[key] = None if old[key] in (None, 'null') else ''
                        comparison_old[key] = data[key]
                if 'm_AtlasRD' in old and 'm_AtlasRD' not in data:
                    atlas = old['m_AtlasRD']
                    if target.get('source_identity') and atlas == old['m_RD']:
                        data['m_AtlasRD'] = deepcopy(data['m_RD'])
                    else:
                        assert not atlas['texture']['fileID'] and not atlas['alphaTexture']['fileID']
                        assert not atlas['m_SubMeshes'] and int(atlas['m_VertexData']['m_VertexCount']) == 0
                        data['m_AtlasRD'] = typed_editor_defaults(atlas)
                        comparison_old['m_AtlasRD'] = data['m_AtlasRD']
                raw = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!213 &' + str(target['file_id']) + '\n'
                    + yaml.dump(dict(Sprite=data), Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()
                if serialization_format(previous) != serialization_format(raw) or vertex_format(old) != vertex_format(data):
                    if not allow_sprite_format_change:
                        raise ValueError('Sprite serialization or vertex attribute format changes; module validation required')
                    target['validation_required'] = True
                    target['sprite_format_changed'] = True
                try:
                    same_native_fields(data, comparison_old)
                    raw = previous
                except (AssertionError, TypeError, ValueError):
                    if b'\r\n' in previous:
                        raw = raw.replace(b'\n', b'\r\n')
                self.outputs[ROOT / target['path']] = raw
                return dict(path=target['path'], previous_sha256=sha(previous), sha256=sha(raw),
                    meta_sha256=target['meta_sha256'], guid=target['guid'], source=apk.provenance(obj),
                    object_sha256=sha(obj.get_raw_data()), render_key=target['render_key'],
                    local_file_id=target['file_id'], historical=target['historical'],
                    validation_required=target.get('validation_required', False),
                    format='Changed Sprite serialization/vertex attribute layout; runtime validation required' if target.get('sprite_format_changed')
                        else 'Identical Sprite serialization and native vertex attribute layout; direct replacement')

        images = Images()
        sprite_records = []
        for ordinal, row in enumerate(selected['selected'], 1):
            path = row['path']
            if path in dirty or path + '.meta' in dirty:
                pending.append(dict(path=path, reason='Concurrent Sprite change'))
                continue
            prior = histories[path]
            raw, meta = (ROOT / path).read_bytes(), (ROOT / (path + '.meta')).read_bytes()
            assert sha(raw) == prior['previous_sha256'] and sha(meta) == prior['meta_sha256']
            for original in prior['historical']:
                assert original['receipt'] not in dirty
                document = read(ROOT / original['receipt'])
                assert pointer(document, original['pointer']) == original['sha256']
                assert original['sha256'] in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))
            document, = documents(raw).values()
            assert document['__class__'] == 213
            data = document['Sprite']
            render_key, = data['m_RenderDataKey']
            choices = row['current']
            assert len(choices) == 1
            current = choices[0]
            identity = row.get('source_identity')
            if identity:
                original = pointer(read(ROOT / identity['receipt']), identity['pointer'])
                assert original == identity['record']
                original_source = original.get('source', original)
                assert original_source['bundle'] == current['source']['bundle']
                assert original_source['path_id'] == current['path_id']
                original_hash = original[identity['hash_field']]
                assert data['m_Name'] == current['name'] or data['m_Name'] == 'Sprite_' + original_hash[:16]
            else:
                assert data['m_Name'] == current['name'] and render_key == current['render_key']
                assert int(data['m_RenderDataKey'][render_key]) == current['render_local_id']
            images.target = dict(path=path, raw=raw, data=data, guid=guid(meta), file_id=document['__id__'],
                render_key=current['render_key'], historical=prior['historical'], meta_sha256=sha(meta), source_identity=identity)
            try:
                apk.load(canonical_bundle_name(apk.cabs[current['cab']], apk.index))
                obj = apk.env.get_cab(current['cab']).objects[int(current['path_id'])]
                assert obj.type.name == 'Sprite' and sha(obj.get_raw_data()) == current['object_sha256']
                actual = obj.read_typetree(check_read=True)
                native_key, native_local_id = actual['m_RenderDataKey']
                assert ''.join(f"{native_key['data[' + str(i) + ']']:08x}"[::-1] for i in range(4)) == current['render_key']
                assert actual['m_Name'] == current['name'] and native_local_id == current['render_local_id']
                images.sprites.clear()
                record = images.sprite(obj)
                if identity:
                    record['source_identity'] = identity
                    record['previous_render_key'] = render_key
                # Atlas native bytes contain binary fields; texture and atlas
                # pointers are resolved by the converter, not dependency ordinals.
                if record.get('atlas'):
                    record['atlas'].pop('render_data', None)
                if not record.get('validation_required'):
                    record.pop('expected', None)
                sprite_records.append(record)
            except (ValueError, AssertionError, KeyError) as error:
                images.outputs.pop(ROOT / path, None)
                location = traceback.extract_tb(error.__traceback__)[-1]
                pending.append(dict(path=path, reason=type(error).__name__ + ': ' + str(error),
                    location=dict(file=Path(location.filename).name, line=location.lineno), source=current))
            if ordinal % 100 == 0:
                print('Staged existing Sprites:', ordinal, '/', len(selected['selected']), 'accepted', len(sprite_records), 'pending', len(pending), flush=True)
            if len(apk.loaded) > 100:
                apk.loaded.clear(); apk.env.files.clear(); apk.env.cabs.clear()
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    # Keep only dependencies referenced by successfully staged Sprite payloads.
    needed_guids = {g.decode() for raw in images.outputs.values() for g in re.findall(rb'guid: ([a-f0-9]{32})', raw)}
    retained_textures = [r for r in images.texture_records.values() if r['guid'] in needed_guids]
    needed_paths = {r['path'] for r in retained_textures}
    for path, raw in images.required.items():
        if path.removesuffix('.meta') in needed_paths:
            images.outputs[ROOT / path] = raw
    if any(path.startswith(DEPENDENCIES) for path in needed_paths):
        folder_meta = ROOT / (DEPENDENCIES.rstrip('/') + '.meta')
        if not folder_meta.exists():
            images.outputs[folder_meta] = ('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL,
                'zjcs/current-existing-sprite-texture-folder').hex
                + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode()
    outputs = []
    for path, raw in images.outputs.items():
        name = path.relative_to(ROOT).as_posix()
        previous = path.read_bytes() if path.exists() else None
        staged = work / 'staged' / name
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(raw)
        outputs.append(dict(path=name, previous_sha256=sha(previous) if previous is not None else None,
            sha256=sha(raw), meta_sha256=sha(Path(str(path) + '.meta').read_bytes()) if Path(str(path) + '.meta').exists() else None))
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    assert sha(Path(__file__).read_bytes()) == generator_sha256, 'Sprite generator changed during staging'
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        tools={name: sha((ROOT / name).read_bytes()) for name in ('scripts/refresh_current_existing_sprites.py',
            'scripts/prepare_unity_map12_team_panel_sprites.py', 'scripts/prepare_unity_profession_skill_icons.py',
            'scripts/replace_current_native_images.py', 'scripts/replace_current_texture_assets.py',
            'scripts/refresh_current_weapon_meshes.py', 'scripts/current_native_apk.py')},
        inputs=inputs, outputs=outputs, sprites=sprite_records, textures=retained_textures, pending=pending,
        validation=dict(required=any(r.get('validation_required') for r in sprite_records),
            status='pending' if any(r.get('validation_required') for r in sprite_records) else 'not-required'),
        operation='Existing, historically recorded Sprites only. Match native name and complete render-data key, preferring current online objects; follow actual current atlas/texture pointers and reuse verified complete mip conversions. Preserve Sprite paths, GUIDs and local IDs. Keep serialization and vertex attribute layouts for direct replacements; explicitly staged layout changes require successful runtime validation before installation. Only actual missing dependencies of accepted existing Sprites are added. Existing shared textures are not overwritten. Same formats require no runtime validation. Explicitly staged PNG container changes retain independent expected geometry and require successful runtime validation before installation. Other unresolved dependencies remain pending. No unused resources are converted.')
    (work / 'sprite-plan.json').write_bytes((json.dumps(plan, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Staged', len(sprite_records), 'existing Sprites,', len(retained_textures), 'texture bindings; pending', len(pending), flush=True)


def install(work, destination):
    work = work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    assert destination.is_relative_to((ROOT / 'assets/reference').resolve())
    assert not destination.exists()
    plan = json.loads((work / 'sprite-plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not plan.get('validation', {}).get('required') or plan['validation']['status'] == 'passed', 'Validate changed texture containers before installation'
    for name, digest in {**plan['inputs'], **plan['tools']}.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    for row in plan['outputs']:
        path = ROOT / row['path']
        assert (sha(path.read_bytes()) if path.exists() else None) == row['previous_sha256'], row['path']
        assert sha((work / 'staged' / row['path']).read_bytes()) == row['sha256']
        assert (sha(Path(str(path) + '.meta').read_bytes()) if Path(str(path) + '.meta').exists() else None) == row['meta_sha256']
    for row in plan['outputs']:
        if row['previous_sha256'] != row['sha256']:
            path = ROOT / row['path']
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_name(path.name + '.current.tmp')
            temporary.write_bytes((work / 'staged' / row['path']).read_bytes())
            temporary.replace(path)
    destination.write_bytes((json.dumps(plan, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Installed existing Sprites:', len(plan['sprites']), 'changed',
        sum(r['sha256'] != r['previous_sha256'] for r in plan['sprites']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection', type=Path)
    parser.add_argument('--history', type=Path)
    parser.add_argument('--texture-paths', type=Path)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--install', type=Path)
    parser.add_argument('--allow-png-container-change', action='store_true', help='Stage actual current native dependencies; runtime validation is mandatory before installation')
    parser.add_argument('--allow-sprite-format-change', action='store_true', help='Stage changed Sprite layouts; runtime validation is mandatory before installation')
    args = parser.parse_args()
    install(args.work.resolve(), args.install.resolve()) if args.install else stage(args.selection, args.history, args.texture_paths, args.work,
        allow_png_container_change=args.allow_png_container_change, allow_sprite_format_change=args.allow_sprite_format_change)
