"""Bind original merge UI prefabs and their complete native resource dependencies."""
import argparse
import hashlib
import json
import re
import uuid
from pathlib import Path

from home_native_assets import install_staged_assets, write_staged_assets, verify_staged_asset_references, namespace_staged_asset_guids
from home_native_prefab import bind_prefab, register_script
from home_native_item_views import item_resources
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
    resources, view_source = item_resources(binding, required, keys, scope=SCOPE,
        attachment_names={'GotTip', 'RedDotTip', 'Limit', 'HintTip'})
    items, default, types, overrides = (resources[key] for key in ('items', 'default', 'types', 'overrides'))
    config_guid, attachment_guid, image_guid = (resources[key] for key in ('config_guid', 'attachment_guid', 'image_guid'))
    light_red, settings = resources['light_red'], resources['settings']
    code = source.prepared_path / 'official-code'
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
    return view, data_guid, view_source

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
        for path in (Path(__file__), ROOT / 'scripts/home_native_assets.py', ROOT / 'scripts/home_native_item_views.py', ROOT / 'assets/reference/item-merge-ui-controls-source-manifest.json',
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
