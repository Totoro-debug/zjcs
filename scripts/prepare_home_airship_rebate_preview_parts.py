"""Bind complete original UI weapon parts to the verified shared formal weapon model."""
import argparse
import hashlib
import json
import shutil
import uuid
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from home_native_prefab import register_script
from prepare_partner_card_native import guid
from prepare_current_battle_hud import identity
from prepare_current_dungeon_window import native_bytes
from prepare_home_airship_rebate_confirmation import RebateConfirmationResources,open_selected_recovery,transfer
import prepare_current_dungeon_controls as controls

FOLDER='native-rebate-preview-part-assets'
RECOVERED='native-rebate-preview-parts'
NAMES=('pWeapon_100_G_007_UI_Integrated','pWeapon_200_G_007_UI_Integrated')
MODEL_PROOF=ROOT/'assets/reference/current-weapon-shared-model-source-manifest.json'
MODEL=ROOT/'unity/Assets/Official/ProfessionUI/WeaponResources/primary-weapon-skeleton.asset'

class PartResources(RebateConfirmationResources):
    output_folder=FOLDER
    def register_scripts(self):
        super().register_scripts()
        for name,path in {
            'AppearanceSkeletonPart':'Official/ProfessionUI/AppearanceSkeletonPart.cs',
            'SkeletonGraphicFollower':'Official/ProfessionUI/SkeletonGraphicFollower.cs',
            'AppearanceSystem.AppearanceUILite':'Official/ProfessionUI/AppearanceUILite.cs',
            'Spine.Unity.SkeletonGraphic':'Offline/ProfessionUI/ProfessionNativeUiGraphic.cs',
            'UIParticleFlipFix':'Official/ActivityRankUI/UIParticleFlipFix.cs',
        }.items():register_script(self,name,ROOT/'unity/Assets/Game/Runtime'/path)
    def prepare_documents(self,docs,data):
        super().prepare_documents(docs,data)
        proof=json.loads(MODEL_PROOF.read_bytes())
        if proof['manifest']!=self.recovery.apk.version:raise ValueError('Use the fixed shared weapon source')
        for row in proof['outputs']:
            if identity(ROOT/row['path'])['sha256']!=row['sha256']:raise ValueError('Shared weapon payload changed')
        for script in data['scripts']:
            if script['type']!='SkeletonGraphic':continue
            pointer=docs[str(script['nativeFileID'])]['MonoBehaviour']['skeletonDataAsset']
            key,= [key for key,value in data['external'].items() if value==pointer]
            obj=self.objects[pointer['guid']]
            matches=[row for row in proof['originals'] if row['cab'].lower()+':'+row['source']['path_id']==key.lower()]
            if len(matches)!=1 or hashlib.sha256(obj.get_raw_data()).hexdigest()!=matches[0]['object_sha256']:
                raise ValueError('UI part must use the exact recovered formal weapon skeleton')
            target=guid(Path(str(MODEL)+'.meta'))
            self.redirects[pointer['guid']]=dict(fileID=11400000,guid=target,type=2)
            self.script_guids.add(target)

def stage(work):
    work=controls.work_directory(work)
    recovery,recovered=open_selected_recovery(work,RECOVERED)
    controls.open_current_recovery=lambda _:(recovery,recovered)
    font_proof=json.loads((ROOT/'assets/reference/dungeon-ui/current-leave-source-manifest.json').read_bytes())
    row,=[row for row in font_proof['installed_outputs'] if row['path'].endswith('/Confirmation/LanguageFont.asset')]
    font=(ROOT/row['path']).read_bytes()
    if hashlib.sha256(font).hexdigest()!=row['sha256']:
        import subprocess
        directory=Path(subprocess.check_output(['git','rev-parse','--absolute-git-dir'],cwd=ROOT,text=True).strip())
        digest=row['sha256'];font=(directory/'lfs/objects'/digest[:2]/digest[2:4]/digest).read_bytes()
    controls.stage(work,names=NAMES,folder_name=FOLDER,resources=PartResources,recovered_folder=RECOVERED,
        resource_folder='HomeAirship/Rebate/Parts',dependency_root='unity/Assets/Official/Home/Airship/Rebate/Parts',font_source_bytes=font)
    folder=work/FOLDER;path=folder/'source-manifest.json';proof=json.loads(path.read_bytes())
    entries=[]
    for name in NAMES:
        relative='unity/Assets/Game/Resources/HomeAirship/Rebate/Parts/'+name+'.prefab'
        token=guid(folder/'staged'/(relative+'.meta'))
        skin=name.removesuffix('_UI_Integrated')
        entries.append(dict(Path='Appearance/PlayerPart/'+skin+'/'+name,AssetGuid=token,Asset=dict(fileID=100100000,guid=token,type=3)))
        # Native root file IDs remain those of the source, rather than a generated prefab root ID.
        data=json.loads((work/RECOVERED/(name+'.json')).read_bytes())
        entries[-1]['Asset']['fileID']=next(int(key) for key,value in data['documents'].items()
            if 'GameObject' in value and value['GameObject']['m_Name']==name)
    relative='unity/Assets/Game/Resources/HomeAirship/Rebate/preview-part-catalog.asset'
    script=guid(ROOT/'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs.meta')
    payload=native_bytes({'11400000':dict(MonoBehaviour=dict(m_ObjectHideFlags=0,m_CorrespondingSourceObject=dict(fileID=0),
        m_PrefabInstance=dict(fileID=0),m_PrefabAsset=dict(fileID=0),m_GameObject=dict(fileID=0),m_Enabled=1,m_EditorHideFlags=0,
        m_Script=dict(fileID=11500000,guid=script,type=3),m_Name='Original rebate preview weapon parts',m_EditorClassIdentifier='',Entries=entries))})
    for target,raw in ((relative,payload),(relative+'.meta',('fileFormatVersion: 2\nguid: '+uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:'+relative).hex+
        '\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 11400000\n').encode())):
        staged=folder/'staged'/target;staged.parent.mkdir(parents=True,exist_ok=True);staged.write_bytes(raw)
        proof['outputs'].append(dict(path=target,previous=None,staged=identity(staged)))
    proof['shared_model']=identity(MODEL_PROOF)
    proof['scope']='Complete original UI parts staged with the exact existing formal weapon skeleton. Rendering, follower, native part rental and cleanup require actual rebate preview validation.'
    path.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

def transfer_parts(work,project):
    proof=json.loads(MODEL_PROOF.read_bytes())
    for row in proof['outputs']:
        original=ROOT/row['path']
        if identity(original)['sha256']!=row['sha256']:raise ValueError('Shared weapon changed')
        target=project/original.relative_to(ROOT/'unity');target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(original,target);shutil.copyfile(Path(str(original)+'.meta'),Path(str(target)+'.meta'))
    transfer(work,project,folder_name=FOLDER)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--project',type=Path)
    args=parser.parse_args()
    if args.project:transfer_parts(args.work.resolve(),args.project.resolve())
    else:stage(args.work.resolve())
