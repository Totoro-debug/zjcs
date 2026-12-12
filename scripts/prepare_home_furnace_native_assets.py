"""Bind the complete fixed-source furnace prefabs without replacing their hierarchy."""
import argparse
import hashlib
import json
import uuid
from pathlib import Path

from official_source import ROOT, OfficialSource
from prepare_current_partner_native import PartnerNativeRecovery
from prepare_cooking_ui_native import CookingBinding
from prepare_treasure_detail_native import detail_component
from home_native_prefab import bind_prefab, register_script
from home_native_assets import write_staged_assets, namespace_staged_asset_guids, verify_staged_asset_references
from home_native_prefab_references import NativePrefabReferenceBinding

SCOPE='zjcs:home-furnace-native'
BUNDLE='defaultpackage_assets_prefabs_ui_bagualupanel.bundle'

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

class FurnaceBinding(NativePrefabReferenceBinding,CookingBinding):
    scope=SCOPE
    def replace(self,value):
        if isinstance(value,dict) and set(value)=={'class','ns','asm'} and value['class']=='TipDotFunctionUnlockConditionNode':
            return dict(value,ns='Zjcs.Official.HomeFurniture',asm='Zjcs.Official.HomeFurniture')
        if isinstance(value,dict) and set(value)=={'class','ns','asm'} and value['class'] in (
            'TipDotCookingMakeConditionNode','TipDotCookingFormulaLearnConditionNode','TipDotHasNewCookingConditionNode','TipDotNewCookingConditionNode','TipDotGemCanMergeConditionNode','TipDotEquipSplitConditionNode','TipDotItemSplitConditionNode'):
            return dict(value,ns='Zjcs.Official.HomeFurnaceIndicators',asm='Zjcs.Official.HomeFurnaceIndicators')
        return super().replace(value)
    def register_scripts(self):
        super().register_scripts()
        runtime=ROOT/'unity/Assets/Game/Runtime/Official'
        for folder in ('HomeFurnaceUI','HomeGemMergeUI','HomeDecomposeUI','HomeFurnaceIndicators'):
            for path in (runtime/folder).glob('*.cs'):
                if path.stem.startswith(('IHome','HomeGem','HomeDecompose')):continue
                register_script(self,path.stem,path)
        register_script(self,'ItemIconGem',runtime/'ProfessionUI/ItemIconGem.cs')
        for name in ('ItemIconEquip','ItemIconMiniGem','EquipLockUI'):
            register_script(self,name,runtime/'EquipmentUI'/(name+'.cs'))
        for name,relative in {
            'UnityEngine.UI.LoopHorizontalScrollRect':'WorldUI/LoopScroll/LoopHorizontalScrollRect.cs',
            'UIToggle':'SkillsUI/UIToggle.cs',
            'AchievementPanelWithTypes':'TreasurePanelUI/AchievementPanelWithTypes.cs',
            'AchievementToggleType':'TreasurePanelUI/AchievementToggleType.cs',
            'AchievementRedDotItem':'HomePetGachaUI/AchievementRedDotItem.cs',
            'RedDotMultiItem':'ProfessionUI/ProfessionRedDotMultiItem.cs',
            'RedDotMutexItem':'ProfessionUI/ProfessionRedDotMutexItem.cs',
        }.items():register_script(self,name,runtime/relative)

def prepare(work,names):
    source=OfficialSource();cache=source.prepared_path/'home-furnace-ui-native'
    receipt=ROOT/'assets/reference/home-furnace-ui-recovery-source-manifest.json'
    prior=json.loads(receipt.read_bytes());export=cache/'native-export-source-manifest.json'
    if prior['manifest']!=source.version or sha(export)!=prior['component_cache']['sha256']:
        raise ValueError('Use the verified fixed-source furnace export')
    recovery=PartnerNativeRecovery(native_cache=cache,export_name='native-export',bundle=BUNDLE)
    try:
        binding=FurnaceBinding(work,recovery=recovery,guid_prefix=SCOPE+':',audio_cache_name='cooking-ui-audio-shared',
            audio_packages=('wwisebnk_assets_wwisedata_android_minimum_pck.rawfile',
                            'wwisebnk_assets_wwisedata_android_ui_sfx_01_pck.rawfile',
                            'wwisebnk_assets_wwisedata_android_battle_sfx_01_pck.rawfile'))
        prefabs={}
        for name in names:
            print('Binding original furnace prefab:',name,flush=True)
            _,staged,pointer,selection=bind_prefab(binding,BUNDLE,'Prefabs/UI/BagualuPanel/'+name+'.prefab',
                name,SCOPE,prepare_component=detail_component,register_root=True,
                external_asset_types=('Sprite','AnimationClip','GameObject','RectTransform'))
            prefabs[name]=dict(pointer=pointer,selection=selection)
        outputs=write_staged_assets(binding.queue,staged);dynamic=binding.stage_dynamic_sprites(staged);outputs.update(dynamic)
        outputs,redirects=namespace_staged_asset_guids(staged,outputs,
            [name for name in outputs if (name in dynamic and not name.endswith('.meta')) or name.endswith('.wav')],SCOPE)
        references=verify_staged_asset_references(staged,outputs,binding.script_sources)
        for path in (Path(__file__),receipt,ROOT/'scripts/prepare_cooking_ui_native.py',ROOT/'scripts/prepare_item_merge_ui_native.py'):
            binding.inputs[path.relative_to(ROOT).as_posix()]=sha(path)
        record=dict(manifest=source.version,inputs=binding.inputs,prefabs=prefabs,references=references,
            recovery=recovery.proof,resources=binding.proof,native_scripts=binding.script_sources,
            audio=binding.audio_proof,extra_prefabs=binding.prefab_selections,builtin_sprites=binding.builtin_sprites,
            staged=staged.relative_to(ROOT).as_posix(),staged_outputs=outputs,asset_guid_redirects=redirects,
            scope='Staged complete original furnace native prefabs. Runtime service binding, Unity validation and installation remain separate.')
        (work/'source-manifest.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n','utf8')
        print('Staged original furnace native assets:',len(outputs),'files',flush=True)
    finally:recovery.apk.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path);parser.add_argument('--prefab',action='append',choices=('BagualuPanel','GemPanel','DecomposePanel'))
    args=parser.parse_args();work=(args.work or ROOT/'output/validation'/('home-furnace-native-'+uuid.uuid4().hex)).resolve()
    if work.parent!=ROOT/'output/validation':raise ValueError('Use a direct owned validation workspace')
    work.mkdir(parents=True,exist_ok=True);marker=work/'.zjcs-validation.json'
    if marker.exists():
        if Path(json.loads(marker.read_text('utf-8-sig'))['repository']).resolve()!=ROOT:raise ValueError('Wrong validation owner')
    else:marker.write_text(json.dumps(dict(format=1,repository=str(ROOT)))+'\n','utf8')
    print('FURNACE_NATIVE_WORK:',work,flush=True);prepare(work,args.prefab or ['BagualuPanel'])
