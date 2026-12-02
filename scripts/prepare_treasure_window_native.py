"""Bind the complete original treasure window and all authored page trees."""
import hashlib
import json
import re
import uuid
from pathlib import Path

from home_native_assets import install_staged_assets, write_staged_assets
from home_native_prefab import bind_prefab, register_script
from home_native_prefab_references import NativePrefabReferenceBinding
from npc_travel_language import language
from official_manifest import read_asset_manifest
from official_source import ROOT
from prepare_current_partner_native import PartnerNativeRecovery
from prepare_current_partner_native import documents
from prepare_partner_card_native import script_id
from prepare_treasure_icon_native import component
from prepare_treasure_panel_native import PanelBinding
from prepare_treasure_panel_controls import sha
from prepare_treasure_suit_native import asset_header
from prepare_treasure_ui_native import prepare as prepare_cache, BUNDLE

DEST=ROOT/'unity/Assets/Game/Resources/Treasure/NativeWindow'
RECEIPT=ROOT/'assets/reference/treasure-window-native-source-manifest.json'
SCOPE='zjcs:treasure-native-window'


class WindowBinding(NativePrefabReferenceBinding,PanelBinding):
    def register_scripts(self):
        super().register_scripts()
        runtime=ROOT/'unity/Assets/Game/Runtime/Official'
        register_script(self,'TreasureElementTab',runtime/'TreasurePanelUI/TreasureElementTab.cs')
        for name in ('TreasurePanel','TreasurePanelTreasureContent','TreasureTabToggle','TreasureAnyRedDotItem',
                'TreasurePieceAnyRedDotItem','AchievementPanelWithTypes','AchievementToggleType'):
            register_script(self,name,runtime/'TreasurePanelUI'/(name+'.cs'))
        for name in ('TipDotNodeLinker','TipDotShowImageController','AchievementPanelBase','AchievementPanelItem'):
            register_script(self,name,runtime/'ProfessionUI'/(name+'.cs'))
        for folder,names in {'WorldUI':['LayoutElementClamper','MultiTextsController','MultiTextsControler'],'PartnersUI':['CollectSortGroup','CollectSortGroupItem'],'HomePetGachaUI':['AchievementRedDotItem']}.items():
            for name in names:
                path=runtime/folder/(name+'.cs')
                if path.exists():register_script(self,name,path)
        for name,path in {
            'PopupWindow':'WorldUI/WorldPopupWindow.cs',
            'RedDotMultiItem':'ProfessionUI/ProfessionRedDotMultiItem.cs',
            'SafeArea':'HomeScreenUI/SafeArea.cs',
            'DebugUIHandler':'ProfessionUI/ProfessionDebugUIHandler.cs',
            'LoopScrollGridLayoutGroup':'WorldUI/LoopScroll/LoopScrollGridLayoutGroup.cs',
            'UnityEngine.UI.LoopVerticalScrollRect':'WorldUI/LoopScroll/LoopVerticalScrollRect.cs',
            'UnityEngine.UI.Ext.TabAnimatorTransition':'WorldUI/WorldTabAnimatorTransition.cs',
            'LayoutElementClamper':'WorldUI/WorldLayoutElementClamper.cs',
            'MultiTextsControler':'PartnersUI/MultiTextsControler.cs',
        }.items():register_script(self,name,runtime/path)

        register_script(self,'TreasureCatalogToggle',runtime/'TreasurePanelUI/TreasureCatalogToggle.cs')
        register_script(self,'TreasureElementRedDotItem',runtime/'TreasurePanelUI/TreasureElementRedDotItem.cs')
        for folder in ('ItemFilterListUI','PartnersUI'):
            for path in (runtime/folder).glob('*.cs'):
                if Path(str(path)+'.meta').exists():register_script(self,path.stem,path)
        register_script(self,'UnityEngine.UI.LoopVerticalScrollRectMulti',runtime/'WorldUI/LoopScroll/LoopVerticalScrollRectMulti.cs')
        for name in ('TabGroup','TabItem','TabAnimationTransition'):
            register_script(self,'UnityEngine.UI.Ext.'+name,runtime/'WorldUI'/('World'+name+'.cs'))
        register_script(self,'UnityEngine.UI.Ext.TabObjectTransition',runtime/'PartnersUI/TabObjectTransition.cs')
        register_script(self,'MirrorImage',runtime/'WorldUI/MirrorImage.cs')
        register_script(self,'CountRedDotImage',runtime/'WorldUI/WorldCountRedDotImage.cs')
        register_script(self,'UGUIJszx.HorizontalLayoutGroupJSZX',runtime/'WorldUI/HorizontalLayoutGroupJSZX.cs')
    def replace(self,value):
        if isinstance(value,dict) and set(value)=={'class','ns','asm'} and value['class']=='StateAnimatorConfig':
            return dict(value,ns='Zjcs.Official.PartnersUI',asm='Zjcs.Official.PartnersUI')
        return super().replace(value)


