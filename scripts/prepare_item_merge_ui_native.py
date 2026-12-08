"""Bind original merge UI prefabs and their complete native resource dependencies."""
import argparse
import hashlib
import json
import re
import uuid
from pathlib import Path

from home_native_assets import install_staged_assets, write_staged_assets, verify_staged_asset_references, namespace_staged_asset_guids
from home_native_prefab import bind_prefab, register_script
from npc_travel_language import language
from native_spine_assets import guid
from official_source import OfficialSource, ROOT
from prepare_current_partner_native import PartnerNativeRecovery, documents, identity, pointer
from official_manifest import read_asset_manifest
from official_tables import Constructors
from prepare_treasure_suit_native import asset_header
from prepare_pet_item_detail_native import enum_names
from prepare_item_merge_ui_controls import NAMES, prepare as prepare_controls
from prepare_treasure_detail_native import DetailBinding, detail_component

BUNDLE = 'defaultpackage_assets_prefabs_ui_bagualupanel.bundle'
SCOPE = 'zjcs:item-merge-ui-native'
DEST = ROOT / 'unity/Assets/Game/Resources/ItemMerge/Native'
RECEIPT = ROOT / 'assets/reference/item-merge-ui-native-source-manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class MergeBinding(DetailBinding):
    scope = SCOPE

    def register_scripts(self):
        super().register_scripts()
        runtime = ROOT / 'unity/Assets/Game/Runtime/Official'
        for name in NAMES:
            register_script(self, name, runtime / 'ItemMergeUI' / (name + '.cs'))
        for name, relative in {
            'SetCountSlider': 'HomeCountControlsUI/SetCountSlider.cs',
            'LongTouch': 'HomeCountControlsUI/LongTouch.cs',
            'ItemListTypeMultiText': 'ItemFilterListUI/ItemListTypeMultiText.cs',
            'SlicedFilledImage': 'WorldUI/SlicedFilledImage.cs',
            'ItemIconEmpty': 'NpcAdventureUI/ItemIconEmpty.cs',
            'UnityEngine.UI.Ext.TabGroup': 'WorldUI/WorldTabGroup.cs',
            'UnityEngine.UI.Ext.TabItem': 'WorldUI/WorldTabItem.cs',
            'UnityEngine.UI.Ext.TabAnimatorTransition': 'WorldUI/WorldTabAnimatorTransition.cs',
            'UnityEngine.UI.LoopVerticalScrollRectMulti': 'WorldUI/LoopScroll/LoopVerticalScrollRectMulti.cs',
        }.items():
            register_script(self, name, runtime / relative)

    def original_asset(self, obj):
        if obj.type.name == 'GameObject' and not any(identity(value) == identity(obj) for value in self.objects.values()):
            bundle = self.recovery.apk.provenance(obj)['bundle']
            paths = {name for name, reference in self.recovery.apk.container(bundle)
                     if reference.deref().type.name == 'GameObject' and identity(reference.deref()) == identity(obj)}
            if len(paths) != 1:
                raise ValueError('Resolve the exact original merge prefab address: ' + identity(obj))
            original, = paths
            path = self.native / original.removeprefix('Assets/')
            token = guid(Path(str(path) + '.meta'))
            self.objects[token] = obj
            return self.load(token)
        return super().original_asset(obj)

    def load(self, source_guid):
        if source_guid in self.redirects:
            return self.redirects[source_guid]
        obj = self.objects.get(source_guid)
        if obj is None or obj.type.name != 'GameObject':
            return super().load(source_guid)
        path = self.native_path(source_guid, obj)
        relative = path.relative_to(self.native).as_posix()
        native = documents(path.read_text('utf8'))
        root, = [key for key, value in native.items() if 'GameObject' in value and
                 (native[value['GameObject']['m_Component'][0]['component']['fileID']].get('Transform') or
                  native[value['GameObject']['m_Component'][0]['component']['fileID']].get('RectTransform'))['m_Father']['fileID'] == 0]
        token = hashlib.md5((self.scope + ':prefab:' + identity(obj)).encode()).hexdigest()
        result = dict(fileID=root, guid=token, type=3)
        self.redirects[source_guid] = result
        self.script_guids.add(token)
        name = 'MergePrefab_' + hashlib.sha256(identity(obj).encode()).hexdigest()[:16]
        bundle = self.recovery.apk.provenance(obj)['bundle']
        _, _, actual, selection = bind_prefab(self, bundle, relative, name, self.scope,
            source_root=obj, native_root_id=root, prepare_component=detail_component,
            external_asset_types=('Sprite', 'AnimationClip', 'GameObject', 'RectTransform'))
        if actual != result:
            raise ValueError('Original merge dependency identity changed')
        self.prefab_selections[identity(obj)] = dict(path=relative, output=name + '.prefab', pointer=result, selection=selection)
        return result


