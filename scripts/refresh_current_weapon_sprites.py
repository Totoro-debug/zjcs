"""Refresh existing weapon Sprites and only their actually required texture bindings."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import uuid

import yaml

from bind_current_materials import sha
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from official_manifest import read_asset_manifest
from prepare_current_partner_native import documents
from prepare_unity_profession_reward_sprites import Dumper
from prepare_unity_profession_skill_icons import ProfessionSprites
from replace_current_native_images import serialization_format
from replace_current_shader_supplements import encode
from replace_current_texture_assets import retain_editor_defaults, retain_version_layout


PREFIX = 'unity/Assets/Official/Combat/WeaponPrefabs/Resources/Combat/WeaponPrefabs/'
HISTORICAL = 'assets/reference/battle-animation/weapon-prefab-assets-source-manifest.json'
RECEIPT = 'assets/reference/current-weapon-sprites-source-manifest.json'


def asset_guid(raw):
    return re.search(rb'(?m)^guid: ([a-f0-9]{32})', raw)[1].decode()


def stage(work):
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    exported = cache / 'native-export/ExportedProject/Assets'
    inputs, targets, current_textures, home_sprites = {}, {}, {}, {}

    def read_receipt(path):
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return json.loads(raw)

    history = read_receipt(HISTORICAL)
    expected = {r['path']: r['sha256'] for r in history['outputs']}
    export = read_receipt((cache / 'native-export-source-manifest.json').relative_to(ROOT).as_posix())
    assert export['manifest'] == source.version
    export_hashes = {r['path']: r['sha256'] for r in export['outputs']}
    conversion = read_receipt((cache / 'all-assets/windows-textures/source-manifest.json').relative_to(ROOT).as_posix())
    assert conversion['manifest'] == source.version and conversion['completed']
    bank = {(Path(r['source']['input']).name, str(r['source']['path_id'])): r for r in conversion['textures']
        if r['source']['input'].startswith('inputs/DefaultPackage/')}
    for row in read_receipt('assets/reference/current-weapon-prefab-textures-source-manifest.json')['outputs']:
        current_textures[(Path(row['source']['input']).name, str(row['source']['path_id']))] = dict(
            path=row['path'], sha256=row['sha256'], meta_sha256=row['meta_sha256'])
    home = read_receipt('assets/reference/home-weapon-parts-source-manifest.json')
    assert home['manifest'] == source.version
    home_root = 'unity/Assets/Official/Home/WeaponParts/'
    for row in home['resources'].values():
        if row['type'] not in ('Texture2D', 'Sprite') or not row.get('output'):
            continue
        path = home_root + row['output']
        if path not in home['outputs'] or path + '.meta' not in home['outputs']:
            continue
        if row['type'] == 'Texture2D':
            key = row['source']['bundle'], str(row['source']['path_id'])
            current_textures.setdefault(key, dict(path=path, sha256=home['outputs'][path],
                meta_sha256=home['outputs'][path + '.meta'], object_sha256=row['original_sha256']))
        else:
            raw = (ROOT / path).read_bytes()
            assert sha(raw) == home['outputs'][path], path
            name = re.search(rb'(?m)^  m_Name: ([^\r\n]+)', raw)[1].decode().strip('"\'')
            home_sprites.setdefault((str(row['source']['path_id']), name), []).append(row)
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in expected.items():
        if not path.startswith(PREFIX) or not path.endswith('.asset'):
            continue
        raw = (ROOT / path).read_bytes()
        if not re.search(rb'(?m)^--- !u!213 &21300000', raw):
            continue
        assert path not in dirty and path + '.meta' not in dirty, path
        assert sha(raw) == digest and sha((ROOT / (path + '.meta')).read_bytes()) == expected[path + '.meta'], path
        targets[path] = dict(raw=raw, guid=asset_guid((ROOT / (path + '.meta')).read_bytes()),
            data=next(iter(documents(raw.decode('utf-8-sig')).values()))['Sprite'])
    assert len(targets) == 90
    with CurrentNativeApk(cache, source.version) as apk:
        routes = {r['path']: r for r in read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))}
        sprite_guids = {r['guid'] for r in targets.values()}
        consumer_bundles = {g: set() for g in sprite_guids}
        for original in history['originals']:
            skin = original['id']
            relative = f'Prefabs/Appearance/PlayerPart/{skin}/{skin}_Integrated.prefab'
            path = PREFIX + relative
            raw = (ROOT / path).read_bytes()
            assert sha(raw) == expected[path], path
            inputs[path] = sha(raw)
            referenced = set(g.decode() for g in re.findall(rb'guid: ([a-f0-9]{32})', raw)) & sprite_guids
            for token in referenced:
                consumer_bundles[token].add(routes['Assets/' + relative]['bundle'])

        class Images(ProfessionSprites):
            def __init__(self):
                super().__init__(apk)
                self.targets_by_identity = {}
                self.texture_records = []
                self.required_outputs = {}
                self.changed_formats = []

            def texture(self, obj):
                identity = obj.assets_file.name + ':' + str(obj.path_id)
                if identity in self.textures:
                    return self.textures[identity]
                provenance = apk.provenance(obj)
                key = provenance['bundle'], str(obj.path_id)
                record = bank[key]
                assert sha(obj.get_raw_data()) == record['source']['object_sha256']
                encoded = bytes(obj.read().get_image_data())
                for mip in record['mips']:
                    if 'source_offset' in mip:
                        start, size, digest = mip['source_offset'], mip['source_size'], mip['source_sha256']
                    else:
                        start = mip['source_face_offset'] + mip['astc_offset']
                        size, digest = mip['astc_size'], mip['astc_sha256']
                    assert sha(encoded[start:start + size]) == digest
                existing = current_textures.get(key)
                if existing:
                    path = existing['path']
                    raw, meta = (ROOT / path).read_bytes(), (ROOT / (path + '.meta')).read_bytes()
                    assert sha(raw) == existing['sha256'] and sha(meta) == existing['meta_sha256'], path
                    if existing.get('object_sha256'):
                        assert sha(obj.get_raw_data()) == existing['object_sha256']
                    inputs[path] = sha(raw)
                    inputs[path + '.meta'] = sha(meta)
                    pointer = asset_guid(meta)
                    operation = 'Reuse an already installed current texture of the exact native source identity'
                else:
                    # The old single-image Sprite and the new online particle
                    # sheet can both exist in the selected APK/resource union.
                    # Their different pixels cannot share one local texture.
                    token = sha((key[0] + ':' + key[1]).encode())[:24]
                    path = PREFIX + 'Texture2D/ExistingSpriteDependencies/' + token + '.asset'
                    assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists(), path
                    output, = [r for r in record['outputs'] if r['path'].endswith('.asset')]
                    raw = (cache / 'all-assets/windows-textures' / output['path']).read_bytes()
                    assert sha(raw) == output['sha256']
                    pointer = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs/current-weapon-sprite-dependency/' + path).hex
                    meta = ('fileFormatVersion: 2\nguid: ' + pointer + '\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 2800000\n').encode()
                    self.required_outputs[path] = raw
                    self.required_outputs[path + '.meta'] = meta
                    operation = 'Existing Sprite actually requires this distinct latest-APK texture; reuse its verified conversion only, without converting unused inputs'
                result = dict(path=path, guid=pointer, identity=identity, source=provenance,
                    object_sha256=sha(obj.get_raw_data()), sha256=sha(raw), operation=operation)
                self.texture_records.append(result)
                self.textures[identity] = result
                return result

            def write(self, kind, obj, native):
                assert kind == 'Sprite'
                identity = obj.assets_file.name + ':' + str(obj.path_id)
                path = self.targets_by_identity[identity]
                previous = targets[path]['raw']
                old = targets[path]['data']
                for key in ('m_AtlasName', 'm_PackingTag', 'm_SpriteID'):
                    if key in old and key not in native:
                        assert old[key] in (None, ''), (path, key)
                        native[key] = ''
                if 'm_AtlasRD' in old and 'm_AtlasRD' not in native:
                    atlas = old['m_AtlasRD']
                    assert not atlas['texture']['fileID'] and not atlas['alphaTexture']['fileID']
                    assert not atlas['m_SubMeshes'] and not atlas['m_VertexData']['m_VertexCount']
                    native['m_AtlasRD'] = deepcopy(atlas)
                raw = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!213 &21300000\n' +
                    yaml.dump(dict(Sprite=native), Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()
                if serialization_format(previous) != serialization_format(raw):
                    self.changed_formats.append(path)
                if b'\r\n' in previous:
                    raw = raw.replace(b'\n', b'\r\n')
                self.outputs[ROOT / path] = raw
                meta = (ROOT / (path + '.meta')).read_bytes()
                return dict(path=path, sha256=sha(raw), previous_sha256=sha(previous), meta_sha256=sha(meta),
                    guid=asset_guid(meta), identity=identity, source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()))

        images = Images()
        for ordinal, (path, target) in enumerate(targets.items(), 1):
            meta_path = Path(str(exported / path.removeprefix(PREFIX)) + '.meta')
            raw = meta_path.read_bytes()
            assert sha(raw) == export_hashes[meta_path.relative_to(cache / 'native-export').as_posix()]
            inputs[meta_path.relative_to(ROOT).as_posix()] = sha(raw)
            bundle_hint = re.search(rb'(?m)^  assetBundleName: ([^\r\n]+)', raw)
            bundles = set(consumer_bundles[target['guid']])
            if bundle_hint:
                bundles.add(bundle_hint[1].decode().strip() + '.bundle')
            objects = {(o.assets_file.name.lower(), str(o.path_id)): o for bundle in bundles for o in apk.objects(bundle)
                if o.type.name == 'Sprite' and o.read().m_Name == target['data']['m_Name']}
            objects = list(objects.values())
            online_objects = [o for o in objects if apk.provenance(o).get('origin') == 'official_cdn']
            if len(online_objects) == 1:
                objects = online_objects
            assert len(objects) == 1, (path, len(objects))
            obj = objects[0]
            online = [r for r in home_sprites.get((str(obj.path_id), obj.read().m_Name), [])
                if r['source'].get('origin') == 'official_cdn']
            if len(online) == 1:
                row = online[0]
                candidate, = [o for o in apk.objects(row['source']['bundle']) if str(o.path_id) == str(row['source']['path_id'])]
                assert sha(candidate.get_raw_data()) == row['original_sha256']
                obj = candidate
            identity = obj.assets_file.name + ':' + str(obj.path_id)
            assert identity not in images.targets_by_identity, ('Two existing Sprite files need explicit alias handling', path)
            images.targets_by_identity[identity] = path
            images.sprite(obj)
            if ordinal % 30 == 0:
                print('Staged existing current weapon Sprites:', ordinal, flush=True)
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
        payloads = {p.relative_to(ROOT).as_posix(): raw for p, raw in images.outputs.items()}
        payloads.update(images.required_outputs)
        for path in list(images.required_outputs):
            parent = (ROOT / path).parent
            while parent != ROOT / PREFIX.rstrip('/') and not parent.exists():
                meta_path = Path(str(parent) + '.meta')
                relative = meta_path.relative_to(ROOT).as_posix()
                token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs/current-weapon-sprite-folder/' + relative).hex
                payloads[relative] = ('fileFormatVersion: 2\nguid: ' + token + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode()
                parent = parent.parent
        outputs = []
        for path, raw in payloads.items():
            staged = work / 'sprite-staged' / path
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(raw)
            outputs.append(dict(path=path, sha256=sha(raw), previous_sha256=sha((ROOT / path).read_bytes()) if (ROOT / path).exists() else None))
        proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
            inputs=[dict(path=p, sha256=h) for p, h in inputs.items()], outputs=outputs,
            sprites=list(images.sprites.values()), textures=images.texture_records, changed_formats=images.changed_formats,
            generators=[dict(path='scripts/' + p, sha256=sha((ROOT / 'scripts' / p).read_bytes())) for p in (
                'refresh_current_weapon_sprites.py', 'prepare_unity_map12_team_panel_sprites.py',
                'prepare_unity_profession_skill_icons.py', 'prepare_unity_profession_reward_sprites.py')],
            scope='Only the 90 already installed standalone weapon Sprites and their actual texture dependencies. Recover original native meshes, atlas UVs, pivots, rects and physical shapes through the existing converter. Prefer exact online native counterparts already used by current Home assets; retain a unique latest-APK object when no exact online counterpart remains. Preserve Sprite paths/GUIDs/local IDs. Reuse installed current textures by source identity, and keep distinct required APK textures separate from changed online particle sheets. No unused Sprite or texture conversion.')
        (work / 'sprite-plan.json').write_bytes(encode(proof))
        print('Staged Sprites:', len(proof['sprites']), 'texture bindings:', len(proof['textures']),
            'new required textures:', sum(p.endswith('.asset') for p in images.required_outputs),
            'changed formats:', len(proof['changed_formats']), flush=True)


def install(work):
    destination = ROOT / RECEIPT
    assert not destination.exists(), destination
    proof = json.loads((work / 'sprite-plan.json').read_bytes())
    assert not proof['changed_formats'], 'Changed Sprite formats require module validation before installation'
    for row in proof['inputs'] + proof['generators']:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256'], row['path']
    for row in proof['outputs']:
        path = ROOT / row['path']
        assert (sha(path.read_bytes()) if path.exists() else None) == row['previous_sha256'], row['path']
        assert sha((work / 'sprite-staged' / row['path']).read_bytes()) == row['sha256']
    for row in proof['sprites']:
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    for row in proof['outputs']:
        path = ROOT / row['path']
        path.parent.mkdir(parents=True, exist_ok=True)
        if row['sha256'] != row['previous_sha256']:
            path.write_bytes((work / 'sprite-staged' / row['path']).read_bytes())
    destination.write_bytes(encode(proof))
    print('Installed existing current weapon Sprites:', len(proof['sprites']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    work = args.work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    install(work) if args.install else stage(work)
