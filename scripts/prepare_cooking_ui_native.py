"""Bind original cooking page and recycled rows with complete native references."""
import argparse
import hashlib
import json
import uuid
from pathlib import Path

from home_native_assets import write_staged_assets, verify_staged_asset_references, namespace_staged_asset_guids
from home_native_prefab import bind_prefab, register_script
from official_source import ROOT, OfficialSource
from prepare_current_partner_native import PartnerNativeRecovery
from prepare_item_merge_ui_native import MergeBinding
from prepare_treasure_detail_native import detail_component
from prepare_cooking_ui_controls import prepare as prepare_controls
from home_native_item_views import item_resources
from npc_travel_language import language
from prepare_treasure_suit_native import asset_header
import re

BUNDLE = 'defaultpackage_assets_prefabs_ui_cooking.bundle'
SCOPE = 'zjcs:cooking-ui-native'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def view_assets(binding, prefabs):
    source = binding.recovery.apk.source
    payload = ROOT / 'unity/Assets/StreamingAssets/Cooking/cooking.json'
    receipt = ROOT / 'assets/reference/current-cooking-data-source-manifest.json'
    proof = json.loads(receipt.read_bytes())
    expected = {row['path']: row['sha256'] for row in proof['outputs']}
    if proof['manifest'] != source.version or expected.get(payload.relative_to(ROOT).as_posix()) != sha(payload):
        raise ValueError('Original cooking item closure differs')
    for path in (payload, receipt):
        binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    data = json.loads(payload.read_bytes())
    required = {row['id'] for row in data['items']}
    keys = {'ui_cooking_make_success', 'ui_cooking_make_item_not_enough', 'ui_ItemIcon_centerHint_canGet',
            'ui_ItemIcon_centerHint_canMerge', 'ui_new_mark_text'}
    resources, proof = item_resources(binding, required, keys, scope=SCOPE, label='cooking', images_name='CookingImages.asset',
        attachment_names={'GotTip', 'RedDotTip', 'Limit', 'HintTip', 'NewTip', 'Learnable', 'Mask'},
        extra_images={row['effectIcon'] for row in data['recipes']})
    script = ROOT / 'unity/Assets/Game/Runtime/Offline/CookingUI/OfflineCookingAssets.cs'
    config_guid = hashlib.md5((SCOPE + ':view-data').encode()).hexdigest()
    fields = asset_header(script, 'OfflineCookingAssets')
    fields.update(Panel=prefabs['CookingPanel']['pointer'], Row=prefabs['CookingPanelItem']['pointer'],
        DefaultIconPrefab=resources['default'], ItemTypes=resources['types'], ItemOverrides=resources['overrides'],
        IconConfig=dict(fileID=11400000, guid=resources['config_guid'], type=2),
        AttachmentConfig=dict(fileID=11400000, guid=resources['attachment_guid'], type=2), LightRed=resources['light_red'],
        Images=dict(fileID=11400000, guid=resources['image_guid'], type=2), Configuration=dict(fileID=4900000, guid=config_guid, type=3))
    binding.queue.append((Path('OfflineCookingAssets.asset'), hashlib.md5((SCOPE + ':assets').encode()).hexdigest(),
                          {11400000: dict(MonoBehaviour=fields)}))
    register_script(binding, 'Zjcs.Offline.CookingUI.OfflineCookingAssets', script)
    for path in (script, Path(str(script) + '.meta')):
        binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path)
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
    texts, inputs = language(keys, source)
    binding.inputs.update(inputs)
    missing = keys - texts.keys()
    literals = {key for key in missing if re.fullmatch(r'[+-]\d*|\{0\}|\{0\}/\{1\}', key)}
    if missing - literals:
        raise ValueError('Resolve original cooking labels: ' + repr(missing - literals))
    texts.update({key: key for key in literals})
    pending = set().union(*(set(re.findall(r'\{([^{}]+)\}', value)) - {'c'} for value in texts.values()))
    pending = {key for key in pending if not key.isdigit()} - texts.keys()
    while pending:
        more, inputs = language(pending, source)
        if pending - more.keys():
            raise ValueError('Resolve original cooking text aliases: ' + repr(pending - more.keys()))
        binding.inputs.update(inputs); texts.update(more)
        pending = set().union(*(set(re.findall(r'\{([^{}]+)\}', value)) - {'c'} for value in more.values()))
        pending = {key for key in pending if not key.isdigit()} - texts.keys()
    view = dict(Manifest=source.version, Items=resources['items'], PlayerExpItemId=resources['settings']['PlayerExpItemId'],
                Effects=[dict(Id=row['id'], EffectIcon=row['effectIcon'], EffectIconColor=row['effectIconColor']) for row in data['recipes']],
                Texts=[dict(Key=key, Value=value) for key, value in sorted(texts.items())])
    binding.queue.append((Path('cooking-view-data.json'), config_guid, (json.dumps(view, ensure_ascii=False, indent=2) + '\n').encode()))
    return proof


