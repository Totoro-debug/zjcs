"""Project current common-UI images into the two existing Windows image closures."""
import argparse
from copy import copy, deepcopy
import hashlib
import json
from pathlib import Path
import subprocess

import UnityPy
from UnityPy.classes.PPtr import PPtr

from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT
from official_bundle_reader import verify_payload
from official_manifest import read_asset_manifest, read_manifest
from official_source import OfficialSource
from prepare_unity_map13_entity_sprites import decode_sprite_texture
from refresh_current_battle_bgm_assets import encode, sha
from stage_current_map_sprite_atlases import pointers, render_key, signature


BUNDLE = 'defaultpackage_assets_image_ui_common.bundle'
PLAN = 'current-map-common-sprite-closure-change-plan.json'


class Projector:
    def __init__(self, apk, apk_objects, apk_provenance, package, history, decoder_cache):
        self.apk, self.apk_objects, self.apk_provenance = apk, apk_objects, apk_provenance
        self.package, self.history, self.decoded = package, history, decoder_cache
        self.raw = (ROOT / package['output']['path']).read_bytes()
        assert sha(self.raw) == package['output']['sha256']
        self.environment = UnityPy.load(self.raw)
        self.old = {obj.path_id: obj for obj in self.environment.objects}
        self.file, = {obj.assets_file for obj in self.old.values()}
        self.original_ids = set(self.old)
        self.source_current = {obj.path_id: obj for obj in apk.objects(BUNDLE)}
        self.templates = {obj.type.name: obj for obj in self.old.values()}
        self.mapping, self.sources, self.states, self.projected, self.records = {}, {}, {}, {}, []
        self.used_ids = set(self.old)
        self.original_bundle, = [obj for obj in self.old.values() if obj.type.name == 'AssetBundle']
        self.bundle_body = self.original_bundle.read_typetree(check_read=True)
        self.fallbacks = []
        self.registered = {}
        for pid, obj in self.old.items():
            if obj.type.name == 'AssetBundle':
                continue
            native = self.source_current.get(pid)
            domain = 'current'
            if native is None:
                paths = {name for name, entry in self.bundle_body['m_Container']
                    if not name.startswith('__zjcs/') and entry['asset']['m_PathID'] == pid}
                assert obj.type.name == 'Sprite' and len(paths) == 1
                path, = paths
                assert path not in apk_provenance['current_paths']
                catalog, = [row for row in apk_provenance['apk_catalog'] if row['path'] == path]
                assert catalog['bundle'] == BUNDLE
                candidates = []
                for name, entry in apk_provenance['roots']:
                    if name != path:
                        continue
                    assert entry['asset']['m_FileID'] == 0
                    candidate = apk_objects[entry['asset']['m_PathID']]
                    if candidate.type.name == 'Sprite':
                        candidates.append(candidate)
                native, = candidates
                assert native.peek_name() == obj.peek_name()
                domain = 'latest_apk'
                self.fallbacks.append(dict(local_path_id=str(pid), original_path=path,
                    official_asset_guid=catalog['guid'], source_path_id=str(native.path_id),
                    reason='Absent from the fixed online catalog/current bundle; existing resource remains in the selected latest APK'))
            assert native.type.name == obj.type.name
            if obj.type.name == 'Sprite':
                assert native.peek_name() == obj.peek_name()
            key = self.key(domain, native)
            assert key not in self.mapping
            self.mapping[key], self.sources[key] = pid, (domain, native)
            self.registered[pid] = key
        current_root, = [obj for obj in self.source_current.values() if obj.type.name == 'AssetBundle']
        root_sets = {
            'current': {(name, entry['asset']['m_FileID'], entry['asset']['m_PathID'])
                for name, entry in current_root.read_typetree(check_read=True)['m_Container']},
            'latest_apk': {(name, entry['asset']['m_FileID'], entry['asset']['m_PathID'])
                for name, entry in apk_provenance['roots']},
        }
        self.root_aliases = []
        for name, entry in self.bundle_body['m_Container']:
            if name.startswith('__zjcs/'):
                continue
            assert entry['asset']['m_FileID'] == 0
            key = self.registered[entry['asset']['m_PathID']]
            domain, native = self.sources[key]
            if (name, 0, native.path_id) not in root_sets[domain]:
                assert domain == 'current'
                prior, = [row for row in apk_provenance['apk_catalog'] if row['path'] == name]
                relocated, = [row for row in apk_provenance['current_catalog'] if row['guid'] == prior['guid']]
                assert (relocated['path'], 0, native.path_id) in root_sets[domain], ('Original root identity changed', name)
                self.root_aliases.append(dict(local_alias=name, current_original_path=relocated['path'],
                    official_asset_guid=prior['guid'], local_path_id=str(entry['asset']['m_PathID']),
                    source_path_id=str(native.path_id)))
        self.sprite_keys = {key for pid, key in self.registered.items() if self.old[pid].type.name == 'Sprite'}
        self.atlas_keys = {}
        for key in self.sprite_keys:
            domain, native = self.sources[key]
            fields = native.read_typetree(check_read=True)
            pointer = fields['m_SpriteAtlas']
            if pointer['m_PathID']:
                atlas = self.resolve(domain, native, pointer)
                self.atlas_keys.setdefault(self.key(domain, atlas), set()).add(render_key(fields['m_RenderDataKey']))

    @staticmethod
    def key(domain, native):
        return domain, native.assets_file.name.lower(), native.path_id

    def resolve(self, domain, owner, pointer):
        if domain == 'latest_apk':
            assert pointer['m_FileID'] == 0, 'Resolve latest-APK external dependency explicitly'
            return owner.assets_file.objects[pointer['m_PathID']]
        return PPtr(assetsfile=owner.assets_file, **pointer).deref()

    def origin(self, domain, native):
        if domain == 'current':
            return self.apk.provenance(native)
        return dict(self.apk_provenance['source'], path_id=str(native.path_id), cab=native.assets_file.name)

    def rewrite(self, value, domain, owner):
        if isinstance(value, dict):
            if set(value) == {'m_FileID', 'm_PathID'}:
                if not value['m_PathID']:
                    return dict(m_FileID=0, m_PathID=0)
                native = self.resolve(domain, owner, value)
                return dict(m_FileID=0, m_PathID=self.ensure(domain, native))
            return {name: self.rewrite(item, domain, owner) for name, item in value.items()}
        if isinstance(value, tuple):
            return tuple(self.rewrite(item, domain, owner) for item in value)
        if isinstance(value, list):
            return [self.rewrite(item, domain, owner) for item in value]
        return value

    def ensure(self, domain, native):
        key = self.key(domain, native)
        if key not in self.mapping:
            assert native.type.name in ('Texture2D', 'SpriteAtlas'), 'Only dependencies of existing images may be added'
            token = repr(key).encode()
            pid = int.from_bytes(hashlib.sha256(token).digest()[:8], 'little', signed=True)
            assert pid and pid not in self.used_ids
            template = self.templates[native.type.name]
            target = copy(template)
            target.path_id = pid
            target.assets_file = self.file
            self.file.objects[pid] = target
            self.used_ids.add(pid)
            self.mapping[key], self.sources[key] = pid, (domain, native)
        pid = self.mapping[key]
        if self.states.get(key) in ('visiting', 'done'):
            return pid
        self.states[key] = 'visiting'
        target = self.file.objects[pid]
        assert target.type.name == native.type.name
        assert signature(target) == signature(native), ('Different native class format', native.type.name)
        assert self.file.unity_version == native.assets_file.unity_version
        body = deepcopy(native.read_typetree(check_read=True))
        record = dict(local_path_id=str(pid), type=native.type.name, domain=domain,
            source=self.origin(domain, native), object_sha256=sha(native.get_raw_data()),
            dependency_added=pid not in self.original_ids)
        if native.type.name == 'SpriteAtlas':
            packed, names = body['m_PackedSprites'], body['m_PackedSpriteNamesToIndex']
            assert len(packed) == len(names)
            chosen = [(pointer, name) for pointer, name in zip(packed, names)
                if pointer['m_PathID'] and self.key(domain, self.resolve(domain, native, pointer)) in self.sprite_keys]
            wanted = self.atlas_keys.get(key, set())
            original_count = len(body['m_RenderDataMap'])
            body['m_PackedSprites'] = [row[0] for row in chosen]
            body['m_PackedSpriteNamesToIndex'] = [row[1] for row in chosen]
            body['m_RenderDataMap'] = [(identity, fields) for identity, fields in body['m_RenderDataMap']
                if render_key(identity) in wanted]
            assert {render_key(identity) for identity, _ in body['m_RenderDataMap']} == wanted
            record['excluded_new_unused_entries'] = dict(packed_sprites=len(packed) - len(chosen),
                render_entries=original_count - len(body['m_RenderDataMap']))
        elif native.type.name == 'Texture2D':
            if key not in self.decoded:
                texture = native.read(check_read=True)
                assert not texture.m_PlatformBlob
                self.decoded[key] = decode_sprite_texture(texture)
            pixels, mips, profile, target_format = self.decoded[key]
            if pid in self.original_ids:
                before = self.old[pid].read_typetree(check_read=True)
                assert all(body[name] == before[name] for name in
                    ('m_Width', 'm_Height', 'm_MipCount', 'm_TextureDimension', 'm_ImageCount', 'm_ColorSpace'))
                assert target_format == before['m_TextureFormat']
            body.update(m_TextureFormat=target_format, m_CompleteImageSize=len(pixels),
                **{'image data': pixels, 'm_StreamData': dict(offset=0, size=0, path=''), 'm_PlatformBlob': []})
            record.update(pixels_sha256=sha(pixels), mips=mips, profile=profile)
        else:
            assert native.type.name == 'Sprite' and key in self.sprite_keys
        body = self.rewrite(body, domain, native)
        self.projected[pid] = body
        target.save_typetree(body)
        self.states[key] = 'done'
        self.records.append(record)
        return pid

    def build(self):
        for key in list(self.sources):
            self.ensure(*self.sources[key])
        images = sorted(pid for pid in self.file.objects if pid != self.original_bundle.path_id)
        body = deepcopy(self.bundle_body)
        first = len(body['m_PreloadTable'])
        body['m_PreloadTable'].extend(dict(m_FileID=0, m_PathID=pid) for pid in images)
        for _, entry in body['m_Container']:
            entry['preloadIndex'], entry['preloadSize'] = first, len(images)
        self.projected[self.original_bundle.path_id] = body
        self.original_bundle.save_typetree(body)
        self.file.externals = []
        root, = self.environment.files.values()
        payload = root.save(packer='lz4')
        loaded = {obj.path_id: obj for obj in UnityPy.load(payload).objects}
        assert set(loaded) == set(self.file.objects) == set(self.projected)
        for pid, obj in loaded.items():
            assert int(obj.assets_file.target_platform) == 19
            actual = obj.read_typetree(check_read=True)
            expected = self.projected[pid]
            assert actual == expected, (pid, obj.type.name,
                [(name, type(actual.get(name)).__name__, type(expected.get(name)).__name__)
                    for name in set(actual) | set(expected) if actual.get(name) != expected.get(name)])
            for pointer in pointers(actual):
                assert not pointer['m_PathID'] or (pointer['m_FileID'] == 0 and pointer['m_PathID'] in loaded)
        assert self.original_ids <= set(loaded)
        return payload


