"""Recover current native item icons and the original delegate item/piece closure."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import re

from home_native_assets import install_staged_assets, verify_staged_asset_references, write_staged_assets
from home_native_prefab import register_script
from install_home_task_window_native import asset_header
from npc_travel_language import language
from official_source import ROOT
from official_tables import Constructors
from prepare_current_partner_native import identity, pointer
from prepare_home_task_window_native import HomeTaskWindowBinding
from prepare_partner_card_native import guid, sha
from prepare_partner_input_dialog import metadata

SCOPE = 'zjcs:home-delegate-task-items'
DEST = ROOT / 'unity/Assets/Official/Home/UI/TaskItems'
CATALOG = ROOT / 'unity/Assets/Game/Runtime/Offline/HomeTaskUI/OfflineHomeTaskItemAssets.cs'
PIECE = ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/ItemIconItemPiece.cs'
IMAGES = ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs'
RECEIPT = ROOT / 'assets/reference/home-delegate-task-item-assets-source-manifest.json'


def token(value):
    return hashlib.md5((SCOPE + ':' + value).encode()).hexdigest()


def port_piece(source):
    original = source / 'client-source/ItemIconItemPiece.cs'
    text = original.read_text('utf-8-sig').replace('using Common;\n', '')
    for old, new in (
        ('private ItemPieceMergeInfo mMergeInfo;', 'private int? mMergeCount;\n\tpublic IProfessionItemPieceIconServices Services { get; set; }'),
        ('Parsers.Instance.ItemPieceMergeInfoParser.Get(info.ClassId)', 'Services.PieceMergeCount(info.ClassId)'),
        ('Parsers.Instance.ItemPieceMergeInfoParser.Get(itemData.Id)', 'Services.PieceMergeCount(itemData.Id)'),
        ('mMergeInfo =', 'mMergeCount ='), ('mMergeInfo.PieceMergeCount', 'mMergeCount.Value'),
        ('MeManager.MainPlayer.CanMergeItemPiece', 'Services.CanMergeItemPiece'),
        ('PlayerItemDataWrap', 'IProfessionItemData'), ('ItemInfo info', 'IProfessionItemInfo info'),
        ('AwardSourceData sourceData', 'object sourceData')):
        if old not in text: raise ValueError('Review original piece icon: ' + old)
        text = text.replace(old, new)
    if any(name in text for name in ('Parsers.', 'MeManager.', 'ItemPieceMergeInfo')):
        raise ValueError('Unbound item-piece icon owner')
    text = ('// Original ItemIconItemPiece body; parser/player owners are explicit services.\n'
        'namespace Zjcs.Official.ProfessionUI\n{\n'
        'public interface IProfessionItemPieceIconServices\n{\n'
        '    int? PieceMergeCount(int itemId);\n    bool CanMergeItemPiece(int itemId);\n}\n'
        + text + '\n}\n')
    PIECE.write_text(text, 'utf8', newline='\n')
    metadata(PIECE)


class TaskItemBinding(HomeTaskWindowBinding):
    def register_scripts(self):
        super().register_scripts()
        for name in ('ItemIcon', 'ItemIconItemPiece', 'ItemIconAttachment', 'ItemIconConfig',
                     'ItemIconAttachmentConfig', 'ItemIconAttachmentCell', 'ItemIconAttachmentHint'):
            register_script(self, name, ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI' / (name + '.cs'))

    def original_asset(self, obj):
        if obj.type.name == 'Sprite':
            key, _ = self.recovery.fields(obj)['m_RenderDataKey']
            asset_guid = ''.join(format(key['data[' + str(i) + ']'], '08x')[::-1] for i in range(4))
            self.bind_dynamic_sprite(asset_guid)
            row = self.dynamic_sprites_by_guid[asset_guid]
            if row['original'] != identity(obj): raise ValueError('Original item configuration sprite identity differs')
            return row['pointer']
        result = super().original_asset(obj)
        if obj.type.name == 'MonoBehaviour' and self.recovery.fields(obj).get('m_Name') in ('ItemIconConfig', 'ItemIconAttachmentConfig'):
            old, key = result['guid'], token('config:' + identity(obj))
            if old != key:
                result['guid'] = key
                self.queue = [(path, key if asset_guid == old else asset_guid, data) for path, asset_guid, data in self.queue]
                self.script_guids.discard(old); self.script_guids.add(key)
                self.proof[identity(obj)]['guid'] = key
        return result

    def load(self, source_guid):
        obj = self.objects.get(source_guid)
        if source_guid not in self.redirects and obj is not None and obj.type.name == 'Mesh':
            try:
                self.native_path(source_guid, obj)
            except ValueError:
                # The export can omit an effect mesh even though the original
                # bundle has it. Serialize its actual fields, retaining packed
                # buffers; the shared serializer checks every field on readback.
                from bind_current_existing_mesh_payloads import self_contained
                from prepare_unity_map12_matching_meshes import native_mesh, MESH_TEMPLATE
                fields = self.recovery.fields(obj)
                self_contained(fields)
                raw = native_mesh(fields, preserve_compressed=True)
                key = token('mesh:' + identity(obj))
                target = Path('Meshes') / (key + '.asset')
                result = dict(fileID=4300000, guid=key, type=2)
                self.queue.append((target, key, raw))
                self.redirects[source_guid] = result
                self.script_guids.add(key)
                self.proof[identity(obj)] = dict(source=self.recovery.apk.provenance(obj), type='Mesh',
                    original_sha256=sha(obj.get_raw_data()), output=target.as_posix(), guid=key,
                    payload_sha256=sha(raw), verification='All original native fields reconstructed and compared, including packed and vertex/index buffers')
                for path in (ROOT / 'scripts/prepare_unity_map12_matching_meshes.py', MESH_TEMPLATE,
                    ROOT / 'scripts/prepare_unity_map12_matching_animation.py', ROOT / 'scripts/bind_current_existing_mesh_payloads.py'):
                    self.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
                return result
        return super().load(source_guid)


def build(work):
    from official_source import OfficialSource
    source = OfficialSource()
    if source.version != current_version(): raise ValueError('Review task item source')
    code = source.prepared_path / 'official-code'
    port_piece(code)
    metadata(CATALOG)
    binding = TaskItemBinding(work)
    proof_path = ROOT / 'assets/reference/home-delegate-task-data-source-manifest.json'
    proof = json.loads(proof_path.read_bytes())
    payload = ROOT / proof['output']['path']
    if proof['manifest'] != source.version or sha(payload.read_bytes()) != proof['output']['sha256']:
        raise ValueError('Verify the original delegate data before recovering items')
    delegates = json.loads(payload.read_bytes())
    if any(row['RewardRuleIdWithProbability'] for row in delegates['tasks']):
        raise ValueError('Bind newly applicable probability-only reward icon previews')
    wanted = {item for row in delegates['rewardRules'] for item in row['IdList']}
    wanted.update(int(item) for row in delegates['tasks'] for item in row['Reward'])
    wanted.update(int(item) for row in delegates['tasks'] if row['FinishCondition']['_type'] == 'HandInItemCondition'
        for item in row['FinishCondition']['Items'])
    constructors = Constructors(code)
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
        re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    tables, table_proofs = {}, {}
    for name in ('item', 'item_piece_merge', 'game_settings'):
        row, = [row for row in binding.manifest_assets if row['path'].casefold().endswith('/' + name + '.g.bytes')]
        objects = {path.casefold(): ptr for path, ptr in binding.recovery.apk.container(row['bundle'])}
        obj = objects[row['path'].casefold()].deref()
        raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
        tables[name] = constructors.table(raw, mapping[name])
        table_proofs[name] = dict(source=binding.recovery.apk.provenance(obj), payload_sha256=sha(raw),
            object_sha256=sha(obj.get_raw_data()), constructor=mapping[name])
    items = [row for row in tables['item'] if row['ClassId'] in wanted]
    if {row['ClassId'] for row in items} != wanted: raise ValueError('Missing original delegate item rows')
    allowed_types = {1, 105, 108, 300, 322, 324, 334, 410, 412, 433, 500}
    if any(not row['RawIcon'] or row['IconEffect'] or row['ItemType'] not in allowed_types for row in items):
        raise ValueError('Bind task item icon overrides/effects or special award filters')
    piece_ids = {row['ClassId'] for row in items if row['ItemType'] == 334}
    pieces = [row for row in tables['item_piece_merge'] if row['Id'] in piece_ids]
    if {row['Id'] for row in pieces} != piece_ids: raise ValueError('Missing original item-piece merge rules')
    manager_row, = [row for row in binding.manifest_assets if row['path'].endswith('/ItemIconManagerConfig.asset')]
    manager_obj, = [ptr.deref() for path, ptr in binding.recovery.apk.container(manager_row['bundle'])
        if path.casefold() == manager_row['path'].casefold()]
    manager = binding.recovery.fields(manager_obj)
    special = sorted({row['ItemType'] for row in items}.intersection(manager['TypeList']))
    if manager['IdList'] or manager['IdPrefabList'] or special != [334]:
        raise ValueError('Review expanded native delegate item prefab selection')

    def prefab(ref):
        obj = pointer(ref, manager_obj)
        bundle = binding.recovery.apk.provenance(obj)['bundle']
        path, = [path for path, ptr in binding.recovery.apk.container(bundle) if identity(ptr.deref()) == identity(obj)]
        row, = [row for row in binding.manifest_assets if row['path'].casefold() == path.casefold()]
        binding.bind_dynamic_prefab(row['guid'])
        return binding.dynamic_prefabs[row['guid']]['pointer']

    default_prefab = prefab(manager['DefPrefab'])
    piece_prefab = prefab(manager['PrefabList'][manager['TypeList'].index(334)])
    configs = {}
    attachments = {}
    for name in ('ItemIconConfig', 'ItemIconAttachmentConfig'):
        row, = [row for row in binding.manifest_assets if row['path'].endswith('/' + name + '.asset')]
        obj, = [ptr.deref() for path, ptr in binding.recovery.apk.container(row['bundle']) if path.casefold() == row['path'].casefold()]
        configs[name] = binding.original_asset(obj)
        if name == 'ItemIconAttachmentConfig':
            for entry in binding.recovery.fields(obj)['Templates']:
                if entry['Type'] not in (2, 7, 13): continue
                asset_guid = entry['GuidProxy']['mAssetGuid']
                binding.bind_dynamic_prefab(asset_guid)
                attachments[str(entry['Type'])] = asset_guid
    if set(attachments) != {'2', '7', '13'}: raise ValueError('Bind original got/probability/hint attachments')
    item_paths = {}
    for item in items:
        path = item['RawIcon']
        candidates = {value.casefold() for value in (path, path + '.png', 'Assets/Image/' + path, 'Assets/Image/' + path + '.png')}
        row, = [row for row in binding.manifest_assets if row['path'].casefold() in candidates or row.get('address', '').casefold() in candidates]
        binding.bind_dynamic_sprite(row['guid'])
        canonical = 'Assets/Image/' + path
        if row['guid'] in item_paths and item_paths[row['guid']] != canonical:
            raise ValueError('Bind multiple original item icon path aliases explicitly')
        item_paths[row['guid']] = canonical
    keys = {'item_' + str(row['ClassId']) + '_name' for row in items}
    keys.update(('ui_ItemIcon_Probability', 'ui_ItemIcon_centerHint_canMerge', 'ui_ItemIcon_centerHint_canGet', 'ui_ItemIcon_count_key'))
    texts, text_sources = language(keys, source)
    if keys - texts.keys(): raise ValueError('Missing original task item text: ' + repr(keys - texts.keys()))
    binding.inputs.update(text_sources)
    settings = tables['game_settings']
    if isinstance(settings, list): settings, = settings
    record = dict(manifest=source.version, items=items, pieceMerge=pieces, texts=texts,
        settings={key: settings[key] for key in ('PlayerExpItemId', 'IgnoreShowAwardId')},
        iconManager=dict(IdList=manager['IdList'], TypeList=manager['TypeList'], SelectedSpecialTypes=special))
    binding.queue.append((Path('task-item-data.json'), token('data'),
        (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode('utf8')))
    fields = asset_header(IMAGES, 'OfflineHomeTaskItemImages')
    fields['Entries'] = [dict(Path=item_paths.get(asset_guid, row['manifest_asset']['address'] or row['manifest_asset']['path']),
        AssetGuid=asset_guid, Asset=row['pointer']) for asset_guid, row in sorted(binding.dynamic_sprites_by_guid.items())]
    fields['Entries'] += [dict(Path=row['asset']['address'] or row['asset']['path'], AssetGuid=asset_guid, Asset=row['pointer'])
        for asset_guid, row in sorted(binding.dynamic_prefabs.items())]
    catalog = asset_header(CATALOG, 'OfflineHomeTaskItemAssets')
    catalog.update(Data=dict(fileID=4900000, guid=token('data'), type=3),
        Images=dict(fileID=11400000, guid=token('images'), type=2), DefaultPrefab=default_prefab, PiecePrefab=piece_prefab,
        IconConfig=configs['ItemIconConfig'], AttachmentConfig=configs['ItemIconAttachmentConfig'])
    binding.queue += [(Path('Resources/Home/OfflineHomeTaskItemImages.asset'), token('images'), {11400000: dict(MonoBehaviour=fields)}),
        (Path('Resources/Home/OfflineHomeTaskItemAssets.asset'), token('catalog'), {11400000: dict(MonoBehaviour=catalog)})]
    for name, path in (('OfflineHomeTaskItemAssets', CATALOG), ('OfflineProfessionImageCatalog', IMAGES)):
        binding.script_sources[name] = dict(path=path.relative_to(ROOT).as_posix(),
            pointer=dict(fileID=11500000, guid=guid(Path(str(path) + '.meta')), type=3),
            sha256=sha(path.read_bytes()), meta_sha256=sha(Path(str(path) + '.meta').read_bytes()))
        binding.script_guids.add(binding.script_sources[name]['pointer']['guid'])
    binding.script_guids.update((token('data'), token('images'), token('catalog')))
    index = 0
    while index < len(binding.queue):
        value = binding.queue[index][2]
        if isinstance(value, dict):
            resolved = binding.replace(value)
            value.clear(); value.update(resolved)
        index += 1
    consumed = [code / 'client-source' / name for name in ('ItemIconItemPiece.cs', 'ItemIconManager.cs', 'TaskDataUtils.cs', 'AwardUtils.cs', 'ItemIconAttachmentType.cs')]
    consumed += [code / 'common-source/Common' / name for name in
        ('ItemInfo.cs', 'ItemPartInfo.cs', 'ItemPieceMergeInfo.cs', 'Player.cs', 'PlayerTaskDataUtils.cs')]
    consumed.append(code / 'common-source/RewardPreviewItemComparer.cs')
    for name, text in constructors.sources.items():
        path = code / 'common-source/Common' / (name + '.cs')
        if not path.is_file() or name in ('Pos2d', 'Vector2', 'Vector3'): path = code / 'common-source/Common.LubanGen' / (name + '.cs')
        if path.read_text('utf-8-sig') != text: raise ValueError('Record consumed original constructor: ' + name)
        consumed.append(path)
    binding.inputs.update(source.verify_code_files(consumed))
    for path in (Path(__file__), proof_path, payload, CATALOG, Path(str(CATALOG) + '.meta'), IMAGES,
        ROOT / 'scripts/official_tables.py', ROOT / 'scripts/home_native_assets.py', ROOT / 'scripts/prepare_home_task_window_native.py'):
        binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    outputs = write_staged_assets(binding.queue, work / 'assets')
    closure = verify_staged_asset_references(work / 'assets', outputs, binding.script_sources)
    previous = json.loads(RECEIPT.read_bytes()).get('outputs', {}) if RECEIPT.exists() else {}
    installed = install_staged_assets(work, work / 'assets', outputs, DEST, 'home-delegate-task-items', previous_outputs=previous)
    runtime = [CATALOG, PIECE]
    for path in runtime: metadata(path)
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=binding.inputs,
        tables=table_proofs, outputs=installed, script_bindings=binding.script_sources, sprites=binding.dynamic_sprites_by_guid,
        objects=binding.proof, reference_closure=closure,
        icon_manager=dict(source=binding.recovery.apk.provenance(manager_obj), fields=manager, sha256=sha(manager_obj.get_raw_data())),
        attachments=attachments, audio=binding.audio_proof,
        runtime_outputs={value.relative_to(ROOT).as_posix(): sha(value.read_bytes()) for path in runtime for value in (path, Path(str(path) + '.meta'))},
        scope='Current original delegate material/reward item rows, source sprites, default/piece native prefab selection, quality/attachment config and item-piece presentation. No reward generation, inventory merge, task submission or production entrance is synthesized.')
    RECEIPT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('HOME_DELEGATE_TASK_ITEM_ASSETS_INSTALLED', dict(items=len(items), pieces=len(pieces), sprites=len(binding.dynamic_sprites_by_guid)), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    build(args.work.resolve())
