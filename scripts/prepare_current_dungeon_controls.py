"""Stage current native dungeon tab and constrained-layout controls."""
import argparse
import copy
import json
from pathlib import Path
from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory
from prepare_current_dungeon_route_resources import open_current_recovery
from prepare_current_dungeon_purchase import PurchaseResources
from prepare_current_dungeon_window import native_bytes
from prepare_current_partner_native import documents
from prepare_partner_card_native import guid
from home_native_prefab import register_script,restore_original_empty_values
from UnityPy.classes.PPtr import PPtr

NAMES=('ArenaGroupInfoBtn','TeamInvitePanelTabGroupItem_11')


class ControlResources(PurchaseResources):
    def load(self,source_guid):
        pointer=super().load(source_guid)
        obj=self.objects.get(source_guid)
        if obj is not None and obj.type.name=='AnimatorOverrideController':pointer['type']=2
        return pointer

    def register_scripts(self):
        super().register_scripts()
        for name,path in {
            'LayoutElementClamper':'WorldLayoutElementClamper.cs',
            'UnityEngine.UI.Ext.TabItem':'WorldTabItem.cs',
            'UnityEngine.UI.Ext.TabAnimatorTransition':'WorldTabAnimatorTransition.cs',
        }.items():register_script(self,name,ROOT/'unity/Assets/Game/Runtime/Official/WorldUI'/path)


