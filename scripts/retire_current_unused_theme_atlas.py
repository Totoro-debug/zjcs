"""Remove the old CollectNote atlas after its existing Sprites moved to the current page."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from home_native_output_retirement import retire
from inventory_resource_source_versions import records
from official_source import ROOT, OfficialSource
from refresh_current_home_tip_source_objects import encode, sha
from refresh_current_remaining_native_textures import check_mips, native_records
from refresh_current_weapon_meshes import documents

PARENT = 'assets/reference/current-remaining-native-textures-source-manifest.json'
RECEIPT = 'assets/reference/current-unused-theme-atlas-retirement-source-manifest.json'
HISTORY = 'assets/reference/battle-animation/theme-npc-native-source-manifest.json'
CURRENT = 'assets/reference/battle-animation/current-theme-npc-images-source-manifest.json'
BASE = 'unity/Assets/Official/Combat/ThemeUI/Resources/Combat/Theme/LuoTianYi/'
TARGET = BASE + 'Converted/ef8030cc68347acf.asset'


def prepare(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    os.utime(work, None)
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent retirement input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    parent_raw = read(PARENT)
    parent = json.loads(parent_raw)
    assert parent['manifest'] == source.version and parent['apk_sha256'] == source.apk_sha256
    assert TARGET in {r['path'] for r in parent['pending']}
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()
    assert sha(subprocess.check_output(['git', 'show', revision + ':' + PARENT], cwd=ROOT)) == sha(parent_raw)
    inputs.pop(PARENT)
    history, current = json.loads(read(HISTORY)), json.loads(read(CURRENT))
    assert current['manifest'] == source.version and current['apk_sha256'] == source.apk_sha256
    raw, meta = read(TARGET), read(TARGET + '.meta')
    assert sha(raw) == parent['inputs'][TARGET] and sha(meta) == parent['inputs'][TARGET + '.meta']
    assert any(r[0] == TARGET and r[1] == sha(raw) for r in records(history))
    guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
    old, = [r for r in native_records(history) if r['record'].get('type') == 'Texture2D'
        and (r['record'].get('guid') == guid or any(Path(p).name == Path(TARGET).name for p in r['paths']))]
    assert old['record']['type'] == 'Texture2D'
    assert re.search(rb'(?m)^  m_Name: (.*?)\r?$', raw)[1] == b'sactx-0-1024x1024-ASTC 6x6-CollectNote_Atlas-3e8c43a1'
    old_sprites = [r for r in history['objects'].values() if r.get('type') == 'Sprite'
        and '/CollectNote_Atlas/' in r.get('output', '')]
    assert len(old_sprites) == 5
    outputs = {r['path']: r for r in current['outputs']}
    sprites = {r['path']: r for r in current['sprites']}
    textures = {r['identity']: r for r in current['textures']}
    cache = source.prepared_path / 'native-conversion'
    consumers, verified = [], set()
    with CurrentNativeApk(cache, source.version) as apk:
        objects = {str(o.path_id): o for o in apk.objects(old['record']['source']['bundle'])}
        assert old['record']['source']['path_id'] not in objects
        conversion = json.loads(read((cache / 'all-assets/windows-textures/source-manifest.json').relative_to(ROOT).as_posix()))
        assert conversion['manifest'] == source.version and conversion['completed']
        assert conversion['inventory_sha256'] == sha(read((cache / 'all-assets/inventory.json').relative_to(ROOT).as_posix()))
        for original in old_sprites:
            path = BASE + original['output']
            sprite = sprites[path]
            installed = read(path)
            assert sha(installed) == outputs[path]['sha256'] == sprite['sha256']
            assert sha(read(path + '.meta')) == sprite['meta_sha256']
            native_sprite = objects[sprite['source']['path_id']]
            assert native_sprite.type.name == 'Sprite' and sha(native_sprite.get_raw_data()) == sprite['object_sha256']
            texture = textures[sprite['texture']]
            native_texture = objects[texture['source']['path_id']]
            assert native_texture.type.name == 'Texture2D' and sha(native_texture.get_raw_data()) == texture['object_sha256']
            installed_fields = next(iter(documents(installed).values()))['Sprite']
            assert installed_fields['m_RD']['texture']['guid'] == texture['guid']
            texture_path = texture['path']
            texture_payload = read(texture_path)
            assert sha(texture_payload) == outputs[texture_path]['sha256'] == texture['sha256']
            assert sha(read(texture_path + '.meta')) == outputs[texture_path + '.meta']['sha256']
            if texture_path not in verified:
                row, = [r for r in conversion['textures'] if r['source']['object_sha256'] == texture['object_sha256']
                    and r['source']['path_id'] == texture['source']['path_id']]
                check_mips(native_texture.read(check_read=True), row, texture_payload)
                verified.add(texture_path)
            consumers.append(dict(path=path, sha256=sha(installed), source=sprite['source'],
                object_sha256=sprite['object_sha256'], texture_path=texture_path, texture_guid=texture['guid']))
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    previous = {TARGET: inputs.pop(TARGET), TARGET + '.meta': inputs.pop(TARGET + '.meta')}
    for helper in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/official_apk.py',
                   'scripts/home_native_output_retirement.py', 'scripts/inventory_resource_source_versions.py',
                   'scripts/refresh_current_remaining_native_textures.py', 'scripts/refresh_current_weapon_meshes.py',
                   Path(__file__).relative_to(ROOT).as_posix()):
        read(helper)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        basis=dict(path=PARENT, sha256=sha(parent_raw), git_revision=revision),
        candidates=[dict(path=TARGET, guid=guid, previous_sha256=sha(raw), meta_sha256=sha(meta),
            historical=dict(receipt=HISTORY, object_pointer=old['pointer'], source=old['record']['source'], object_sha256=old['sha256']))],
        current_consumers=consumers, retained_previous_outputs=previous,
        operation='Retire only the authenticated old CollectNote texture and metadata. All five installed old-page Sprites already use their complete current replacement page. Verify current native objects, installed output hashes and full mip data, then scan GUIDs and Resources addresses before removing any carrier. Keep source identities and hashes without old payload backups or new conversions.')
    assert (ROOT / PARENT).read_bytes() == parent_raw
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Prepared unused old theme atlas; current Sprite consumers:', len(consumers), flush=True)


def install(work):
    proof = json.loads((ROOT / RECEIPT).read_bytes())
    assert proof['manifest'] == OfficialSource().version
    parent_raw = (ROOT / PARENT).read_bytes()
    assert sha(parent_raw) == proof['basis']['sha256']
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert PARENT not in dirty
    for path, digest in {**proof['inputs'], **proof['retained_previous_outputs']}.items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    result = retire(work, receipt=ROOT / RECEIPT, destination=ROOT / BASE, tag='unused-theme-atlas')
    removed = result['retired_previous_outputs']
    parent = json.loads(parent_raw)
    parent['pending'] = [r for r in parent['pending'] if r['path'] not in removed]
    for path, digest in removed.items():
        assert parent['inputs'].pop(path) == digest
        parent.setdefault('historical_retired_texture_inputs', {})[path] = digest
    parent['inputs'][RECEIPT] = sha((ROOT / RECEIPT).read_bytes())
    parent['unused_theme_atlas_retirement'] = dict(path=RECEIPT, sha256=sha((ROOT / RECEIPT).read_bytes()))
    assert (ROOT / PARENT).read_bytes() == parent_raw
    (ROOT / PARENT).write_bytes(encode(parent))
    print('Retired theme atlas files:', len(removed), 'remaining texture recovery:', len(parent['pending']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else prepare)(args.work.resolve())
