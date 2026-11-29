"""Stage the complete current ordinary reward row for both local result hosts."""
import argparse
from pathlib import Path
from official_apk import ROOT
from home_native_prefab import register_script
from prepare_current_dungeon_controls import ControlResources,stage


class AwardRowResources(ControlResources):
    def register_scripts(self):
        super().register_scripts()
        register_script(self,'AwardPanelItem',ROOT/'unity/Assets/Game/Runtime/Official/BattleResultUI/AwardPanelItem.cs')

    def replace(self,value):
        result=super().replace(value)
        if isinstance(result,dict):
            for document in result.values():
                if not isinstance(document,dict) or 'AnimationClip' not in document:continue
                clip=document['AnimationClip']
                if clip['m_Name']!='AwardPanelItem_Show':raise ValueError('Review the current award-row animation')
                key,=[key for key,row in self.proof.items() if row['type']=='AnimationClip' and row['output'].endswith('/AwardPanelItem_Show.anim')]
                source=self.recovery.fields(self.original(key));restored=[]
                for kind in ('m_ScaleCurves','m_FloatCurves'):
                    if len(source[kind])!=len(clip[kind]):raise ValueError('Original award-row curve membership differs')
                    for index,(original,converted) in enumerate(zip(source[kind],clip[kind])):
                        if converted['path'] is None and original['path']=='':converted['path']='';restored.append(kind+'['+str(index)+'].path')
                        if converted['path']!=original['path']:raise ValueError('Original award-row curve target differs')
                if restored:self.proof[key]['restored_original_empty_curve_paths']=restored
        return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    stage(parser.parse_args().work.resolve(),names=('AwardPanelItem',),folder_name='current-dungeon-award-row',resources=AwardRowResources,recovered_folder='current-dungeon-result-window-native')