class CookingBinding(MergeBinding):
    scope = SCOPE

    def register_scripts(self):
        super().register_scripts()
        for name in ('CookingPanel', 'CookingPanelItem', 'ItemIconCooking'):
            register_script(self, name, ROOT / 'unity/Assets/Game/Runtime/Official/CookingUI' / (name + '.cs'))
        for name in ('LoopVerticalScrollRect', 'LoopScrollSinglePrefabSource'):
            register_script(self, 'UnityEngine.UI.' + name,
                ROOT / 'unity/Assets/Game/Runtime/Official/WorldUI/LoopScroll' / (name + '.cs'))
        register_script(self, 'LoopScrollGridLayoutGroup',
            ROOT / 'unity/Assets/Game/Runtime/Official/WorldUI/LoopScroll/LoopScrollGridLayoutGroup.cs')
        register_script(self, 'LoopScrollRecyclable',
            ROOT / 'unity/Assets/Game/Runtime/Official/EquipmentUI/LoopScrollRecyclable.cs')
        register_script(self, 'TMPFloatEffect',
            ROOT / 'unity/Assets/Game/Runtime/Official/HomeFastHangUpProgressUI/TMPFloatEffect.cs')

    def replace(self, value):
        if isinstance(value, dict) and set(value) == {'class', 'ns', 'asm'} and value['class'] == 'StateAnimatorConfig':
            if (value['ns'], value['asm']) not in (('', 'Framework'), ('Zjcs.Official.PartnersUI', 'Zjcs.Official.PartnersUI')):
                raise ValueError('Resolve the exact original cooking animator state type')
            for name in ('StateAnimatorConfig', 'StateAnimatorData'):
                path = ROOT / 'unity/Assets/Game/Runtime/Official/PartnersUI' / (name + '.cs')
                self.inputs[path.relative_to(ROOT).as_posix()] = sha(path)
            return dict(value, ns='Zjcs.Official.PartnersUI', asm='Zjcs.Official.PartnersUI')
        return super().replace(value)


def prepare(work):
    prepare_controls(True)
    source = OfficialSource()
    cache = source.prepared_path / 'home-furnace-ui-native'
    receipt = ROOT / 'assets/reference/home-furnace-ui-recovery-source-manifest.json'
    recovered = json.loads(receipt.read_bytes())
    proof = recovered['component_cache']
    export_receipt = cache / 'native-export-source-manifest.json'
    if recovered['manifest'] != source.version or ROOT / proof['path'] != export_receipt or sha(export_receipt) != proof['sha256']:
        raise ValueError('Use the verified original furnace component export')
    recovery = PartnerNativeRecovery(native_cache=cache, export_name='native-export', bundle=BUNDLE)
    try:
        binding = CookingBinding(work, recovery=recovery, guid_prefix=SCOPE + ':', audio_cache_name='cooking-ui-audio-shared',
            audio_packages=('wwisebnk_assets_wwisedata_android_minimum_pck.rawfile',
                            'wwisebnk_assets_wwisedata_android_ui_sfx_01_pck.rawfile',
                            'wwisebnk_assets_wwisedata_android_battle_sfx_01_pck.rawfile'))
        prefabs = {}
        for name in ('CookingPanelItem', 'CookingPanel'):
            _, staged, pointer, selection = bind_prefab(binding, BUNDLE, 'Prefabs/UI/Cooking/' + name + '.prefab',
                name, SCOPE, prepare_component=detail_component, register_root=True,
                external_asset_types=('Sprite', 'AnimationClip', 'GameObject', 'RectTransform'))
            prefabs[name] = dict(pointer=pointer, selection=selection)
        view_source = view_assets(binding, prefabs)
        outputs = write_staged_assets(binding.queue, staged)
        dynamic = binding.stage_dynamic_sprites(staged)
        outputs.update(dynamic)
        outputs, redirects = namespace_staged_asset_guids(staged, outputs,
            [name for name in outputs if (name in dynamic and not name.endswith('.meta')) or name.endswith('.wav')], SCOPE)
        references = verify_staged_asset_references(staged, outputs, binding.script_sources)
        for path in (Path(__file__), ROOT / 'scripts/prepare_item_merge_ui_native.py', ROOT / 'scripts/home_native_assets.py', ROOT / 'scripts/home_native_item_views.py',
                     ROOT / 'assets/reference/cooking-ui-controls-source-manifest.json', receipt):
            binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path)
        record = dict(manifest=source.version, inputs=binding.inputs, prefabs=prefabs, references=references,
            recovery=recovery.proof, resources=binding.proof, native_scripts=binding.script_sources,
            audio=binding.audio_proof, extra_prefabs=binding.prefab_selections,
            builtin_sprites=binding.builtin_sprites, staged=staged.relative_to(ROOT).as_posix(),
            staged_outputs=outputs, asset_guid_redirects=redirects, view_source=view_source,
            scope='Original cooking page, rows and complete configured item resources; scene services and parent window bind separately.')
        (work / 'source-manifest.json').write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', 'utf-8', newline='\n')
        print('Bound original cooking native UI:', len(outputs), 'files;', references, flush=True)
    finally:
        recovery.apk.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path)
    args = parser.parse_args()
    work = (args.work or ROOT / 'output/validation' / ('cooking-ui-native-' + uuid.uuid4().hex)).resolve()
    if work.parent != (ROOT / 'output/validation').resolve():
        raise ValueError('Use an owned validation directory directly under output/validation')
    work.mkdir(parents=True, exist_ok=True)
    marker = work / '.zjcs-validation.json'
    if marker.exists() and Path(json.loads(marker.read_text('utf-8-sig'))['repository']).resolve() != ROOT:
        raise ValueError('Validation directory belongs to another repository')
    if not marker.exists():
        marker.write_text(json.dumps(dict(format=1, repository=str(ROOT))) + '\n', 'utf-8')
    print('Original cooking native UI:', work, flush=True)
    prepare(work)