def view_assets(binding, prefabs, keys):
    source = binding.recovery.apk.source
    rules_path = ROOT / 'unity/Assets/Game/Resources/ItemMerge/item-merge-rules.json'
    rules_receipt = ROOT / 'assets/reference/item-merge-rules-source-manifest.json'
    home_path = ROOT / 'unity/Assets/Official/Home/home-rules-current.json'
    home_receipt = ROOT / 'assets/reference/home-rules-current-source-manifest.json'
    for payload, receipt in ((rules_path, rules_receipt), (home_path, home_receipt)):
        proof = json.loads(receipt.read_bytes())
        outputs = proof['outputs'] if receipt == rules_receipt else proof['installed_outputs']
        if proof['manifest'] != source.version or outputs.get(payload.relative_to(ROOT).as_posix()) != sha(payload):
            raise ValueError('Original merge view input differs: ' + str(payload))
        for path in (payload, receipt):
            binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    recipes = json.loads(rules_path.read_bytes())['Recipes']
    required = {row['ProductId'] for row in recipes}
    required.update(row['Material' + str(index)] for row in recipes for index in range(1, 6)
                    if row['Material' + str(index)] > 0 and row['Count' + str(index)] > 0)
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
    icon_fields = asset_header(ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/ItemIconConfig.cs', 'Original merge icon configuration')
    icon_fields['QualityBgImages'] = [binding.original_asset(pointer(value, icon_object)) if value['m_PathID'] else dict(fileID=0)
                                    for value in binding.recovery.fields(icon_object)['QualityBgImages']]
    config_guid = hashlib.md5((SCOPE + ':icon-config').encode()).hexdigest()
    binding.queue.append((Path('ItemIconConfig.asset'), config_guid, {11400000: dict(MonoBehaviour=icon_fields)}))
    images = []
    for address in sorted({'Assets/Image/' + row['RawIcon'] for row in items if row['RawIcon']}):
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
    attachment_names = {'GotTip', 'RedDotTip', 'Limit', 'HintTip'}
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
    attachment_fields = asset_header(attachment_script, 'Original merge icon attachments')
    attachment_fields['Templates'] = templates
    attachment_guid = hashlib.md5((SCOPE + ':attachment-config').encode()).hexdigest()
    binding.queue.append((Path('ItemIconAttachmentConfig.asset'), attachment_guid, {11400000: dict(MonoBehaviour=attachment_fields)}))
    register_script(binding, 'ItemIconAttachmentConfig', attachment_script)
    image_script = ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs'
    image_fields = asset_header(image_script, 'Original merge product and material images')
    image_fields['Entries'] = images
    image_guid = hashlib.md5((SCOPE + ':images').encode()).hexdigest()
    binding.queue.append((Path('MergeImages.asset'), image_guid, {11400000: dict(MonoBehaviour=image_fields)}))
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
    function = next(value for value, name in enum_names(code / 'common-source/Common/FunctionType.cs').items() if name == 'ItemMerge')
    view = dict(Manifest=source.version, Items=items, ShowCanMergeRedDotItemTypes=settings['ShowCanMergeRedDotItemTypes'],
                PlayerExpItemId=settings['PlayerExpItemId'], MoneyId=settings['MoneyId'], FunctionType=function)
    keys.update(('function_limit_level', 'function_limit_mapUnlock'))
    keys.update('Mainland_' + str(row['Condition']['MapClassId'])
                for row in json.loads(home_path.read_bytes())['tables']['function_limit']
                if row['Type'] == function and row['Key0'] in required and row['Condition']['_type'] == 'MapUnlockCondition')
    data_guid = hashlib.md5((SCOPE + ':view-data').encode()).hexdigest()
    asset_script = ROOT / 'unity/Assets/Game/Runtime/Offline/ItemMergeUI/OfflineItemMergeAssets.cs'
    fields = asset_header(asset_script, 'OfflineItemMergeAssets')
    fields.update(Panel=prefabs['MergePanel']['pointer'], TargetDialog=prefabs['ComposeTargetDialog']['pointer'],
                  DefaultIconPrefab=default, ItemTypes=types, ItemOverrides=overrides,
                  IconConfig=dict(fileID=11400000, guid=config_guid, type=2), LightRed=light_red,
                  AttachmentConfig=dict(fileID=11400000, guid=attachment_guid, type=2),
                  Images=dict(fileID=11400000, guid=image_guid, type=2),
                  Configuration=dict(fileID=4900000, guid=data_guid, type=3))
    binding.queue.append((Path('OfflineItemMergeAssets.asset'), hashlib.md5((SCOPE + ':assets').encode()).hexdigest(),
                          {11400000: dict(MonoBehaviour=fields)}))
    for path in (asset_script, Path(str(asset_script) + '.meta')):
        binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    register_script(binding, 'Zjcs.Offline.ItemMergeUI.OfflineItemMergeAssets', asset_script)
    register_script(binding, 'Zjcs.Offline.ProfessionUI.OfflineProfessionImageCatalog', image_script)
    proof = dict(items=sorted(required), item_types=sorted(required_types), manager_source=apk.provenance(manager_object),
                 attachment_source=apk.provenance(attachment_object), attachment_types=list(attachment_types),
                 attachment_sha256=hashlib.sha256(attachment_object.get_raw_data()).hexdigest(),
                 manager_sha256=hashlib.sha256(manager_object.get_raw_data()).hexdigest(),
                 settings_source=apk.provenance(settings_object), settings_sha256=hashlib.sha256(settings_raw).hexdigest(),
                 colors_source=apk.provenance(color_object), colors_sha256=hashlib.sha256(color_object.get_raw_data()).hexdigest())
    return view, data_guid, proof


def prepare(work, install=False):
    prepare_controls(True)
    source = OfficialSource()
    cache = source.prepared_path / 'home-furnace-ui-native'
    recovered = json.loads((ROOT / 'assets/reference/home-furnace-ui-recovery-source-manifest.json').read_bytes())
    proof = recovered['component_cache']
    export_receipt = cache / 'native-export-source-manifest.json'
    if recovered['manifest'] != source.version or ROOT / proof['path'] != export_receipt or sha(export_receipt) != proof['sha256']:
        raise ValueError('Use the previously verified original furnace export')
    recovery = PartnerNativeRecovery(native_cache=cache, export_name='native-export', bundle=BUNDLE)
    try:
        binding = MergeBinding(work, recovery=recovery, guid_prefix=SCOPE + ':')
        prefabs = {}
        for name in ('MergePanel', 'ComposeTargetDialog'):
            _, staged, pointer, selection = bind_prefab(binding, BUNDLE, 'Prefabs/UI/BagualuPanel/' + name + '.prefab',
                name, SCOPE, prepare_component=detail_component,
                external_asset_types=('Sprite', 'AnimationClip', 'GameObject', 'RectTransform'))
            prefabs[name] = dict(pointer=pointer, selection=selection)
        keys = set()
        view, data_guid, view_source = view_assets(binding, prefabs, keys)
        def collect(value):
            if isinstance(value, dict):
                for key, child in value.items():
                    if key == 'myKey' and isinstance(child, str) and child:
                        keys.add(child)
                    collect(child)
            elif isinstance(value, list):
                for child in value:
                    collect(child)
        for _, _, value in binding.queue:
            collect(value)
        # Group headings are assigned by GetTitleKey at runtime rather than
        # serialized as language keys on the recycled title template.
        type_names = {int(value): name for name, value in re.findall(r'^\s*(\w+)\s*=\s*(-?\d+)',
            (source.prepared_path / 'official-code/common-source/Common/ItemType.cs').read_text('utf-8-sig'), re.M)}
        for script in prefabs['ComposeTargetDialog']['selection']['scripts']:
            fields = recovery.fields(binding.original(script['original']))
            types = fields.get('SupportItemTypes', []) if script['type'] == 'ComposeTargetDialog' else (
                fields.get('myTypes', []) if script['type'] == 'ItemTypesToggle' else [])
            keys.update('ui_compose_target_panel_title_' + type_names[value] for value in types)
        keys.update(('EquipPanel.MergeMoneyNotEnough', 'EquipPanel.CannotMerge', 'MergePanel.AwardTitle',
                     'ui_ItemIcon_centerHint_canGet', 'ui_ItemIcon_centerHint_canMerge'))
        texts, proofs = language(keys, source)
        binding.inputs.update(proofs)
        missing = keys - texts.keys()
        literals = {key for key in missing if re.fullmatch(r'[+-]\d*|\{0\}|\{0\}/\{1\}', key)}
        if missing - literals:
            raise ValueError('Resolve original merge labels: ' + repr(missing - literals))
        texts.update({key: key for key in literals})
        def replacement_keys(value):
            return {key for key in re.findall(r'\{([^{}]+)\}', value) if key != 'c' and not key.isdigit()}
        pending = set().union(*(replacement_keys(value) for value in texts.values())) - texts.keys()
        while pending:
            more, proofs = language(pending, source)
            if pending - more.keys():
                raise ValueError('Resolve original merge text aliases: ' + repr(pending - more.keys()))
            binding.inputs.update(proofs)
            texts.update(more)
            pending = set().union(*(replacement_keys(value) for value in more.values())) - texts.keys()
        view['Texts'] = [dict(Key=key, Value=value) for key, value in sorted(texts.items())]
        binding.queue.append((Path('merge-view-data.json'), data_guid,
                              (json.dumps(view, ensure_ascii=False, indent=2) + '\n').encode()))
        outputs = write_staged_assets(binding.queue, staged)
        dynamic = binding.stage_dynamic_sprites(staged)
        outputs.update(dynamic)
        outputs, asset_guid_redirects = namespace_staged_asset_guids(staged, outputs,
            [name for name in outputs if (name in dynamic and not name.endswith('.meta')) or name.endswith('.wav')], SCOPE)
        references = verify_staged_asset_references(staged, outputs, binding.script_sources)
        for path in (Path(__file__), ROOT / 'scripts/home_native_assets.py', ROOT / 'assets/reference/item-merge-ui-controls-source-manifest.json',
                     ROOT / 'assets/reference/home-furnace-ui-recovery-source-manifest.json'):
            binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path)
        record = dict(manifest=source.version, inputs=binding.inputs, prefabs=prefabs, references=references,
                      recovery=recovery.proof, resources=binding.proof, native_scripts=binding.script_sources,
                      audio=binding.audio_proof, extra_prefabs=binding.prefab_selections,
                      builtin_sprites=binding.builtin_sprites, staged=staged.relative_to(ROOT).as_posix(),
                      staged_outputs=outputs, view_source=view_source, asset_guid_redirects=asset_guid_redirects)
        if install:
            previous = json.loads(RECEIPT.read_bytes()).get('outputs') if RECEIPT.exists() else None
            record['outputs'] = install_staged_assets(work, staged, outputs, DEST, 'item-merge-ui-native', previous_outputs=previous)
            record.pop('staged')
            record.pop('staged_outputs')
            RECEIPT.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
        (work / 'source-manifest.json').write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
        print('Bound original merge native UI:', len(outputs), 'files;', references, flush=True)
    finally:
        recovery.apk.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    work = (args.work or ROOT / 'output/validation' / ('item-merge-ui-native-' + uuid.uuid4().hex)).resolve()
    if not work.is_relative_to((ROOT / 'output/validation').resolve()) or work == ROOT / 'output/validation':
        raise ValueError('Use an isolated validation directory')
    work.mkdir(parents=True, exist_ok=True)
    marker = work / '.zjcs-validation.json'
    if marker.exists() and Path(json.loads(marker.read_text('utf-8-sig'))['repository']).resolve() != ROOT:
        raise ValueError('Validation directory belongs to another repository')
    if not marker.exists():
        marker.write_text(json.dumps(dict(format=1, repository=str(ROOT))) + '\n', 'utf8')
    print('Original merge native UI:', work, flush=True)
    prepare(work, args.install)
