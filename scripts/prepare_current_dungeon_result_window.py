"""Stage the complete current settlement window with verified generic dependencies."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid
from official_apk import ROOT
from home_native_prefab import register_script
from prepare_current_battle_hud import identity
from prepare_current_dungeon_claim import ClaimResources
from prepare_current_dungeon_controls import stage
from prepare_current_partner_native import identity as object_identity,documents
from prepare_partner_card_native import guid
from UnityPy.classes.PPtr import PPtr


class ResultWindowResources(ClaimResources):
    def new_prefab_metadata(self,name,data):
        if name!='GameEndPanelDailyDungeon':return super().new_prefab_metadata(name,data)
        previous=ROOT/'unity/Assets/Game/Resources/Dungeons/UI/884_156692/Native/Prefabs/UI/Fight/GameEndPanelDailyDungeon.prefab.meta'
        current=ROOT/'unity/Assets/Game/Resources/Dungeons/UI/GameEndPanelDailyDungeon.prefab.meta'
        return (previous if previous.is_file() else current).read_bytes()

    def register_scripts(self):
        super().register_scripts();base=ROOT/'unity/Assets/Game/Runtime'
        for name,path in {
            'GameEndPanelDailyDungeon':'Presentation/Home/DailyDungeonResultPanelAdapter.cs',
            'GameEndPanelBase':'Official/BattleResultUI/GameEndPanelBase.cs',
            'AwardContent':'Official/DungeonSettlementUI/DailyDungeonAwardContent.cs',
            'AwardLoopScrollRect':'Official/BattleResultUI/AwardLoopScrollRect.cs',
            'EndPanelAnimEventReceiver':'Official/BattleResultUI/EndPanelAnimEventReceiver.cs',
            'MePlayerItemUI':'Official/ProfessionUI/MePlayerItemUI.cs',
            'StoryNodeRegister':'Official/StoryNodes/StoryNodeRegister.cs',
            'UIMesh':'Official/WorldUI/UIMesh.cs',
            'PopupWindowBgmController':'Official/WorldWindowBgm/PopupWindowBgmController.cs',
            'NativeWindowBgmEventReference':'Official/Wwise/API/Runtime/WwiseTypes/WwiseObjects/WwiseEventReference.cs',
        }.items():register_script(self,name,base/path)

    def prepare_documents(self,docs,data):
        self.native_adaptations=[];self.music_guids=set()
        base=ROOT/'assets/reference/dungeon-ui';effects=json.loads((base/'current-effects-source-manifest.json').read_bytes())
        rows={row['selection']['originalRoot'].lower():row for row in effects['prefabs']}
        player_path=ROOT/'unity/Assets/Game/Resources/Dungeons/UI/DailyDungeonEndPanelItem.prefab'
        player=json.loads((self.work/'current-dungeon-player-row-native/DailyDungeonEndPanelItem.json').read_bytes())
        original_player,=[key.lower()for key,value in player['objectMap'].items()if int(value)==int(player['root'])]
        if not player_path.is_file():raise ValueError('Install the current native player row first')
        common={original_player:(player_path,player['root'])}
        for name in ('AwardPanelItem','ItemAwardIcon','ItemIcon'):
            recovered=json.loads((self.work/'current-dungeon-result-window-native'/(name+'.json')).read_bytes())
            original,=[key.lower()for key,value in recovered['objectMap'].items()if int(value)==int(recovered['root'])]
            target_path=ROOT/'unity/Assets/Game/Resources/Dungeons/UI'/(name+'.prefab')
            if not target_path.is_file():raise ValueError('Install the current common reward prefab first: '+name)
            common[original]=(target_path,recovered['root'])
        for key,pointer in data['external'].items():
            if key.lower()in common:
                target_path,file_id=common[key.lower()]
                target=dict(fileID=file_id,guid=guid(Path(str(target_path)+'.meta')),type=3)
                self.redirects[pointer['guid']]=target;self.script_guids.add(target['guid'])
                self.native_adaptations.append(dict(kind='Current native shared prefab',original=key,target=identity(target_path),pointer=target))
            elif key.lower()in rows:
                row=rows[key.lower()];obj=self.original(key)
                if hashlib.sha256(obj.get_raw_data()).hexdigest()!=row['object_sha256']:raise ValueError('Current result effect identity differs')
                target_path=ROOT/'unity/Assets/Game/Resources'/(row['resource']+'.prefab')
                target=dict(fileID=row['root'],guid=row['guid'],type=3)
                self.redirects[pointer['guid']]=target;self.script_guids.add(target['guid'])
                self.native_adaptations.append(dict(kind='Current native quality-change effect',original=key,target=identity(target_path),pointer=target))
        for row in data['scripts']:
            if row['type']=='PopupWindowBgmController':
                fields=docs[str(row['nativeFileID'])]['MonoBehaviour']['mBgmConfig']
                self.music_guids.update(value['WwiseObjectReference']['guid']for value in fields.values()if value['WwiseObjectReference']['fileID'])

    def load(self,source_guid):
        if source_guid in self.redirects:return self.redirects[source_guid]
        if source_guid not in getattr(self,'music_guids',()):
            try:return super().load(source_guid)
            except ValueError as error:
                obj=self.objects.get(source_guid)
                raise ValueError('Current window dependency '+source_guid+' '+str(obj.type.name if obj else None)+': '+str(error))from error
        obj=self.objects[source_guid];source=self.recovery.fields(obj)
        script=PPtr(**source['m_Script'],assetsfile=obj.assets_file).deref().read(check_read=False)
        if script.m_ClassName!='WwiseEventReference':raise ValueError('Preserve the original typed BGM event reference')
        token=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-result-window-bgm:'+source_guid).hex
        relative=Path('WindowMusicEvents')/(str(source['id'])+'.asset')
        fields=dict(m_ObjectHideFlags=0,m_CorrespondingSourceObject=dict(fileID=0),m_PrefabInstance=dict(fileID=0),m_PrefabAsset=dict(fileID=0),
            m_GameObject=dict(fileID=0),m_Enabled=1,m_EditorHideFlags=0,m_Script=self.scripts['NativeWindowBgmEventReference'],
            m_Name=source['m_Name'],m_EditorClassIdentifier='',objectName=source['objectName'],id=source['id'],guid=source['guid'])
        target=dict(fileID=11400000,guid=token,type=2);self.redirects[source_guid]=target;self.script_guids.add(token)
        self.queue.append((relative,token,{11400000:dict(MonoBehaviour=fields)}))
        self.proof[object_identity(obj)]=dict(source=self.recovery.apk.provenance(obj),type='MonoBehaviour',
            original_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(),output=relative.as_posix(),guid=token,
            event=dict(objectName=source['objectName'],id=source['id'],guid=source['guid']))
        return target


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);args=parser.parse_args()
    stage(args.work.resolve(),names=('GameEndPanelDailyDungeon',),folder_name='current-dungeon-result-window',resources=ResultWindowResources,recovered_folder='current-dungeon-result-window-native')