def stage(work,*,names=NAMES,folder_name='current-dungeon-controls',resources=ControlResources,recovered_folder='current-dungeon-native',resource_folder='Dungeons/UI',dependency_root=None,font_source_bytes=None):
    work=work_directory(work);folder=work/folder_name;folder.mkdir(exist_ok=True)
    recovery,recovered=open_current_recovery(work)
    try:
        if recovered_folder!='current-dungeon-native':
            recovered=json.loads((work/recovered_folder/'source-manifest.json').read_bytes())
            if recovered['manifest']!=recovery.apk.version or recovered['apk_sha256']!=recovery.apk.source.apk_sha256:raise ValueError('Use the current recovered native roots')
        binding=resources(work,recovery=recovery,allow_checkpoint=True)
        images=json.loads((ROOT/'assets/reference/dungeon-ui/current-images-source-manifest.json').read_bytes())
        if images['manifest']!=recovery.apk.version:raise ValueError('Use current native control images')
        sprites={r['identity'].lower():r for r in images['sprites']};used={};prefabs=[];outputs=[]
        font=ROOT/'unity/Assets/Official/Dungeons/Confirmation/LanguageFont.asset';font_guid=guid(Path(str(font)+'.meta'))
        leave=json.loads((ROOT/'assets/reference/dungeon-ui/current-leave-source-manifest.json').read_bytes())
        expected,=[r for r in leave['installed_outputs'] if r['path']==font.relative_to(ROOT).as_posix()]
        raw_font=font.read_bytes()
        if font_source_bytes is None:
            if identity(font)!=expected:raise ValueError('Use the validated native-effect language font')
        else:
            import hashlib
            if hashlib.sha256(font_source_bytes).hexdigest()!=expected['sha256']:
                raise ValueError('Explicit native font source differs from its validated receipt')
            # Read binding fields from the verified source. Preserve transient
            # material effects in the live asset; reject changed font or atlas data.
            original_font=documents(font_source_bytes.decode('utf-8-sig'))
            live_font=documents(raw_font.decode('utf-8-sig'))
            if ({key:value for key,value in original_font.items() if 'Material' not in value}
                    !={key:value for key,value in live_font.items() if 'Material' not in value}):
                raise ValueError('The live native font definition or atlas differs from its validated source')
            raw_font=font_source_bytes
        font_data,=[r['MonoBehaviour'] for r in documents(raw_font.decode('utf-8-sig')).values() if 'MonoBehaviour' in r]
        def write(relative,raw):
            target=ROOT/relative;staged=folder/'staged'/relative;staged.parent.mkdir(parents=True,exist_ok=True);staged.write_bytes(raw)
            outputs.append(dict(path=relative,previous=identity(target) if target.is_file() else None,staged=identity(staged)))
        for name in names:
            selected,=[r for r in recovered['prefabs'] if r['name']==name];path=work/recovered_folder/selected['output']
            if identity(path)['sha256']!=selected['output_sha256']:raise ValueError('Current native control changed: '+name)
            data=json.loads(path.read_bytes());docs=copy.deepcopy(data['documents']);restored=[]
            text_materials={docs[str(r['nativeFileID'])]['MonoBehaviour']['m_sharedMaterial'].get('guid') for r in data['scripts'] if r['type']=='TextMeshProUGUI'}
            for key,pointer in data['external'].items():
                obj=binding.original(key);binding.objects[pointer['guid']]=obj
                if key.lower() in sprites:
                    row=sprites[key.lower()]
                    if identity(ROOT/row['path'])['sha256']!=row['sha256']:raise ValueError('Current control sprite changed')
                    binding.redirects[pointer['guid']]=dict(fileID=21300000,guid=row['guid'],type=2);used[key]=identity(ROOT/row['path'])
                elif obj.type.name=='MonoBehaviour' and PPtr(**recovery.fields(obj)['m_Script'],assetsfile=obj.assets_file).deref().read(check_read=False).m_ClassName=='TMP_FontAsset':
                    binding.redirects[pointer['guid']]=dict(fileID=11400000,guid=font_guid,type=2)
                elif obj.type.name=='Material' and pointer['guid'] in text_materials:
                    binding.redirects[pointer['guid']]=dict(font_data['material'],guid=font_guid,type=2)
                if pointer['guid'] in binding.redirects:binding.script_guids.add(binding.redirects[pointer['guid']]['guid'])
            for key,file_id in data['objectMap'].items():
                obj=binding.original(key);binding.learn(recovery.fields(obj),next(iter(docs[str(file_id)].values())),obj)
            missing=sorted({'.'.join(filter(None,(row['namespace'],row['type'])))for row in data['scripts']}-binding.scripts.keys())
            if missing:raise ValueError('Port current control components: '+', '.join(missing))
            for row in data['scripts']:
                fields=docs[str(row['nativeFileID'])]['MonoBehaviour'];changes=restore_original_empty_values(recovery.fields(binding.original(row['original'])),fields)
                if changes:restored.append(dict(original=row['original'],fields=changes))
                full='.'.join(filter(None,(row['namespace'],row['type'])))
                if full not in binding.scripts:raise ValueError('Port current control component: '+full)
                fields['m_Script']=binding.scripts[full]
            if hasattr(binding,'prepare_documents'):binding.prepare_documents(docs,data)
            binding.script_guids.add(font_guid);converted=binding.replace(docs)
            prefab='unity/Assets/Game/Resources/'+resource_folder+'/'+name+'.prefab'
            meta=ROOT/(prefab+'.meta')
            if not meta.is_file():meta=ROOT/('unity/Assets/Game/Resources/Dungeons/UI/884_156692/'+name+'.prefab.meta')
            if not meta.is_file() and name=='AwardPanelItem':meta=ROOT/'unity/Assets/Game/Resources/Dungeons/UI/884_156692/Native/Prefabs/UI/Award/AwardPanelItem.prefab.meta'
            if not meta.is_file() and name=='ItemIcon':meta=ROOT/'unity/Assets/Game/Resources/Dungeons/UI/884_156692/Native/Prefabs/UI/Item/ItemIcon.prefab.meta'
            if not meta.is_file() and name=='ItemAwardIcon':meta=ROOT/'unity/Assets/Game/Resources/Dungeons/UI/884_156692/Native/Prefabs/UI/Item/ItemAwardIcon.prefab.meta'
            if not meta.is_file() and name=='DailyDungeonEndPanelItem':meta=ROOT/'unity/Assets/Game/Resources/Dungeons/UI/884_156692/Native/Prefabs/UI/DailyDungeon/DailyDungeonEndPanelItem.prefab.meta'
            if meta.is_file():metadata=meta.read_bytes()
            elif hasattr(binding,'new_prefab_metadata'):metadata=binding.new_prefab_metadata(name,data)
            else:raise ValueError('Provide the original prefab metadata or an explicit native-subtree container identity: '+name)
            write(prefab,native_bytes(converted));write(prefab+'.meta',metadata)
            prefabs.append(dict(name=name,source=identity(path),selection=selected,documents=len(converted),
                transforms=sum(next(iter(r)) in ('Transform','RectTransform') for r in converted.values()),restorations=restored))
            print('Staged current native control:',name,len(converted),'documents.',flush=True)
        cursor=0
        while cursor<len(binding.queue):
            item=binding.queue[cursor][2];cursor+=1
            if isinstance(item,dict):binding.replace(item)
        for relative,token,item in binding.queue:
            raw=native_bytes(binding.replace(item)) if isinstance(item,dict) else item
            family=None if dependency_root else {'current-dungeon-controls':'Controls',
                    'current-dungeon-difficulty-tabs':'DifficultyTabs',
                    'current-dungeon-arena-rating':'ArenaRating',
                    'current-dungeon-reward-slot':'RewardSlot',
                    'current-dungeon-award-row':'AwardRow',
                    'current-dungeon-item-icon':'ItemIcon',
                    'current-dungeon-item-award':'ItemAward',
                    'current-dungeon-player-row':'PlayerRow',
                    'current-dungeon-claim':'Claim',
                    'current-dungeon-result-window':'ResultWindow'}[folder_name]
            target=(dependency_root or 'unity/Assets/Official/Dungeons/'+family)+'/'+relative.as_posix();write(target,raw)
            kind,={r['type'] for r in binding.proof.values() if r.get('guid')==token}
            file_id={'Material':2100000,'Mesh':4300000,'Shader':4800000,'AnimationClip':7400000,'MonoBehaviour':11400000,'Texture2D':2800000,'Sprite':21300000,'TextAsset':4900000,'AnimatorController':9100000,'AnimatorOverrideController':22100000,'TipDotGraphConditionNode':11400000}.get(kind)
            if file_id is None and isinstance(item,dict) and len(item)==1:
                root_id,root=next(iter(item.items()))
                if int(root_id)==11400000 and set(root)=={'MonoBehaviour'} and root['MonoBehaviour'].get('m_GameObject')=={'fileID':0}:
                    file_id=11400000
            if file_id is None:raise ValueError('Declare current control importer: '+kind)
            importer='ShaderImporter:\n  externalObjects: {}\n' if kind=='Shader' else 'NativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: '+str(file_id)+'\n'
            write(target+'.meta',('fileFormatVersion: 2\nguid: '+token+'\n'+importer).encode())
        if binding.audio_outputs:
            if not dependency_root:raise ValueError('Declare the shared control audio destination')
            for relative,(token,raw)in binding.audio_outputs.items():
                target=dependency_root+'/'+relative.as_posix();write(target,raw)
                write(target+'.meta',('fileFormatVersion: 2\nguid: '+token+'\nAudioImporter:\n  externalObjects: {}\n  serializedVersion: 7\n  defaultSettings:\n    loadType: 0\n    sampleRateSetting: 0\n    compressionFormat: 0\n    quality: 1\n  forceToMono: 0\n  normalize: 0\n  preloadAudioData: 1\n  loadInBackground: 0\n  ambisonic: 0\n  3D: 0\n').encode())
        proof=dict(manifest=recovery.apk.version,apk_sha256=recovery.apk.source.apk_sha256,prefabs=prefabs,generator=identity(Path(__file__).resolve()),
            binding_generator=identity(Path(__import__(resources.__module__).__file__).resolve()),
            images=list(used.values()),language_font=expected,outputs=outputs,runtime_scripts=binding.script_sources,dependencies=binding.proof,native_inputs=binding.inputs,
            native_adaptations=getattr(binding,'native_adaptations',[]),audio=binding.audio_proof,
            scope='Complete current native tab and layout controls staged against existing official ports. Native import, selection/animation, layout bounds and rendering remain to be validated before installation.')
        (folder/'source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print('Staged current native controls:',len(prefabs),'prefabs;',len(binding.queue),'dependencies.',flush=True)
    finally:recovery.apk.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);stage(parser.parse_args().work.resolve())
