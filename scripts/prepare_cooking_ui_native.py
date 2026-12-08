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

BUNDLE = 'defaultpackage_assets_prefabs_ui_cooking.bundle'
SCOPE = 'zjcs:cooking-ui-native'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class CookingBinding(MergeBinding):
    scope = SCOPE

    def register_scripts(self):
        super().register_scripts()
        for name in ('CookingPanel', 'CookingPanelItem'):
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
        outputs = write_staged_assets(binding.queue, staged)
        dynamic = binding.stage_dynamic_sprites(staged)
        outputs.update(dynamic)
        outputs, redirects = namespace_staged_asset_guids(staged, outputs,
            [name for name in outputs if (name in dynamic and not name.endswith('.meta')) or name.endswith('.wav')], SCOPE)
        references = verify_staged_asset_references(staged, outputs, binding.script_sources)
        for path in (Path(__file__), ROOT / 'scripts/prepare_item_merge_ui_native.py', ROOT / 'scripts/home_native_assets.py',
                     ROOT / 'assets/reference/cooking-ui-controls-source-manifest.json', receipt):
            binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path)
        record = dict(manifest=source.version, inputs=binding.inputs, prefabs=prefabs, references=references,
            recovery=recovery.proof, resources=binding.proof, native_scripts=binding.script_sources,
            audio=binding.audio_proof, extra_prefabs=binding.prefab_selections,
            builtin_sprites=binding.builtin_sprites, staged=staged.relative_to(ROOT).as_posix(),
            staged_outputs=outputs, asset_guid_redirects=redirects,
            scope='Original page/row resource closure only; dynamic recipe icons, scene services and parent window bind separately.')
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
