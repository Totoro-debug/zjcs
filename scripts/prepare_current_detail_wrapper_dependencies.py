"""Install missing current native dependencies required by existing detail bindings."""
from official_source import current_version
import argparse
import copy
import json
from pathlib import Path
import re
import subprocess
import uuid

import yaml
from UnityPy.classes import PPtr

from bind_current_material_fields import compare
from bind_current_materials import guid_owners
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents
from prepare_unity_profession_reward_sprites import Dumper
from refresh_current_battle_bgm_assets import sha, encode
from refresh_current_existing_sprites import texture_equivalent
from replace_current_native_images import serialization_format
from replace_current_texture_assets import retain_editor_defaults, retain_version_layout


RECEIPT = 'assets/reference/current-partner-detail-required-dependencies-source-manifest.json'
HISTORY = 'assets/reference/partner-detail-actor-native-source-manifest.json'
PREFIX = 'unity/Assets/Official/Partners/UI/DetailActors/RequiredCurrent/'


def prepare(work, selection):
    work, selection = work.resolve(), selection.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve())
    assert selection.is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    work.mkdir(parents=True, exist_ok=True)
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, payloads, metadata, outputs = {}, {}, {}, []

    def read(path):
        assert path not in dirty, ('Concurrent dependency input edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    wanted = json.loads(read(selection.relative_to(ROOT).as_posix()))['actors']
    sharing = json.loads(read('assets/reference/shared-textures-source-manifest.json'))
    aliases = [(r['source']['guid'], r['canonical']['guid']) for r in sharing['textures']]
    guids = guid_owners(history, aliases)
    shader_proof = json.loads(read('assets/reference/current-installed-native-shaders-source-manifest.json'))
    assert shader_proof['manifest'] == current_version()
    known = {(r['source']['bundle'], r['source']['path_id']) for r in history['objects'].values()
        if r.get('type') in ('Material', 'Texture2D')}
    selected = {}
    for actor in wanted:
        for row in actor['current_materials']:
            for kind in ('texture', 'material'):
                native = row[kind]
                key = native['source']['bundle'], native['source']['path_id']
                if key not in known:
                    assert row['used_in_packet'], ('Do not convert unused atlas dependencies', key)
                    selected[key] = dict(native, type='Texture2D' if kind == 'texture' else 'Material')
    assert selected
    cache = OfficialSource().prepared_path / 'native-conversion/all-assets/windows-textures'
    inventory = json.loads(read((cache / 'source-manifest.json').relative_to(ROOT).as_posix()))
    assert inventory['manifest'] == current_version() and inventory['completed']
    assert sha(read((cache.parent / 'inventory.json').relative_to(ROOT).as_posix())) == inventory['inventory_sha256']
    wanted_ids = {(r['cab'].lower(), r['source']['path_id']) for r in selected.values() if r['type'] == 'Texture2D'}
    bank = {(r['source']['cab'].lower(), str(r['source']['path_id'])): r for r in inventory['textures']
        if (r['source']['cab'].lower(), str(r['source']['path_id'])) in wanted_ids}
    assert set(bank) == wanted_ids
    reference = 'unity/Assets/Official/Combat/Summons/3193.texture.asset'
    reference_raw = read(reference)
    # Use an already installed atlas material as the editor serialization shell.
    atlas_guid = wanted[0]['atlas_guid']['guid']
    atlas_guid = history['isolated_serialization_guids'].get(atlas_guid, atlas_guid)
    atlas_meta, = [p for p in (ROOT / 'unity/Assets/Official/Partners/UI/DetailActors/ActorData').glob('*.asset.meta')
        if ('guid: ' + atlas_guid).encode() in p.read_bytes()]
    atlas_path = atlas_meta.with_suffix('').relative_to(ROOT).as_posix()
    atlas = documents(read(atlas_path).decode())[11400000]['MonoBehaviour']
    material_guid = atlas['materials'][0]['guid']
    candidate = next(row for row in history['objects'].values() if row.get('guid') == material_guid)
    material_paths = [p for p in history['installed_output_sha256']
        if p.endswith('/' + candidate['output']) and (ROOT / p).is_file()]
    assert len(material_paths) == 1
    template = documents(read(material_paths[0]).decode())[2100000]['Material']
    assert template['serializedVersion'] == 8
    references = {}

    def metadata_for(path, file_id):
        guid = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs/current-detail-dependency/' + path).hex
        raw = ('fileFormatVersion: 2\nguid: ' + guid + '\nNativeFormatImporter:\n  externalObjects: {}\n'
            '  mainObjectFileID: ' + str(file_id) + '\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode()
        return dict(fileID=file_id, guid=guid, type=2), raw

    source = OfficialSource()
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        bundles = {}

        def original(row):
            origin = row['source']
            if origin['bundle'] not in bundles:
                bundles[origin['bundle']] = {str(o.path_id): o for o in apk.objects(origin['bundle'])}
            obj = bundles[origin['bundle']][origin['path_id']]
            assert obj.type.name == row['type'] and sha(obj.get_raw_data()) == row['sha256']
            assert apk.provenance(obj) == origin
            return obj

        for key, row in selected.items():
            if row['type'] != 'Texture2D':
                continue
            obj = original(row)
            converted = bank[(obj.assets_file.name.lower(), str(obj.path_id))]
            assert converted['source']['object_sha256'] == row['sha256'] and converted['native_format'] == 4
            cached_row, = [r for r in converted['outputs'] if r['path'].endswith('.asset')]
            cached = read((cache / cached_row['path']).relative_to(ROOT).as_posix())
            assert sha(cached) == cached_row['sha256']
            pixels = bytes.fromhex(re.search(rb'(?m)^  _typelessdata: [\'\"]?([0-9a-f]+)[\'\"]?\r?$', cached)[1].decode())
            assert sha(pixels) == converted['pixels_sha256'] and len(pixels) == converted['pixel_bytes']
            offset = 0
            for mip in converted['mips']:
                size = mip.get('native_size', mip.get('rgba_size'))
                assert size == mip['width'] * mip['height'] * 4 and mip['native_offset'] == offset
                assert sha(pixels[offset:offset + size]) == mip.get('native_sha256', mip.get('rgba_sha256'))
                offset += size
            assert offset == len(pixels)
            payload = retain_version_layout(reference_raw, retain_editor_defaults(reference_raw, cached))
            assert serialization_format(payload) == serialization_format(reference_raw) and texture_equivalent(payload, cached)
            path = PREFIX + row['name'] + '.texture.asset'
            pointer, meta = metadata_for(path, 2800000)
            payloads[path], metadata[path + '.meta'] = payload, meta
            references[key] = pointer
            guids[pointer['guid']] = dict(source=row['source'])
            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta), pointer=pointer,
                source=row['source'], object_sha256=row['sha256'], cached_output=cached_row,
                pixels_sha256=converted['pixels_sha256'], mips=converted['mips'], format_reference=reference,
                format='Existing native Texture2D serialization and complete RGBA32 mip layout'))

        def dependency(target):
            origin = apk.provenance(target)
            key = origin['bundle'], origin['path_id']
            if key in references:
                return references[key]
            assert target.type.name == 'Shader', ('Unexpected new material dependency', key)
            choices = [r for r in shader_proof['outputs'] if (r['source']['bundle'], r['source']['path_id']) == key
                and r['original_sha256'] == sha(target.get_raw_data())]
            assert choices
            for row in choices:
                if sha(read(row['path'])) != row['sha256']:
                    continue
                meta = read(row['path'] + '.meta')
                assert sha(meta) == row['meta_sha256']
                pointer = dict(fileID=4800000, guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode(), type=3)
                guids[pointer['guid']] = dict(source=origin)
                references[key] = pointer
                return pointer
            raise ValueError('Current shader payload is no longer installed')

        for key, row in selected.items():
            if row['type'] != 'Material':
                continue
            obj = original(row)
            native = copy.deepcopy(template)

            def project(value, field):
                if isinstance(value, dict):
                    if set(value) == {'m_FileID', 'm_PathID'}:
                        return dependency(PPtr(**value, assetsfile=obj.assets_file).deref()) if value['m_PathID'] else dict(fileID=0)
                    result = {k: project(v, field + '/' + k) for k, v in value.items()}
                    return dict(serializedVersion=3, **result) if field == 'Material/m_SavedProperties' else result
                if isinstance(value, (list, tuple)):
                    if field in ('Material/stringTagMap', 'Material/m_SavedProperties/m_TexEnvs', 'Material/m_SavedProperties/m_Ints',
                            'Material/m_SavedProperties/m_Floats', 'Material/m_SavedProperties/m_Colors'):
                        values = dict(value)
                        assert len(values) == len(value)
                        return {k: project(v, field + '/' + k) for k, v in values.items()}
                    return [project(v, field + '/' + str(i)) for i, v in enumerate(value)]
                return int(value) if isinstance(value, bool) else value

            fields = obj.read_typetree(check_read=True)
            native.update({k: project(v, 'Material/' + k) for k, v in fields.items()})
            assert set(native) == set(template) and native['serializedVersion'] == template['serializedVersion']
            refs = []
            compare(fields, native, obj, apk, guids, refs, 'Material')
            payload = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!21 &2100000\n'
                + yaml.dump(dict(Material=native), Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()
            compare(fields, documents(payload.decode())[2100000]['Material'], obj, apk, guids, [], 'Material')
            path = PREFIX + row['name'] + '.mat'
            pointer, meta = metadata_for(path, 2100000)
            payloads[path], metadata[path + '.meta'] = payload, meta
            references[key] = pointer
            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta), pointer=pointer,
                source=row['source'], object_sha256=row['sha256'], references=refs,
                format_reference=material_paths[0], format='Existing complete native Material format 8 and saved-property map format 3'))
        read(apk.native_union_identity['path'])

    folder = PREFIX.rstrip('/')
    assert not (ROOT / folder).exists() and not (ROOT / (folder + '.meta')).exists()
    folder_guid = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs/current-detail-dependency/' + folder).hex
    metadata[folder + '.meta'] = ('fileFormatVersion: 2\nguid: ' + folder_guid + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode()
    for name in ('prepare_current_detail_wrapper_dependencies.py', 'bind_current_material_fields.py', 'bind_current_materials.py',
            'prepare_unity_profession_reward_sprites.py', 'refresh_current_existing_sprites.py', 'replace_current_native_images.py',
            'replace_current_texture_assets.py', 'current_native_apk.py'):
        read('scripts/' + name)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for path, raw in {**payloads, **metadata}.items():
        assert not (ROOT / path).exists(), path
        staged = work / 'staged' / path
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(raw)
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        metadata=[dict(path=p, sha256=sha(raw)) for p, raw in metadata.items()],
        operation='Add only missing current Material/Texture2D references used by already installed detail skeleton packet pages and its native atlas. Reuse cached current official texture conversions with complete mip/hash checks and current installed shader programs. Preserve the established Texture2D/Material serialized layouts; compare every projected material field and PPtr. No unused actor, skin, animation, atlas-page or runtime texture conversion. Existing binding updates are recorded separately; unchanged native formats require no runtime verification.')
    (work / 'current-detail-wrapper-dependencies-plan.json').write_bytes(encode(result))
    for path, raw in {**payloads, **metadata}.items():
        target = ROOT / path
        assert not target.exists()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (ROOT / RECEIPT).write_bytes(encode(result))
    print('Installed required current detail dependencies:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--selection', type=Path, required=True)
    args = parser.parse_args()
    prepare(args.work, args.selection)