def prepare():
    cache=prepare_cache()
    work=ROOT/'output/validation'/('treasure-window-native-'+uuid.uuid4().hex)
    work.mkdir(parents=True)
    (work/'.zjcs-validation.json').write_text(json.dumps(dict(format=1,repository=str(ROOT))),'utf8')
    print('Original complete treasure window:',work,flush=True)
    recovery=PartnerNativeRecovery(native_cache=cache,export_name='native-export',bundle=BUNDLE)
    try:
        binding=WindowBinding(work,recovery=recovery,guid_prefix=SCOPE+':')
        relative='Prefabs/UI/Treasure/TreasurePanel.prefab'
        panel,=[p.deref() for address,p in recovery.apk.container(BUNDLE) if address.casefold()==('Assets/'+relative).casefold()]
        _,_,pointer,selection=bind_prefab(binding,BUNDLE,relative,
            'TreasurePanel',SCOPE,prepare_component=component,
            external_asset_types=('Sprite','AnimationClip','GameObject'))
        keys,requested=set(),set()
        def collect(value):
            if isinstance(value,dict):
                if value.get('myKey'):keys.add(value['myKey'])
                if 'ContainerSource' in value and value.get('mAssetGuid'):requested.add(value['mAssetGuid'])
                for item in value.values():collect(item)
            elif isinstance(value,list):
                for item in value:collect(item)
        for _,_,value in binding.queue:
            if isinstance(value,dict):collect(value)
        code=recovery.apk.source.prepared_path/'official-code'
        for name in ('TreasurePanel','TreasurePanelTreasureContent','TreasureSuitTab','TreasurePieceTab',
                'TreasureElementTab','TreasureElementList','ItemIcon','ItemIconTreasure','ItemIconTreasurePanel','ItemIconTreasurePiece'):
            path=code/'client-source'/(name+'.cs')
            # List operations are declared in TreasureElementTab in the original client.
            if not path.exists():continue
            binding.inputs.update(recovery.apk.source.verify_code_files([path]))
            keys.update(re.findall(r'"((?:treasure|ui_ItemIcon)_[\w .]+)"',path.read_text('utf-8-sig')))
        for enum in ('ElementType','Quality','PropType','PropFilterType'):
            path=code/'common-source/Common'/(enum+'.cs')
            binding.inputs.update(recovery.apk.source.verify_code_files([path]))
            names=re.findall(r'^\s*(\w+)\s*(?:=\s*[^,\n]+)?\s*,?\s*$',path.read_text('utf-8-sig'),re.M)
            keys.update(enum+'.'+name for name in names)
            if enum in ('Quality','PropType','PropFilterType'):keys.update(enum+'.'+name+'_For_Treasure' for name in names)
        keys.update(('TreasureSortType.Quality','TreasureSortType.Prop','{0}'))
        records=read_asset_manifest(recovery.apk.source.manifest_bytes('DefaultPackage',recovery.apk.archive))
        sprites=[]
        for token in sorted(requested):
            row,=[row for row in records if row['guid']==token]
            obj,=[p.deref() for address,p in recovery.apk.container(row['bundle'])
                if address.casefold()==row['path'].casefold() and p.deref().type.name=='Sprite']
            sprites.append(dict(guid=token,pointer=binding.original_asset(obj),source=recovery.apk.provenance(obj),manifest_asset=row))
        index=0
        while index<len(binding.queue):
            _,_,value=binding.queue[index]
            if isinstance(value,dict):
                updated=binding.replace(value);value.clear();value.update(updated)
            index+=1
        texts,text_sources=language(keys,recovery.apk.source)
        catalog=ROOT/'unity/Assets/Game/Runtime/Offline/TreasureUI/OfflineTreasureSlotsAssets.cs'
        for path in (catalog,Path(str(catalog)+'.meta')):binding.inputs[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
        fields=asset_header(catalog,'OfflineTreasureWindowAssets')
        fields.update(Sprites=[dict(Guid=row['guid'],Sprite=row['pointer']) for row in sprites],
            Texts=[dict(Key=key,Value=value) for key,value in sorted(texts.items())])
        binding.queue.append((Path('OfflineTreasureWindowAssets.asset'),hashlib.md5((SCOPE+':catalog').encode()).hexdigest(),{11400000:dict(MonoBehaviour=fields)}))
        binding.finalize_asset_guids()
        staged=work/'assets';outputs=write_staged_assets(binding.queue,staged)
        prior=json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else {}
        installed=install_staged_assets(work,staged,outputs,DEST,'treasure-window-native',previous_outputs=prior.get('outputs'))
        for path in (Path(__file__),ROOT/'scripts/home_native_prefab_references.py',ROOT/'scripts/partner_gift_animator_binding.py',ROOT/'scripts/prepare_treasure_icon_native.py',ROOT/'scripts/prepare_treasure_panel_native.py',ROOT/'assets/reference/treasure-element-tab-source-manifest.json',ROOT/'assets/reference/treasure-window-source-manifest.json'):
            binding.inputs[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
        result=dict(manifest=recovery.apk.version,inputs=binding.inputs,selection=selection,recovery=recovery.proof,
            native_scripts=binding.script_sources,resources=binding.proof,prefab=pointer,prefabs=binding.prefab_selections,
            audio=binding.audio_proof,outputs=installed,dynamic_sprites=sprites,language=text_sources,
            component_references=getattr(binding,'prefab_component_references',{}))
        RECEIPT.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
        print('Bound complete original treasure window:',len(installed),'files;',work,flush=True)
        return result
    except ValueError:
        if recovery.outputs:
            missing={'.'.join(filter(None,(row['namespace'],row['type']))) for row in recovery.outputs[-1][2]['scripts']}
            print('Unbound original controls:',sorted(missing-binding.scripts.keys()),flush=True)
        raise
    finally:recovery.apk.close()


if __name__=='__main__':prepare()
