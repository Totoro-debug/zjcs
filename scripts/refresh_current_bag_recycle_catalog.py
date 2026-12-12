"""Refresh only the existing Bag recycling configuration projection."""
import json
from pathlib import Path
import re
import subprocess

import msgpack
from official_apk import Apk
from official_manifest import read_asset_manifest
from official_source import OfficialSource, ROOT
from official_tables import Constructors
from refresh_current_home_creation_catalog import sha, schema


def refresh():
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    constructors = Constructors(code)
    target = 'unity/Assets/Game/Resources/Home/BagRecycleQueries/catalog.json'
    receipt = 'assets/reference/bag-recycle-catalog-current-source-manifest.json'
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    old = read(target)
    metadata = read(target + '.meta')
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(),
                 'scripts/refresh_current_home_creation_catalog.py'):
        read(name)
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in re.findall(
        r'new (Tb\w+)\(loader\("([^"]+)"\)', constructors.source('Tables'))}
    tables, provenance = {}, {}
    manifest = read_asset_manifest(source.manifest_bytes('DefaultPackage'))
    with Apk.current() as apk:
        for name in ('npc', 'npc_friendship_level', 'npc_gift', 'item_tag', 'map_world', 'map_region', 'gem', 'item', 'world_stage_tag_map_info'):
            entry, = [row for row in manifest if row['path'].lower().endswith('/' + name + '.g.bytes')]
            obj, = [pointer.deref() for path, pointer in apk.container(entry['bundle']) if path.lower() == entry['path'].lower()]
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            provenance[name] = dict(source=apk.provenance(obj), payload_sha256=sha(raw), object_sha256=sha(obj.get_raw_data()))
            if name != 'world_stage_tag_map_info':
                tables[name] = constructors.table(raw, mapping[name])
                provenance[name]['constructor'] = mapping[name]
            else:
                decoded = msgpack.unpackb(raw, raw=False, strict_map_key=False)
                assert isinstance(decoded, list) and len(decoded) == 1 and isinstance(decoded[0], dict)
                tables[name] = decoded[0]
    paths = []
    for name, body in constructors.sources.items():
        if not body:
            continue
        path = code / 'common-source/Common' / (name + '.cs')
        if not path.exists():
            path = code / 'common-source/Common.LubanGen' / (name + '.cs')
        paths.append(path)
    paths.extend(code / (name + '.cs') for name in (
        'common-source/MessagePack.Formatters.Common/WorldStageTagEntityInfoFormatter',
        'common-source/MessagePack.Formatters.Common/WorldStageTagMapInfoFormatter',
        'common-source/Common/GemPartInfoParser'))
    inputs.update(source.verify_code_files(paths))
    world_tags = []
    for tag, entities in tables['world_stage_tag_map_info'].items():
        assert entities is None or all(isinstance(row, list) and len(row) == 4 and all(type(v) == int for v in row) for row in entities)
        world_tags.append(dict(Tag=tag, Entities=None if entities is None else [
            dict(zip(('MapClassId', 'Region', 'LoEntityId', 'EntityClassId'), row)) for row in entities]))
    maps = [dict(ClassId=row['ClassId'], IsDefaultPublicMap=row['IsDefaultPublicMap'],
        Regions=[region['Region'] for region in tables['map_region'] if region['ClassId'] == row['ClassId']]) for row in tables['map_world']]
    assert not ({entity['MapClassId'] for row in world_tags for entity in row['Entities'] or []} - {row['ClassId'] for row in maps})
    items = {row['ClassId']: row for row in tables['item']}
    payload = dict(Npcs=[dict(Id=row['Id'], ExclusiveGiftIds=row['ExclusiveGiftIds']) for row in tables['npc']],
        FriendshipLevels=[dict(Id=row['Id'], Level=row['Level']) for row in tables['npc_friendship_level']],
        GiftIds=[row['ClassId'] for row in tables['npc_gift']], ItemTags=tables['item_tag'], WorldTags=world_tags,
        Maps=maps, Gems=[dict(ItemId=row['ClassId'], Rank=items[row['ClassId']]['LimitRank']) for row in tables['gem']])
    assert schema(json.loads(old)) == schema(payload), 'Recycling schema changed; import/runtime validation required'
    raw = (json.dumps(payload, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n').encode('utf8')
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    if raw != old:
        (ROOT / target).unlink()
        (ROOT / target).write_bytes(raw)
    inputs.pop(target)
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        configuration=provenance, format_changed=False,
        outputs=[dict(path=target, sha256=sha(raw), meta_sha256=sha(metadata))],
        operation='Replace the installed Bag recycling projection only, preserving its JSON schema and importer. Gem rank uses ItemInfo.LimitRank. Query implementation and transactions have separate provenance.')
    (ROOT / receipt).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Updated existing Bag recycling catalog; changed:', raw != old, flush=True)


if __name__ == '__main__':
    refresh()
