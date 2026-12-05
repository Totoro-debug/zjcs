"""Stage the twelve installed legacy dungeon Common sprites against current atlases."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import re
import subprocess

import yaml
from current_native_apk import CurrentNativeApk
from official_source import ROOT, OfficialSource
from official_manifest import read_asset_manifest
from prepare_unity_profession_skill_icons import ProfessionSprites
from prepare_unity_profession_reward_sprites import Dumper
from refresh_current_existing_sprites import typed_editor_defaults, vertex_format
from refresh_current_weapon_meshes import documents, same_native_fields
from replace_current_native_images import serialization_format
from refresh_current_home_tip_source_objects import encode, sha

BASE = 'unity/Assets/Official/Dungeons/884/Image/UI/Common/Common_Atlas/'
NAMES = ('ItemPiece2', 'ItemBattleData', 'ImgShare', 'ImgLine_Career', 'ImgItemTipBg', 'ImgItemIcon_NumBg',
         'ImgGameEndPanelBase_Report', 'ImgGameEndPanelBase_Like', 'ImgFunction_Bg2_0',
         'ImgBg_Star1', 'ImgBg_CountText_0', 'ImgBg_CountTextadd')
HUD = 'assets/reference/battle-hud/current-images-source-manifest.json'


def prepare(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (work / 'sprite-plan.json').exists()
    os.utime(work, None)
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, sprite_rows, texture_rows, payloads = {}, [], {}, {}

    def read(path):
        assert path not in dirty, ('Concurrent resource change', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    hud = json.loads(read(HUD))
    assert hud['manifest'] == source.version and hud['apk_sha256'] == source.apk_sha256
    textures = {r['identity'].lower(): r for r in hud['textures']}
    hud_outputs = {r['path']: r['sha256'] for r in hud['outputs']}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        catalog = {r['guid']: r for r in read_asset_manifest(source.manifest_bytes('DefaultPackage', apk.archive)) if r['guid']}

        class Images(ProfessionSprites):
            def texture(self, obj):
                key = (obj.assets_file.name + ':' + str(obj.path_id)).lower()
                row = textures[key]
                assert row['object_sha256'] == sha(obj.get_raw_data())
                raw, meta = read(row['path']), read(row['path'] + '.meta')
                assert sha(raw) == row['sha256'] and sha(meta) == hud_outputs[row['path'] + '.meta']
                assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() == row['guid']
                texture_rows[key] = dict(row, meta_sha256=sha(meta), reused=True)
                return row

            def write(self, kind, obj, data):
                assert kind == 'Sprite'
                previous = self.previous
                old = deepcopy(self.old)
                for key in ('m_AtlasName', 'm_PackingTag', 'm_SpriteID'):
                    if key in old and key not in data:
                        assert old[key] in (None, '', 'null')
                        data[key] = None if old[key] in (None, 'null') else ''
                        old[key] = data[key]
                if 'm_AtlasRD' in old and 'm_AtlasRD' not in data:
                    atlas = old['m_AtlasRD']
                    if atlas == old['m_RD']:
                        data['m_AtlasRD'] = deepcopy(data['m_RD'])
                    else:
                        assert not atlas['texture']['fileID'] and not atlas['alphaTexture']['fileID']
                        assert not atlas['m_SubMeshes'] and int(atlas['m_VertexData']['m_VertexCount']) == 0
                        data['m_AtlasRD'] = typed_editor_defaults(atlas)
                        old['m_AtlasRD'] = data['m_AtlasRD']
                raw = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!213 &' + str(self.file_id) + '\n'
                    + yaml.dump(dict(Sprite=data), Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()
                changed_layout = serialization_format(previous) != serialization_format(raw) or vertex_format(self.old) != vertex_format(data)
                try:
                    same_native_fields(data, old)
                    raw = previous
                except (AssertionError, TypeError, ValueError):
                    if b'\r\n' in previous:
                        raw = raw.replace(b'\n', b'\r\n')
                payloads[self.path] = raw
                return dict(path=self.path, previous_sha256=sha(previous), sha256=sha(raw),
                    meta_sha256=self.meta_sha256, guid=self.guid, local_file_id=self.file_id,
                    identity=obj.assets_file.name + ':' + str(obj.path_id), source=apk.provenance(obj),
                    object_sha256=sha(obj.get_raw_data()), sprite_layout_changed=changed_layout,
                    validation_required=True,
                    historical=dict(git_commit=baseline, previous_sha256=sha(previous),
                        previous_texture=self.old['m_RD']['texture']),
                    operation='Keep the installed Sprite path, GUID and object ID; project every current native field and atlas UV through the shared converter. Replace the old PNG dependency with already-installed current native atlases; validate the changed dependency container before installation.')

        images = Images(apk)
        baseline = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()
        for name in NAMES:
            path = BASE + name + '.asset'
            raw, meta = read(path), read(path + '.meta')
            original, = documents(raw).values()
            assert original['__class__'] == 213 and original['__id__'] == 21300000
            old = original['Sprite']
            render_key, = old['m_RenderDataKey']
            location = catalog[render_key]
            obj = apk.asset(location['bundle'], location['path'])
            assert obj.type.name == 'Sprite' and obj.peek_name() == old['m_Name']
            fields = obj.read_typetree(check_read=True)
            key, local_id = fields['m_RenderDataKey']
            assert ''.join(f"{key['data[' + str(i) + ']']:08x}"[::-1] for i in range(4)) == render_key
            assert local_id == int(old['m_RenderDataKey'][render_key])
            images.path, images.previous, images.old = path, raw, old
            images.file_id, images.meta_sha256 = original['__id__'], sha(meta)
            images.guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
            images.sprites.clear()
            row = images.sprite(obj)
            row['original_asset'] = location
            sprite_rows.append(row)
            inputs.pop(path)
            print('Staged existing dungeon Sprite:', name, flush=True)
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    assert len(sprite_rows) == 12 and len(texture_rows) == 2
    outputs = []
    for row in sprite_rows:
        path = row['path']
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payloads[path])
        outputs.append({k: row[k] for k in ('path', 'previous_sha256', 'sha256', 'meta_sha256')})
    for helper in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/official_source.py',
                   'scripts/official_apk.py', 'scripts/official_manifest.py', 'scripts/prepare_unity_profession_skill_icons.py',
                   'scripts/prepare_unity_profession_reward_sprites.py', 'scripts/prepare_unity_map12_team_panel_sprites.py',
                   'scripts/refresh_current_existing_sprites.py', 'scripts/refresh_current_weapon_meshes.py',
                   'scripts/replace_current_native_images.py', Path(__file__).relative_to(ROOT).as_posix()):
        read(helper)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, tools={},
        outputs=outputs, sprites=sprite_rows, textures=list(texture_rows.values()), pending=[],
        validation=dict(required=True, status='pending'),
        operation='Update only the twelve installed dungeon Common Sprite assets. Resolve each complete render key through the fixed current catalog and consume the actual native atlas render map. Reuse the two installed verified current HUD atlases without converting new textures. Preserve local identities and compatible editor fields; changed PNG-to-native texture dependencies require actual Unity validation. Old carrier cleanup follows only after installation and fresh reference checks.')
    (work / 'sprite-plan.json').write_bytes(encode(plan))
    print('Staged twelve existing Sprites against two already-installed current atlases', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work.resolve())
