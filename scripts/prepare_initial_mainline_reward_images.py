"""Bind initial-weapon reward images using exact current manifest addresses."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

import yaml

from official_apk import Apk, ROOT
from official_manifest import read_asset_manifest
from prepare_current_creation_ui_sprites import CurrentUiSprites
from prepare_partner_card_native import Dumper
from prepare_unity_profession_character_resources import meta

DEST = ROOT / 'unity/Assets/Official/Home/InitialMainlineRewardImages'
CATALOG = ROOT / 'unity/Assets/Game/Resources/Home/InitialMainlineRewardImages.asset'
PROOF = ROOT / 'assets/reference/character-creation/initial-mainline-reward-images-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    previous = json.loads(PROOF.read_bytes()) if PROOF.exists() else {}
    for path, digest in previous.get('outputs', {}).items():
        if sha((ROOT / path).read_bytes()) != digest:
            raise ValueError('Preserve changed initial reward image: ' + path)
    story_path = ROOT / 'unity/Assets/Official/Home/Source/initial-mainline-stories.json'
    story = json.loads(story_path.read_bytes())
    reward_ids = {node['AwardId'] for node in story['graphs']['InitialWeapon']['nodes'].values()
        if node['_type'] == 'GetFixAwardNode'}
    item_ids = {int(key) for row in story['fixedRewards'] if row['Id'] in reward_ids for key in row['Reward']}
    listed = subprocess.run(['rg', '--files', 'unity/Assets', '-g', '*.meta'],
        cwd=ROOT, capture_output=True, text=True, check=True)
    guid_paths = {}
    for name in listed.stdout.splitlines():
        with (ROOT / name).open('rb') as stream:
            match = re.search(rb'(?m)^guid: ([0-9a-f]{32})', stream.read(256))
        if match:
            guid_paths.setdefault(match[1].decode(), []).append(name)
    outputs, dependencies = {}, {}

    def record(path):
        outputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())

    def install(row, kind):
        source = ROOT / row['path']
        raw = source.read_bytes()
        if sha(raw) != row['sha256']:
            raise ValueError('Converted original reward image changed')
        matches = guid_paths.get(row['guid'], [])
        if len(matches) > 1:
            raise ValueError('Duplicate native reward image GUID: ' + row['guid'])
        if matches:
            target = (ROOT / matches[0]).with_suffix('')
            if target.read_bytes().replace(b'\r\n', b'\n') != raw.replace(b'\r\n', b'\n'):
                raise ValueError('Canonical original reward image differs: ' + str(target))
            for path in (target, Path(str(target) + '.meta')):
                dependencies[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        else:
            target = DEST / (kind + '-' + row['guid'] + '.asset')
            target.parent.mkdir(parents=True, exist_ok=True)
            for suffix in ('', '.meta'):
                payload = Path(str(source) + suffix).read_bytes()
                dest = Path(str(target) + suffix)
                if dest.exists() and dest.read_bytes() != payload:
                    raise ValueError('Preserve changed original reward image: ' + str(dest))
                dest.write_bytes(payload)
                record(dest)
        return dict(row, path=target.relative_to(ROOT).as_posix())

    with Apk.current() as apk:
        table_path = apk.source.prepared_path / 'official-data/tables.json'
        items = {row['ClassId']: row for row in json.loads(table_path.read_bytes())['item']}
        records = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
        converter = CurrentUiSprites(apk, work / 'initial-reward-images')
        bindings, entries = [], []
        for item_id in sorted(item_ids):
            item = items[item_id]
            address = 'Assets/Image/' + item['RawIcon']
            asset, = [row for row in records if row['address'] == address or row['path'] == address + '.png']
            original, = [pointer.deref() for path, pointer in apk.container(asset['bundle'])
                if path.casefold() == asset['path'].casefold() and pointer.deref().type.name == 'Sprite']
            sprite = install(converter.sprite(original), 'sprite')
            bindings.append(dict(item=item, manifest_asset=asset, sprite=sprite))
            entries.append(dict(Path=address, AssetGuid=asset['guid'],
                Asset=dict(fileID=21300000, guid=sprite['guid'], type=2)))
        textures = [install(row, 'texture') for row in converter.textures.values()]
        if DEST.exists():
            if not Path(str(DEST) + '.meta').exists(): meta(DEST, folder=True)
            record(Path(str(DEST) + '.meta'))
        script = ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs'
        script_guid = re.search(r'(?m)^guid: (\w+)', Path(str(script) + '.meta').read_text())[1]
        catalog = dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0),
            m_PrefabInstance=dict(fileID=0), m_PrefabAsset=dict(fileID=0), m_GameObject=dict(fileID=0),
            m_Enabled=1, m_EditorHideFlags=0, m_Script=dict(fileID=11500000, guid=script_guid, type=3),
            m_Name='InitialMainlineRewardImages', m_EditorClassIdentifier='', Entries=entries)
        encoded = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\n'
            + yaml.dump(dict(MonoBehaviour=catalog), Dumper=Dumper, sort_keys=False)).encode()
        if CATALOG.exists() and CATALOG.relative_to(ROOT).as_posix() not in previous.get('outputs', {}):
            raise ValueError('Preserve an unrecognized initial reward image catalog')
        CATALOG.write_bytes(encoded)
        if not Path(str(CATALOG) + '.meta').exists(): meta(CATALOG, native=True)
        for path in (CATALOG, Path(str(CATALOG) + '.meta')): record(path)
        inputs = [Path(__file__).resolve(), story_path, table_path, script, Path(str(script) + '.meta'),
            ROOT / 'scripts/official_manifest.py', ROOT / 'scripts/prepare_current_creation_ui_sprites.py',
            ROOT / 'scripts/prepare_current_creation_skin_icons.py', ROOT / 'scripts/prepare_unity_map12_team_panel_sprites.py',
            ROOT / 'scripts/prepare_unity_profession_reward_sprites.py']
        PROOF.write_text(json.dumps(dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256,
            inputs={p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in inputs},
            bindings=bindings, textures=textures, outputs=outputs, dependencies=dependencies),
            ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
        print('Bound original initial reward images:', sorted(item_ids), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
