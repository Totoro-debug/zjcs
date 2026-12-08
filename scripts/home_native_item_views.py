"""Shared original item icon manager, image, attachment and color resources."""
import hashlib
import json
import re
from pathlib import Path
from home_native_prefab import register_script
from official_source import ROOT
from official_manifest import read_asset_manifest
from official_tables import Constructors
from prepare_current_partner_native import pointer
from prepare_treasure_suit_native import asset_header
from prepare_pet_item_detail_native import enum_names


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def item_resources(binding, required, keys, *, scope, attachment_names, label='merge', images_name='MergeImages.asset', extra_images=()):
    source = binding.recovery.apk.source
    home_path = ROOT / 'unity/Assets/Official/Home/home-rules-current.json'
    receipt = ROOT / 'assets/reference/home-rules-current-source-manifest.json'
    proof = json.loads(receipt.read_bytes())
    if proof['manifest'] != source.version or proof['installed_outputs'].get(home_path.relative_to(ROOT).as_posix()) != sha(home_path):
        raise ValueError('Original shared item definitions differ')
    for path in (home_path, receipt):
        binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    items = []
    for row in json.loads(home_path.read_bytes())['tables']['item']:
        if row['ClassId'] not in required:
            continue
        item = {key: row[key] for key in ('ClassId', 'ItemType', 'Quality', 'Rank', 'RawIcon', 'IconEffect', 'CanOverlap')}
        item['NameKey'] = 'item_' + str(row['ClassId']) + '_name'
        keys.add(item['NameKey'])
        items.append(item)
    if {row['ClassId'] for row in items} != required:
        raise ValueError('Original merge product/material item closure is incomplete')
    piece_type = next(value for value, name in enum_names(source.prepared_path /
        'official-code/common-source/Common/ItemType.cs').items() if name == 'TreasurePiece')
    if any(row['ItemType'] == piece_type for row in items):
        raise ValueError('Bind the original treasure-piece-to-treasure name mapping before extending the merge item view')
    apk = binding.recovery.apk
    records = read_asset_manifest(source.manifest_bytes('DefaultPackage', apk.archive))
    manager_row, = [row for row in records if row['path'].endswith('/ItemIconManagerConfig.asset')]
    manager_object = apk.asset(manager_row['bundle'], manager_row['path'])
    manager = binding.recovery.fields(manager_object)
    required_types = {row['ItemType'] for row in items}
    def prefab(value):
        return binding.original_asset(pointer(value, manager_object))
    default = prefab(manager['DefPrefab'])
    overrides = [dict(Id=id, Prefab=prefab(value) if id in required else dict(fileID=0))
                 for id, value in zip(manager['IdList'], manager['IdPrefabList'])]
    types = [dict(Id=id, Prefab=prefab(value) if id in required_types else dict(fileID=0))
             for id, value in zip(manager['TypeList'], manager['PrefabList'])]
    icon_row, = [row for row in records if row['path'].endswith('/ItemIconConfig.asset')]
    icon_object = apk.asset(icon_row['bundle'], icon_row['path'])
    icon_fields = asset_header(ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/ItemIconConfig.cs', 'Original ' + label + ' icon configuration')
    icon_fields['QualityBgImages'] = [binding.original_asset(pointer(value, icon_object)) if value['m_PathID'] else dict(fileID=0)
                                    for value in binding.recovery.fields(icon_object)['QualityBgImages']]
    config_guid = hashlib.md5((scope + ':icon-config').encode()).hexdigest()
    binding.queue.append((Path('ItemIconConfig.asset'), config_guid, {11400000: dict(MonoBehaviour=icon_fields)}))
    images = []
    for address in sorted({'Assets/Image/' + row['RawIcon'] for row in items if row['RawIcon']}
                          | {'Assets/Image/' + address for address in extra_images if address}):
        matches = [row for row in records if row.get('address', '').casefold() == address.casefold()]
        if not matches:
            matches = [row for row in records if row['path'].removesuffix('.png').casefold() == address.removesuffix('.png').casefold()]
        row, = matches
        sprite, = [reference.deref() for name, reference in apk.container(row['bundle'])
                   if name.casefold() == row['path'].casefold() and reference.deref().type.name == 'Sprite']
        images.append(dict(Path=address, AssetGuid=row['guid'], Asset=binding.original_asset(sprite)))
    attachment_row, = [row for row in records if row['path'].endswith('/ItemIconAttachmentConfig.asset')]
    attachment_object = apk.asset(attachment_row['bundle'], attachment_row['path'])
    attachment_source = binding.recovery.fields(attachment_object)
    attachment_types = tuple(value for value, name in enum_names(source.prepared_path /
        'official-code/client-source/ItemIconAttachmentType.cs').items() if name in attachment_names)
    if len(attachment_types) != len(attachment_names):
        raise ValueError('Resolve all original merge and common ItemIcon attachment branches')
    templates = []
    for kind in attachment_types:
        template, = [row for row in attachment_source['Templates'] if row['Type'] == kind]
        row, = [row for row in records if row['guid'] == template['GuidProxy']['mAssetGuid']]
        obj = apk.asset(row['bundle'], row['path'])
        images.append(dict(Path=row['path'], AssetGuid=row['guid'], Asset=binding.original_asset(obj)))
        templates.append(template)
    attachment_script = ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/ItemIconAttachmentConfig.cs'
    attachment_fields = asset_header(attachment_script, 'Original ' + label + ' icon attachments')
    attachment_fields['Templates'] = templates
    attachment_guid = hashlib.md5((scope + ':attachment-config').encode()).hexdigest()
    binding.queue.append((Path('ItemIconAttachmentConfig.asset'), attachment_guid, {11400000: dict(MonoBehaviour=attachment_fields)}))
    register_script(binding, 'ItemIconAttachmentConfig', attachment_script)
    image_script = ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs'
    image_fields = asset_header(image_script, 'Original ' + label + ' product and material images')
    image_fields['Entries'] = images
    image_guid = hashlib.md5((scope + ':images').encode()).hexdigest()
    binding.queue.append((Path(images_name), image_guid, {11400000: dict(MonoBehaviour=image_fields)}))
    code = source.prepared_path / 'official-code'
    constructors = Constructors(code)
    kind, = [kind for kind, name in re.findall(r'new (Tb\w+)\(loader\("([^\"]+)"\)\)', constructors.source('Tables'))
             if name.rsplit('/', 1)[-1] == 'game_settings']
    settings_object = apk.asset('defaultpackage_assets_config_luban.bundle', '/game_settings.g.bytes')
    settings_raw = settings_object.read().m_Script.encode('utf8', 'surrogateescape')
    settings = constructors.table(settings_raw, kind)
    color_row, = [row for row in records if row['path'].endswith('/GlobalColors.asset')]
    color_object = apk.asset(color_row['bundle'], color_row['path'])
    colors = binding.recovery.fields(color_object)['TextColorConfig']['TextColorLists']
    theme = next(value for value, name in enum_names(code / 'common-source/ThemeColorType.cs').items() if name == 'Light')
    red = next(value for value, name in enum_names(code / 'common-source/ColorType.cs').items() if name == 'Red')
    original_code = [code / 'common-source/ThemeColorType.cs', code / 'common-source/ColorType.cs',
                     code / 'client-source/ItemIcon.cs', code / 'client-source/ItemIconAttachmentType.cs',
                     code / 'common-source/Common/LanguageUtils.cs', code / 'common-source/Common/FunctionType.cs']
    for name, text in constructors.sources.items():
        if text:
            path = constructors.source_root / (name + '.cs')
            if not path.is_file():
                path = constructors.source_root.parent / 'Common.LubanGen' / (name + '.cs')
            original_code.append(path)
    binding.inputs.update(source.verify_code_files(original_code))
    for path in (ROOT / 'scripts/official_tables.py', ROOT / 'scripts/prepare_pet_item_detail_native.py'):
        binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    color, = [row for row in colors if row['ThemeColorType'] == theme]
    light_red = color['TextColors'][color['TypeList'].index(red)]['Color']
    register_script(binding, 'Zjcs.Offline.ProfessionUI.OfflineProfessionImageCatalog', image_script)
    proof = dict(items=sorted(required), item_types=sorted(required_types), manager_source=apk.provenance(manager_object),
                 attachment_source=apk.provenance(attachment_object), attachment_types=list(attachment_types),
                 attachment_sha256=hashlib.sha256(attachment_object.get_raw_data()).hexdigest(),
                 manager_sha256=hashlib.sha256(manager_object.get_raw_data()).hexdigest(),
                 settings_source=apk.provenance(settings_object), settings_sha256=hashlib.sha256(settings_raw).hexdigest(),
                 colors_source=apk.provenance(color_object), colors_sha256=hashlib.sha256(color_object.get_raw_data()).hexdigest())
    return dict(items=items, default=default, types=types, overrides=overrides, config_guid=config_guid,
        attachment_guid=attachment_guid, image_guid=image_guid, light_red=light_red, settings=settings,
        home_path=home_path, image_script=image_script), proof
