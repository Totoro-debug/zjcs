"""Stage current atlas content for existing Windows image bundles only."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import subprocess

import UnityPy

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from prepare_unity_map13_entity_sprites import decode_sprite_texture, get_typetree_node
from refresh_current_battle_bgm_assets import encode, sha


NAMES = {'defaultpackage_assets_image_mapentity_interactiveentity_pickup_atlas.bundle',
    'defaultpackage_assets_image_ui_world.bundle'}
FIELDS = {'m_TextureFormat', 'm_CompleteImageSize', 'image data', 'm_StreamData', 'm_PlatformBlob', 'm_Name'}


def signature(obj):
    node = obj.assets_file.types[obj.type_id].node or get_typetree_node(obj.class_id, obj.assets_file.version)
    return [(n.m_Type, n.m_Name, n.m_Level, n.m_ByteSize, n.m_Version or 1, n.m_MetaFlag or 0,
        n.m_TypeFlags or 0) for n in node.traverse()]


def pointers(value):
    if isinstance(value, dict):
        if set(value) == {'m_FileID', 'm_PathID'}:
            yield value
        else:
            for item in value.values():
                yield from pointers(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from pointers(item)


def render_key(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'))


def stage(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    plan_path = work / 'current-map-sprite-atlas-change-plan.json'
    assert not plan_path.exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, decoded = {}, [], {}
    source = OfficialSource()

    def read(path):
        assert path not in dirty, path
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw)
        inputs[path] = sha(raw)
        return raw

    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for map_id in (13, 14):
            history_path = f'assets/reference/official-map/map{map_id}-native-entity-sprites-source-manifest.json'
            history = json.loads(read(history_path))
            for index, package in enumerate(history['packages']):
                if package['bundle'] not in NAMES:
                    continue
                path = package['output']['path']
                before, meta = read(path), read(path + '.meta')
                assert sha(before) == package['output']['sha256']
                environment = UnityPy.load(before)
                old = {obj.path_id: obj for obj in environment.objects}
                current = {obj.path_id: obj for obj in apk.objects(package['bundle'])}
                assert set(old) <= set(current)
                old_fields = {pid: obj.read_typetree(check_read=True) for pid, obj in old.items()}
                expected = {pid: sha(obj.get_raw_data()) for pid, obj in old.items()}
                records, pruned = [], []
                wanted_keys = {render_key(current[pid].read_typetree(check_read=True)['m_RenderDataKey'])
                    for pid, obj in old.items() if obj.type.name == 'Sprite'}
                for pid, obj in old.items():
                    native = current[pid]
                    assert obj.type.name == native.type.name
                    assert signature(obj) == signature(native), ('Changed native class format', path, pid)
                    assert obj.assets_file.unity_version == native.assets_file.unity_version
                    fields = native.read_typetree(check_read=True)
                    record = dict(path_id=str(pid), type=obj.type.name, source=apk.provenance(native),
                        object_sha256=sha(native.get_raw_data()))
                    if obj.type.name == 'Sprite':
                        assert fields == old_fields[pid], ('Existing sprite fields changed', path, pid)
                    elif obj.type.name == 'SpriteAtlas':
                        body = deepcopy(fields)
                        packed, names = body['m_PackedSprites'], body['m_PackedSpriteNamesToIndex']
                        assert len(packed) == len(names)
                        chosen = [(pointer, name) for pointer, name in zip(packed, names)
                            if pointer['m_FileID'] == 0 and pointer['m_PathID'] in old]
                        body['m_PackedSprites'] = [row[0] for row in chosen]
                        body['m_PackedSpriteNamesToIndex'] = [row[1] for row in chosen]
                        body['m_RenderDataMap'] = [(key, data) for key, data in body['m_RenderDataMap']
                            if render_key(key) in wanted_keys]
                        assert {row['m_PathID'] for row in body['m_PackedSprites']} == {
                            row['m_PathID'] for row in old_fields[pid]['m_PackedSprites']}
                        assert {render_key(key) for key, _ in body['m_RenderDataMap']} == {
                            render_key(key) for key, _ in old_fields[pid]['m_RenderDataMap']}
                        pruned.append(dict(path_id=str(pid), packed_sprites=len(packed) - len(chosen),
                            render_entries=len(fields['m_RenderDataMap']) - len(body['m_RenderDataMap'])))
                        expected[pid] = sha(obj.save_typetree(body))
                    elif obj.type.name == 'Texture2D':
                        assert {k: v for k, v in fields.items() if k not in FIELDS} == {
                            k: v for k, v in old_fields[pid].items() if k not in FIELDS}, ('Texture layout changed', path, pid)
                        key = package['bundle'], pid
                        if key not in decoded:
                            texture = native.read(check_read=True)
                            assert not texture.m_PlatformBlob
                            decoded[key] = decode_sprite_texture(texture)
                        pixels, mips, profile, target_format = decoded[key]
                        assert target_format == old_fields[pid]['m_TextureFormat']
                        assert len(pixels) == len(bytes(old_fields[pid]['image data']))
                        body = deepcopy(old_fields[pid])
                        body['m_Name'] = fields['m_Name']
                        body['image data'] = pixels
                        body['m_CompleteImageSize'] = len(pixels)
                        expected[pid] = sha(obj.save_typetree(body))
                        record.update(mips=mips, profile=profile, pixels_sha256=sha(pixels))
                    elif obj.type.name == 'AssetBundle':
                        # Existing original roots and local aliases keep their
                        # stable names/IDs; no new current roots are imported.
                        roots = {(name, row['asset']['m_FileID'], row['asset']['m_PathID'])
                            for name, row in fields['m_Container']}
                        for name, row in old_fields[pid]['m_Container']:
                            if not name.startswith('__zjcs/'):
                                assert (name, row['asset']['m_FileID'], row['asset']['m_PathID']) in roots
                    else:
                        raise AssertionError(obj.type.name)
                    records.append(record)
                root_file, = environment.files.values()
                payload = root_file.save(packer='lz4')
                loaded = {obj.path_id: obj for obj in UnityPy.load(payload).objects}
                assert set(loaded) == set(old)
                for pid, obj in loaded.items():
                    assert int(obj.assets_file.target_platform) == 19
                    assert sha(obj.get_raw_data()) == expected[pid]
                    for pointer in pointers(obj.read_typetree(check_read=True)):
                        assert not pointer['m_PathID'] or (pointer['m_FileID'] == 0 and pointer['m_PathID'] in loaded), (path, pid, pointer)
                staged = work / 'map-sprite-atlas-staged' / path
                staged.parent.mkdir(parents=True, exist_ok=True)
                staged.write_bytes(payload)
                outputs.append(dict(path=path, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta),
                    staged=staged.relative_to(ROOT).as_posix(), map_class_id=map_id, objects=records,
                    excluded_new_unused_atlas_entries=pruned,
                    historical=dict(receipt=history_path, package_pointer='/packages/' + str(index)),
                    format='Same complete native class type-tree layouts, Unity version, Windows image formats/dimensions/mips, object IDs, local aliases and metadata'))
                inputs.pop(path)
                print('Staged existing current atlas bundle:', map_id, package['bundle'], flush=True)
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for path in ('scripts/stage_current_map_sprite_atlases.py', 'scripts/prepare_unity_map13_entity_sprites.py',
            'scripts/prepare_unity_map13_entity_textures.py', 'scripts/prepare_unity_map13_native_scene.py',
            'scripts/current_native_apk.py', 'scripts/official_apk.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    assert len(outputs) == 4
    plan_path.write_bytes(encode(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs, installed=False, validation_required=False,
        operation='Stage only existing image bundle objects. Copy current official atlas rectangles/UV bindings for already installed sprites and current texture mips; exclude new unused packed sprites and render-map entries. Require equal complete native type-tree layouts, existing sprite fields, sampler/layout descriptors, original root identities and local closure. Preserve all old local aliases and GUIDs. No unused images are decoded or installed. Same format permits direct replacement with catalog hashes synchronized.')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    stage(parser.parse_args().work.resolve())