def stage(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (work / PLAN).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, decoder_cache = {}, [], {}

    def read(path):
        assert path not in dirty, path
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union_raw = read(apk.native_union_identity['path'])
        union = json.loads(union_raw)
        manifest_raw = apk.archive.read(f'assets/yoo/DefaultPackage/PackageManifest_DefaultPackage_{source.apk_version}.v3.bytes')
        assert sha(manifest_raw) == union['catalogs']['DefaultPackage']['apk_manifest_sha256']
        bundle, = [row for row in read_manifest(manifest_raw)['bundles'] if row['name'] == BUNDLE]
        entry = 'assets/yoo/DefaultPackage/' + bundle['file']
        original = apk.archive.read(entry)
        digest = verify_payload(original, bundle, identity=BUNDLE)
        latest = UnityPy.load(Apk.decode(original))
        apk_objects = {obj.path_id: obj for obj in latest.objects}
        original_root, = [obj for obj in apk_objects.values() if obj.type.name == 'AssetBundle']
        current_catalog = read_asset_manifest(source.manifest_bytes('DefaultPackage', apk.archive))
        provenance = dict(source=dict(bundle=BUNDLE, bundle_hash=bundle['hash'], origin='apk_zip',
            apk_entry=entry, manifest=source.apk_version, apk_manifest=source.apk_version,
            apk_sha256=source.apk_sha256, raw_size=len(original), raw_sha256=digest),
            roots=original_root.read_typetree(check_read=True)['m_Container'],
            apk_catalog=read_asset_manifest(manifest_raw),
            current_catalog=current_catalog, current_paths={row['path'] for row in current_catalog})
        for map_id in (13, 14):
            history_path = f'assets/reference/official-map/map{map_id}-native-entity-sprites-source-manifest.json'
            history = json.loads(read(history_path))
            index, package = next((index, row) for index, row in enumerate(history['packages']) if row['bundle'] == BUNDLE)
            path = package['output']['path']
            raw, meta = read(path), read(path + '.meta')
            projector = Projector(apk, apk_objects, provenance, package, history, decoder_cache)
            payload = projector.build()
            target = work / 'map-common-sprite-staged' / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(payload), meta_sha256=sha(meta),
                staged=target.relative_to(ROOT).as_posix(), map_class_id=map_id, objects=projector.records,
                latest_apk_fallbacks=projector.fallbacks, relocated_original_root_aliases=projector.root_aliases,
                historical=dict(receipt=history_path, package_pointer='/packages/' + str(index)),
                format='Same complete native image class type trees, Unity version, existing texture formats/dimensions/mips and local identities; only required atlas/texture dependencies are added'))
            inputs.pop(path)
            print('Staged current existing common image closure:', map_id, 'objects:', len(projector.projected),
                'required dependencies added:', len(projector.projected) - len(projector.original_ids), flush=True)
    for path in ('scripts/stage_current_map_common_sprite_closures.py', 'scripts/stage_current_map_sprite_atlases.py',
            'scripts/prepare_unity_map13_entity_sprites.py', 'scripts/prepare_unity_map13_entity_textures.py',
            'scripts/prepare_unity_map13_native_scene.py', 'scripts/current_native_apk.py',
            'scripts/official_apk.py', 'scripts/official_manifest.py', 'scripts/official_bundle_reader.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    (work / PLAN).write_bytes(encode(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs, installed=False, validation_required=False,
        operation='Replace only existing common-UI image closures using the fixed current resource input. Existing images absent from that catalog may use their authenticated original asset path/GUID in the selected latest APK. Preserve every existing local object ID and root/alias; map only required current/retained-APK atlas and texture dependencies into isolated local IDs. Filter packed sprites/render entries to already installed sprites, decode only existing/required texture mips, retain current complete native image class layouts and existing texture formats/dimensions/mips, and require a complete internal pointer closure. New unused sprites are not imported.')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    stage(parser.parse_args().work.resolve())
