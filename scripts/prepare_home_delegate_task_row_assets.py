"""Recover current original delegate publishers, target icons and map backgrounds."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from home_native_assets import install_staged_assets, verify_staged_asset_references, write_staged_assets
from install_home_task_window_native import asset_header
from official_source import ROOT
from official_tables import Constructors
from prepare_home_task_window_native import HomeTaskWindowBinding
from prepare_partner_input_dialog import metadata
from prepare_partner_card_native import sha

SCOPE = 'zjcs:home-delegate-task-row-assets'
DEST = ROOT / 'unity/Assets/Official/Home/UI/DelegateTaskRows'
CATALOG = ROOT / 'unity/Assets/Game/Runtime/Offline/HomeTaskUI/OfflineHomeDelegateTaskRowAssets.cs'
IMAGES = ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs'
RECEIPT = ROOT / 'assets/reference/home-delegate-task-row-assets-source-manifest.json'


def token(value):
    return hashlib.md5((SCOPE + ':' + value).encode()).hexdigest()


def build(work):
    binding = HomeTaskWindowBinding(work)
    source = binding.recovery.apk.source
    code = source.prepared_path / 'official-code'
    receipt_path = ROOT / 'assets/reference/home-delegate-task-data-source-manifest.json'
    definitions = json.loads(receipt_path.read_text('utf8'))
    payload = ROOT / definitions['output']['path']
    if definitions['manifest'] != source.version or sha(payload.read_bytes()) != definitions['output']['sha256']:
        raise ValueError('Verify the current original delegate definitions before recovering row images')
    data = json.loads(payload.read_text('utf8'))
    npc_ids = {int(key) for row in data['tasks'] for key in row['NpcFriendshipReward'] if int(key) > 0}
    monster_ids = {identity for row in data['tasks'] if row['FinishCondition']['_type'] == 'GameMonsterDestroyCondition'
        for identity in row['FinishCondition']['MonsterIds']}
    constructors = Constructors(code)
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
        re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    tables, table_proofs = {}, {}
    selected = {}
    for name in ('npc', 'monster', 'map_ui_display'):
        row, = [row for row in binding.manifest_assets if row['path'].casefold().endswith('/' + name + '.g.bytes')]
        selected[name] = row
    for bundle in sorted({row['bundle'] for row in selected.values()}):
        objects = {path.casefold(): pointer for path, pointer in binding.recovery.apk.container(bundle)}
        for name, row in selected.items():
            if row['bundle'] != bundle: continue
            obj = objects[row['path'].casefold()].deref()
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            tables[name] = constructors.table(raw, mapping[name])
            table_proofs[name] = dict(source=binding.recovery.apk.provenance(obj), payload_sha256=sha(raw),
                object_sha256=sha(obj.get_raw_data()), constructor=mapping[name])
    if tables.keys() != {'npc', 'monster', 'map_ui_display'}:
        raise ValueError('Bind all original delegate row presentation tables: ' + repr(tables.keys()))
    npcs = [{key: row[key] for key in ('Id', 'NpcRoleType', 'FigureImage')} for row in tables['npc'] if row['Id'] in npc_ids]
    monsters = [{key: row[key] for key in ('Id', 'IconId')} for row in tables['monster'] if row['Id'] in monster_ids]
    if {row['Id'] for row in npcs} != npc_ids or {row['Id'] for row in monsters} != monster_ids:
        raise ValueError('Every original publisher and target monster requires its actual presentation row')
    locations = {row['MonsterId']: row['Maps'] for row in data['monsterAreas']}
    for row in monsters:
        row.update(IconPath='ItemIcon/GameHeadIcon/Monster/G_' + str(row['IconId']), Maps=locations.get(row['Id'], []))
    maps = [row for row in tables['map_ui_display'] if row['AreaTag'] == 'IgnoreKey']
    if len({row['MapClassId'] for row in maps}) != len(maps):
        raise ValueError('Original IgnoreKey map backgrounds must have one owner')
    paths = {row['FigureImage'] for row in npcs} | {row['IconPath'] for row in monsters} | {row['MapBgPath'] for row in maps}
    sprite_guids = {}
    for path in sorted(paths):
        if not path: raise ValueError('Original delegate row sprite path is empty')
        candidates = {value.casefold() for value in (path, path + '.png', 'Assets/Image/' + path, 'Assets/Image/' + path + '.png')}
        matches = [row for row in binding.manifest_assets if row['path'].casefold() in candidates or row.get('address', '').casefold() in candidates]
        if len(matches) != 1: raise ValueError('Resolve the actual original row sprite: ' + repr((path, matches)))
        asset, = matches
        binding.bind_dynamic_sprite(asset['guid'])
        sprite_guids[path] = asset['guid']
    consumed = [code / 'client-source' / name for name in ('TaskListLiteItemForDelegateTask.cs', 'TaskJumpableUtils.cs')]
    consumed += [code / 'common-source/Common' / name for name in
        ('NpcInfo.cs', 'NpcRoleType.cs', 'MonsterInfo.cs', 'MapUIDisplayInfo.cs', 'MapUIDisplayInfoParser.cs',
         'LanguageUtils.cs', 'Player.cs', 'MapRegionEntityInfoManager.cs')]
    for name, text in constructors.sources.items():
        path = code / 'common-source/Common' / (name + '.cs')
        if not path.is_file() or name in ('Pos2d', 'Vector2', 'Vector3'):
            path = code / 'common-source/Common.LubanGen' / (name + '.cs')
        if path.read_text('utf-8-sig') != text: raise ValueError('Record the consumed constructor: ' + name)
        consumed.append(path)
    binding.inputs.update(source.verify_code_files(consumed))
    metadata(CATALOG)
    record = dict(manifest=source.version, npcs=npcs, monsters=monsters, maps=maps, spriteGuids=sprite_guids)
    binding.queue.append((Path('delegate-task-row-data.json'), token('data'),
        (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode('utf8')))
    image_fields = asset_header(IMAGES, 'OfflineHomeDelegateTaskRowImages')
    image_fields['Entries'] = [dict(Path=row['manifest_asset']['address'] or row['manifest_asset']['path'],
        AssetGuid=identity, Asset=row['pointer']) for identity, row in sorted(binding.dynamic_sprites_by_guid.items())]
    catalog_fields = asset_header(CATALOG, 'OfflineHomeDelegateTaskRowAssets')
    catalog_fields.update(Data=dict(fileID=4900000, guid=token('data'), type=3),
        Images=dict(fileID=11400000, guid=token('images'), type=2))
    binding.queue += [(Path('Resources/Home/OfflineHomeDelegateTaskRowImages.asset'), token('images'),
        {11400000: dict(MonoBehaviour=image_fields)}),
        (Path('Resources/Home/OfflineHomeDelegateTaskRowAssets.asset'), token('catalog'),
        {11400000: dict(MonoBehaviour=catalog_fields)})]
    for name, path in (('OfflineHomeDelegateTaskRowAssets', CATALOG), ('OfflineProfessionImageCatalog', IMAGES)):
        from prepare_partner_card_native import guid
        binding.script_sources[name] = dict(path=path.relative_to(ROOT).as_posix(),
            pointer=dict(fileID=11500000, guid=guid(Path(str(path) + '.meta')), type=3),
            sha256=sha(path.read_bytes()), meta_sha256=sha(Path(str(path) + '.meta').read_bytes()))
        binding.script_guids.add(binding.script_sources[name]['pointer']['guid'])
    binding.script_guids.update((token('data'), token('images'), token('catalog')))
    folder = work / 'assets'
    index = 0
    while index < len(binding.queue):
        _, _, value = binding.queue[index]
        if isinstance(value, dict):
            converted = binding.replace(value)
            value.clear(); value.update(converted)
        index += 1
    outputs = write_staged_assets(binding.queue, folder)
    closure = verify_staged_asset_references(folder, outputs, binding.script_sources)
    previous = json.loads(RECEIPT.read_text('utf8')).get('outputs', {}) if RECEIPT.exists() else {}
    installed = install_staged_assets(work, folder, outputs, DEST, 'home-delegate-task-row-assets', previous_outputs=previous)
    for path in (Path(__file__), receipt_path, payload, CATALOG, Path(str(CATALOG) + '.meta'), IMAGES,
        code / 'global-metadata.dat', ROOT / 'scripts/official_tables.py',
        ROOT / 'scripts/home_native_assets.py', ROOT / 'scripts/prepare_home_task_window_native.py'):
        binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, tables=table_proofs,
        inputs=binding.inputs, outputs=installed, script_bindings=binding.script_sources, sprites=binding.dynamic_sprites_by_guid,
        objects=binding.proof, reference_closure=closure,
        runtime_outputs={path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in (CATALOG, Path(str(CATALOG) + '.meta'))},
        scope='Original delegate row publisher figures, star-god role, target monster icons and IgnoreKey map backgrounds. '
              'First public active monster map follows descending map IDs and actual area-to-region availability. '
              'No acquisition, map unlock, reward generation, submission or navigation is synthesized.')
    RECEIPT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('HOME_DELEGATE_TASK_ROW_ASSETS_INSTALLED', dict(npcs=len(npcs), monsters=len(monsters), maps=len(maps), sprites=len(sprite_guids)), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    build(args.work.resolve())
