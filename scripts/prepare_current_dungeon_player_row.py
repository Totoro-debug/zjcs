"""Stage the complete current result player row with typed local chest bindings."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
from UnityPy.classes.PPtr import PPtr
from official_apk import ROOT
from home_native_prefab import register_script
from prepare_current_battle_hud import identity
from prepare_current_dungeon_controls import ControlResources,stage
from prepare_current_partner_native import documents
from prepare_partner_card_native import guid


class PlayerRowResources(ControlResources):
    def register_scripts(self):
        super().register_scripts()
        runtime=ROOT/'unity/Assets/Game/Runtime'
        for name,path in {
            'DailyDungeonEndPanelItem':'Presentation/Home/DailyDungeonResultPlayerRowAdapter.cs',
            'DailyDungeonChestUI':'Presentation/Home/OfficialDungeonResultChestView.cs',
            'ScrollRectAutoScroll':'Presentation/Home/DailyDungeonAwardAutoScroll.cs',
            'FightThumbsUpUI':'Official/BattleResultUI/FightThumbsUpUI.cs',
            'PlayerIconMeHpSliderNormal':'Official/TeamUI/TeamPlayerIconMeHpSliderNormal.cs',
            'AppearanceSystem.SkeletonGraphicAnimSequence':'Official/PartnersUI/Detail/SkeletonGraphicAnimSequence.cs',
            'AkGameObj':'Official/ProfessionUI/AkGameObj.cs',
            'AnimationSoundPlayer':'Official/ProfessionUI/AnimationSoundPlayer.cs',
            'LocalDungeonChestActor':'Offline/PartnersUI/PartnerNativeUiActor.cs',
        }.items():register_script(self,name,runtime/path)

    def prepare_documents(self,docs,data):
        self.native_adaptations=[]
        slot_path=ROOT/'unity/Assets/Game/Resources/Dungeons/UI/DailyDungeonEndPaneAwardlItem.prefab'
        slot_script=guid(ROOT/'unity/Assets/Game/Runtime/Presentation/Home/DailyDungeonResultAwardSlotAdapter.cs.meta')
        slot_docs=documents(slot_path.read_text('utf-8-sig'))
        slot_id,=[key for key,row in slot_docs.items() if row.get('MonoBehaviour',{}).get('m_Script',{}).get('guid')==slot_script]
        root,=[r for r in data['scripts'] if r['type']=='DailyDungeonEndPanelItem']
        fields=docs[str(root['nativeFileID'])]['MonoBehaviour'];pending=fields['mAwardSlotPrefab']
        key=pending['originalCAB'].lower()+':'+str(pending['originalPathID']);obj=self.original(key)
        if hashlib.sha256(obj.get_raw_data()).hexdigest()!=data['unresolved'][key]['payload_sha256']:
            raise ValueError('Current external award-slot component changed')
        slot_fields=self.recovery.fields(obj)
        if PPtr(**slot_fields['m_Script'],assetsfile=obj.assets_file).deref().read(check_read=False).m_ClassName!='DailyDungeonEquipAward':
            raise ValueError('Bind the current external award-slot controller')
        pointer=dict(fileID=int(slot_id),guid=guid(Path(str(slot_path)+'.meta')),type=3)
        fields['mAwardSlotPrefab']=pointer;self.script_guids.add(pointer['guid'])
        self.native_adaptations.append(dict(kind='External current award-slot component',original=key,
            source=self.recovery.apk.provenance(obj),object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(),
            target=identity(slot_path),pointer=pointer))
        portrait,=[r for r in data['scripts'] if r['type']=='SkeletonGraphic' and not docs[str(r['nativeFileID'])]['MonoBehaviour']['skeletonDataAsset']['fileID']]
        fields['DyeMaterial']=copy.deepcopy(docs[str(portrait['nativeFileID'])]['MonoBehaviour']['m_Material'])
        self.native_adaptations.append(dict(kind='Current serialized portrait dye material',original=portrait['original'],pointer=fields['DyeMaterial']))
        graphic,=[r for r in data['scripts'] if r['type']=='SkeletonGraphic' and docs[str(r['nativeFileID'])]['MonoBehaviour']['skeletonDataAsset']['fileID']]
        graphic_fields=docs[str(graphic['nativeFileID'])]['MonoBehaviour'];original=self.recovery.fields(self.original(graphic['original']))
        asset=PPtr(**original['skeletonDataAsset'],assetsfile=self.original(graphic['original']).assets_file).deref()
        name=self.recovery.fields(asset)['m_Name'];catalog_path=ROOT/'unity/Assets/Game/Resources/Dungeons/Chests/catalog.json'
        catalog=json.loads(catalog_path.read_bytes());selection,=[r for r in catalog['chests'] if Path(r['source']).stem==name]
        asset_path=ROOT/'unity/Assets/Game/Resources'/(selection['resource']+'.asset')
        graphic_fields['skeletonDataAsset']=dict(fileID=11400000,guid=selection['guid'],type=2)
        material=ROOT/'unity/Assets/Game/Resources/Dungeons/Chests/Materials/SkeletonGraphicDefault.mat'
        graphic_fields['m_Material']=dict(fileID=2100000,guid=guid(Path(str(material)+'.meta')),type=2)
        self.script_guids.update((selection['guid'],graphic_fields['m_Material']['guid']))
        go=docs[str(graphic_fields['m_GameObject']['fileID'])]['GameObject']
        rect,=[r['component']['fileID'] for r in go['m_Component'] if 'RectTransform' in docs[str(r['component']['fileID'])]]
        actor_id=114900000000000000
        if str(actor_id) in docs:raise ValueError('Current native actor file ID collision')
        actor={k:copy.deepcopy(v) for k,v in graphic_fields.items() if k in ('m_ObjectHideFlags','m_CorrespondingSourceObject','m_PrefabInstance','m_PrefabAsset','m_GameObject','m_Enabled','m_EditorHideFlags','m_Name','m_EditorClassIdentifier')}
        actor.update(m_Script=self.scripts['LocalDungeonChestActor'],graphic=dict(fileID=graphic['nativeFileID']),renderRoot=dict(fileID=rect))
        docs[str(actor_id)]=dict(MonoBehaviour=actor);go['m_Component'].append(dict(component=dict(fileID=actor_id)))
        self.native_adaptations.append(dict(kind='Current native chest actor',original=graphic['original'],
            source=self.recovery.apk.provenance(asset),catalog=identity(catalog_path),asset=identity(asset_path),material=identity(material),actor=actor_id,graphic=graphic['nativeFileID']))
        for row in data['scripts']:
            if row['type']=='RawImage':
                source=self.recovery.fields(self.original(row['original']))['m_UVRect']
                docs[str(row['nativeFileID'])]['MonoBehaviour']['m_UVRect']=dict(serializedVersion=2,**source)
                self.native_adaptations.append(dict(kind='Native portrait UV serialization header',original=row['original'],value=source))

    def replace(self,value):
        if isinstance(value,dict) and set(value)=={'class','ns','asm'}:
            if value==dict(**{'class':'StateUIColorConfig','ns':'','asm':'Framework'}):
                return dict(**{'class':'WorldStateUIColorConfig','ns':'Zjcs.Official.WorldUI','asm':'Zjcs.Official.WorldUI'})
            if value==dict(**{'class':'WorldStateUIColorConfig','ns':'Zjcs.Official.WorldUI','asm':'Zjcs.Official.WorldUI'}):return value
        result=super().replace(value)
        if isinstance(result,dict) and 'AnimationClip' in result:
            clip=result['AnimationClip'];key,=[k for k,r in self.proof.items() if r['type']=='AnimationClip' and Path(r['output']).stem==clip['m_Name']]
            source=self.recovery.fields(self.original(key));restored=[]
            for kind in ('m_RotationCurves','m_EulerCurves','m_PositionCurves','m_ScaleCurves','m_FloatCurves','m_PPtrCurves'):
                if len(clip[kind])!=len(source[kind]):raise ValueError('Review current original animation curves: '+clip['m_Name'])
                for index,(a,b) in enumerate(zip(source[kind],clip[kind])):
                    if b['path'] is None and a['path']=='':b['path']='';restored.append(kind+'['+str(index)+'].path')
                    if a['path']!=b['path']:raise ValueError('Current original animation target differs')
            if restored:self.proof[key]['restored_original_empty_curve_paths']=restored
        return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    stage(parser.parse_args().work.resolve(),names=('DailyDungeonEndPanelItem',),folder_name='current-dungeon-player-row',resources=PlayerRowResources,recovered_folder='current-dungeon-player-row-native')
