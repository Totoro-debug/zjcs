"""Recover and bind the exact cooking-use, formula-use and efficiency windows."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import uuid

from official_source import ROOT, OfficialSource
from home_native_cache_verification import verify_native_cache
from home_native_assets import write_staged_assets, verify_staged_asset_references, namespace_staged_asset_guids
from home_native_prefab import bind_prefab, register_script
from prepare_current_partner_native import PartnerNativeRecovery
from prepare_cooking_ui_native import CookingBinding
from prepare_cooking_detail_controls import NAMES, prepare as prepare_controls
from prepare_pet_item_detail_native import PetItemDetailBinding
from prepare_treasure_detail_native import detail_component
from prepare_treasure_suit_native import asset_header
from npc_travel_language import language
from prepare_current_partner_native import identity

SCOPE = 'zjcs:cooking-detail-native'
SPECS = (
    ('CookingUseDetailDialog', 'defaultpackage_assets_prefabs_ui_itemdetail.bundle', 'Prefabs/UI/ItemDetail/Cooking/CookingUseDetailDialog.prefab'),
    ('CookingFormulaUseDetailDialog', 'defaultpackage_assets_prefabs_ui_itemdetail.bundle', 'Prefabs/UI/ItemDetail/Cooking/CookingFormulaUseDetailDialog.prefab'),
    ('CookingPropEffectFullDialog', 'defaultpackage_assets_prefabs_ui_cooking.bundle', 'Prefabs/UI/Cooking/CookingPropEffectFullDialog.prefab'),
)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class DetailBinding(CookingBinding):
    scope = SCOPE

    def replace(self, value):
        if isinstance(value, dict) and value.get('fileID') and value.get('guid'):
            token = value['guid']
            obj = self.objects.get(token)
            if obj is not None and obj.type.name in ('MonoBehaviour', 'Transform', 'RectTransform'):
                path = self.native_path(token, obj)
                if path.suffix == '.prefab' and token not in getattr(self, 'prefab_component_pointers', {}):
                    root = obj.read(check_read=False).m_GameObject.deref()
                    while True:
                        transform = root.read().m_Component[0].component.deref().read()
                        if not transform.m_Father.path_id:
                            break
                        root = transform.m_Father.deref().read().m_GameObject.deref()
                    relative = path.relative_to(self.native).as_posix()
                    name = 'CookingEffect_' + hashlib.sha256(identity(root).encode()).hexdigest()[:16]
                    bundle = self.recovery.apk.provenance(root)['bundle']
                    _, _, bound, selection = bind_prefab(self, bundle, relative, name, SCOPE,
                        register_root=True, prepare_component=detail_component,
                        external_asset_types=('Sprite', 'AnimationClip', 'GameObject', 'RectTransform'))
                    if not hasattr(self, 'prefab_component_pointers'):
                        self.prefab_component_pointers = {}
                    self.prefab_component_pointers[token] = {file_id: dict(bound, fileID=file_id)
                        for file_id in selection['objects'].values()}
                    self.prefab_selections[identity(root)] = dict(path=relative, pointer=bound, selection=selection)
        return super().replace(value)

    def register_scripts(self):
        super().register_scripts()
        runtime = ROOT / 'unity/Assets/Game/Runtime/Official'
        for name in NAMES:
            register_script(self, name, runtime / 'CookingDetailUI' / (name + '.cs'))
        for name, relative in PetItemDetailBinding.supplementary_scripts.items():
            register_script(self, name, runtime / relative)
        for name, relative in {'PlayerPropItem': 'ProfessionUI/ProfessionPlayerPropItem.cs',
                               'RuleDialog': 'ProfessionUI/RuleDialog.cs', 'TipInfo': 'ProfessionUI/TipInfo.cs',
                               'RuleTipNumer': 'HomeHangUpWindowsUI/RuleTipNumer.cs'}.items():
            register_script(self, name, runtime / relative)


def prepare(work):
    source = OfficialSource()
    prepare_controls(True)
    cache = source.prepared_path / 'home-cooking-detail-native'
    verify_native_cache(cache, [path for _, _, path in SPECS], source.version)
    recovery = PartnerNativeRecovery(native_cache=cache, export_name='native-export', bundle=SPECS[0][1])
    try:
        binding = DetailBinding(work, recovery=recovery, guid_prefix=SCOPE + ':', audio_cache_name='cooking-ui-audio-shared',
            audio_packages=('wwisebnk_assets_wwisedata_android_minimum_pck.rawfile',
                            'wwisebnk_assets_wwisedata_android_ui_sfx_01_pck.rawfile',
                            'wwisebnk_assets_wwisedata_android_battle_sfx_01_pck.rawfile'))
        prefabs = {}
        for name, bundle, relative in SPECS:
            _, staged, pointer, selection = bind_prefab(binding, bundle, relative, name, SCOPE,
                prepare_component=detail_component, register_root=True,
                external_asset_types=('Sprite', 'AnimationClip', 'GameObject', 'RectTransform'))
            prefabs[name] = dict(pointer=pointer, selection=selection)
        keys = {'ui_cooking_effect_title_Recovery', 'ui_cooking_effect_title_Buff', 'ui_cooking_effect_title_Prop',
                'ui_cooking_buff_total_times_playmode', 'ui_cooking_buff_total_times',
                'ui_cooking_buff_remain_times1_playmode', 'ui_cooking_buff_remain_times1',
                'ui_cooking_prop_effect_permanent_time', 'ui_cooking_prop_effect_range1',
                'ui_cooking_prop_effect_range2', 'ui_common_prop_and_percent1', 'ui_status_effect_scope_all'}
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
        words, inputs = language(keys, source)
        binding.inputs.update(inputs)
        literals = {key for key in keys - words.keys() if re.fullmatch(r'[+-]\d*|\+?\{0\}|\{0\}/\{1\}', key)}
        if keys - words.keys() - literals:
            raise ValueError('Resolve original cooking detail text: ' + repr(keys - words.keys() - literals))
        words.update({key: key for key in literals})
        pending = {key for value in words.values() for key in re.findall(r'\{([^{}]+)\}', value)
                   if not key.isdigit() and key != 'c'} - words.keys()
        while pending:
            more, inputs = language(pending, source)
            if pending - more.keys():
                raise ValueError('Resolve original cooking detail aliases: ' + repr(pending - more.keys()))
            binding.inputs.update(inputs)
            words.update(more)
            pending = {key for value in more.values() for key in re.findall(r'\{([^{}]+)\}', value)
                       if not key.isdigit() and key != 'c'} - words.keys()
        data = dict(Manifest=source.version, Texts=[dict(Key=key, Value=value) for key, value in sorted(words.items())])
        data_guid = hashlib.md5((SCOPE + ':texts').encode()).hexdigest()
        binding.queue.append((Path('cooking-detail-texts.json'), data_guid, (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode()))
        script = ROOT / 'unity/Assets/Game/Runtime/Offline/CookingUI/OfflineCookingDetailAssets.cs'
        fields = asset_header(script, 'OfflineCookingDetailAssets')
        fields.update(Cooking=prefabs['CookingUseDetailDialog']['pointer'], Formula=prefabs['CookingFormulaUseDetailDialog']['pointer'],
            Efficiency=prefabs['CookingPropEffectFullDialog']['pointer'], Texts=dict(fileID=4900000, guid=data_guid, type=3))
        register_script(binding, 'Zjcs.Offline.CookingUI.OfflineCookingDetailAssets', script)
        binding.queue.append((Path('OfflineCookingDetailAssets.asset'), hashlib.md5((SCOPE + ':assets').encode()).hexdigest(),
            {11400000: dict(MonoBehaviour=fields)}))
        outputs = write_staged_assets(binding.queue, staged)
        dynamic = binding.stage_dynamic_sprites(staged)
        outputs.update(dynamic)
        outputs, redirects = namespace_staged_asset_guids(staged, outputs,
            [name for name in outputs if name in dynamic and not name.endswith('.meta') or name.endswith('.wav')], SCOPE)
        references = verify_staged_asset_references(staged, outputs, binding.script_sources)
        for path in (Path(__file__), script, Path(str(script) + '.meta'),
                     ROOT / 'assets/reference/cooking-detail-controls-source-manifest.json'):
            binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path)
        record = dict(manifest=source.version, inputs=binding.inputs, prefabs=prefabs, references=references,
            recovery=recovery.proof, resources=binding.proof, native_scripts=binding.script_sources,
            audio=binding.audio_proof, extra_prefabs=binding.prefab_selections, builtin_sprites=binding.builtin_sprites,
            staged=staged.relative_to(ROOT).as_posix(), staged_outputs=outputs, asset_guid_redirects=redirects,
            scope='Complete original cooking detail resource closure; role services, window routing and use transactions bind separately.')
        (work / 'source-manifest.json').write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', 'utf8')
        print('Bound original cooking detail windows:', len(outputs), 'files;', references, flush=True)
    finally:
        recovery.apk.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    work = parser.parse_args().work.resolve()
    if work.parent != (ROOT / 'output/validation').resolve() or work.exists():
        raise ValueError('Use a fresh owned cooking detail validation workspace')
    work.mkdir()
    (work / '.zjcs-validation.json').write_text(json.dumps(dict(format=1, repository=str(ROOT))) + '\n', 'utf8')
    prepare(work)
