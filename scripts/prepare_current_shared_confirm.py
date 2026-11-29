"""Stage the complete current confirmation dialog at its shared resource address."""
import argparse
import json
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from npc_travel_language import language
from prepare_current_battle_hud import identity
from home_native_prefab import register_script
from prepare_current_dungeon_controls import ControlResources,stage


class SharedConfirmResources(ControlResources):
    def register_scripts(self):
        super().register_scripts()
        for name,path in {
            'ConfirmDialog':'Official/WorldUI/WorldConfirmDialog.cs',
            'AutoAlignForSingleMultiLineText':'Official/WorldUI/WorldAutoAlignForSingleMultiLineText.cs',
            'AutoAlignForSingleMultiLineTextContent':'Official/WorldUI/WorldAutoAlignForSingleMultiLineTextContent.cs',
            'ShowRemainTimeInfo':'Official/WorldUI/WorldShowRemainTimeInfo.cs',
            'LockMaskWithTime':'Official/WorldUI/WorldLockMaskWithTime.cs',
            'HyperLinkClickListener':'Official/ProfessionUI/HyperLinkClickListener.cs',
            'StoryNodeRegister':'Official/ProfessionUI/StoryNodeRegister.cs',
            'ButtonSound':'Official/WorldUI/WorldButtonSound.cs',
            'PopupWindowSound':'Official/WorldUI/WorldPopupWindowSound.cs',
        }.items():register_script(self,name,ROOT/'unity/Assets/Game/Runtime'/path)

    def prepare_documents(self,docs,data):
        self.native_adaptations=[]
        for row in data['scripts']:
            fields=('ClickEvent',)if row['type']=='ButtonSound'else('ShowSound','HideSound')if row['type']=='PopupWindowSound'else()
            if not fields:continue
            owner=self.original(row['original']);original=self.recovery.fields(owner)
            target=docs[str(row['nativeFileID'])]['MonoBehaviour']
            for field in fields:
                pointer=self.sound(original[field],owner);target[field]=pointer
                self.native_adaptations.append(dict(original=row['original'],field=field,pointer=pointer,
                    operation='Resolve the original event to verified local PCM; preserve the shared UI sound posting callback.'))

    def new_prefab_metadata(self,name,data):
        if name!='ConfirmDialog':raise ValueError('Select the original shared confirmation root')
        return (ROOT/'unity/Assets/Official/Partners/UI/Confirm/ConfirmDialog.prefab.meta').read_bytes()


def stage_language(work):
    folder=work/'current-shared-confirm';path=folder/'source-manifest.json';proof=json.loads(path.read_bytes())
    old=ROOT/'unity/Assets/Official/UI/Confirmation/texts.json'
    if not old.is_file():old=ROOT/'unity/Assets/Official/Partners/UI/Confirm/partner-confirm-texts.json'
    keys={row['key']for row in json.loads(old.read_bytes())['texts']}
    native=json.loads((work/'current-shared-confirm-native/ConfirmDialog.json').read_bytes())
    keys.update(native['documents'][str(row['nativeFileID'])]['MonoBehaviour']['myKey']for row in native['scripts']if row['type']=='MultiLanguageText')
    keys.discard('');keys.discard(None);texts,inputs=language(keys,OfficialSource())
    missing=keys-texts.keys()
    if missing-{'{0}'}:raise ValueError('Recover the current confirmation language entries: '+repr(missing))
    for key in missing:texts[key]=key
    relative='unity/Assets/Official/UI/Confirmation/texts.json'
    raw=(json.dumps(dict(manifest=proof['manifest'],texts=[dict(key=key,text=texts[key])for key in sorted(keys)]),ensure_ascii=False,indent=2)+'\n').encode()
    for name,payload in ((relative,raw),(relative+'.meta',Path(str(old)+'.meta').read_bytes())):
        target=ROOT/name;staged=folder/'staged'/name;staged.parent.mkdir(parents=True,exist_ok=True);staged.write_bytes(payload)
        proof['outputs'].append(dict(path=name,previous=identity(target)if target.is_file()else None,staged=identity(staged)))
    proof['language']=dict(inputs=inputs,literal_fallback=sorted(missing),previous=identity(old))
    path.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);args=parser.parse_args()
    stage(args.work.resolve(),names=('ConfirmDialog',),folder_name='current-shared-confirm',resources=SharedConfirmResources,
        recovered_folder='current-shared-confirm-native',resource_folder='UI',dependency_root='unity/Assets/Official/UI/Confirmation')
    stage_language(args.work.resolve())
