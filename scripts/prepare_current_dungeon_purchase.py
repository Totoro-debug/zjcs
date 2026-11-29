"""Stage the current native count-purchase dialog for the local purchase host."""
import argparse
import copy
import json
from pathlib import Path
from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory
from prepare_current_dungeon_route_resources import open_current_recovery
from prepare_current_dungeon_leave import LeaveResources
from prepare_current_dungeon_window import native_bytes
from prepare_current_partner_native import documents
from prepare_partner_card_native import guid
from home_native_prefab import register_script,restore_original_empty_values
from UnityPy.classes.PPtr import PPtr


class PurchaseResources(LeaveResources):
    def register_scripts(self):
        super().register_scripts()
        for name,path in {
            'BgDialogElement':'Official/WorldUI/WorldBgDialogElement.cs',
            'DailyDungeonBuyCountDialog':'Presentation/Home/OfficialDungeonPurchaseView.cs',
            'PlayerCostMoneyContent':'Official/HomeCurrencyWindowsUI/PlayerCostMoneyContent.cs',
            'SetCountSlider':'Official/HomeCountControlsUI/SetCountSlider.cs',
            'LongTouch':'Official/HomeCountControlsUI/LongTouch.cs',
            'MirrorImage':'Official/WorldUI/MirrorImage.cs',
        }.items():register_script(self,name,ROOT/'unity/Assets/Game/Runtime'/path)


def stage(work):
    work=work_directory(work);folder=work/'current-dungeon-purchase';folder.mkdir(exist_ok=True)
    recovery,recovered=open_current_recovery(work)
    try:
        binding=PurchaseResources(work,recovery=recovery,allow_checkpoint=True)
        selected,=[r for r in recovered['prefabs'] if r['name']=='DailyDungeonBuyCountDialog']
        path=work/'current-dungeon-native'/selected['output']
        if identity(path)['sha256']!=selected['output_sha256']:raise ValueError('Current native purchase dialog changed')
        data=json.loads(path.read_bytes());docs=copy.deepcopy(data['documents'])
        images=json.loads((ROOT/'assets/reference/dungeon-ui/current-images-source-manifest.json').read_bytes())
        if images['manifest']!=recovery.apk.version:raise ValueError('Use current purchase images')
        sprites={r['identity'].lower():r for r in images['sprites']};used=[]
        font=ROOT/'unity/Assets/Official/Dungeons/Confirmation/LanguageFont.asset';font_guid=guid(Path(str(font)+'.meta'))
        leave=json.loads((ROOT/'assets/reference/dungeon-ui/current-leave-source-manifest.json').read_bytes())
        expected,=[r for r in leave['installed_outputs'] if r['path']==font.relative_to(ROOT).as_posix()]
        if identity(font)!=expected:raise ValueError('Use the validated native-effect language font')
        font_data,=[r['MonoBehaviour'] for r in documents(font.read_text('utf-8-sig')).values() if 'MonoBehaviour' in r]
        text_materials={docs[str(r['nativeFileID'])]['MonoBehaviour']['m_sharedMaterial'].get('guid') for r in data['scripts'] if r['type']=='TextMeshProUGUI'}
        for key,pointer in data['external'].items():
            obj=binding.original(key);binding.objects[pointer['guid']]=obj
            if key.lower() in sprites:
                row=sprites[key.lower()]
                if identity(ROOT/row['path'])['sha256']!=row['sha256']:raise ValueError('Current purchase image changed')
                binding.redirects[pointer['guid']]=dict(fileID=21300000,guid=row['guid'],type=2);used.append(identity(ROOT/row['path']))
            elif obj.type.name=='MonoBehaviour' and PPtr(**recovery.fields(obj)['m_Script'],assetsfile=obj.assets_file).deref().read(check_read=False).m_ClassName=='TMP_FontAsset':
                binding.redirects[pointer['guid']]=dict(fileID=11400000,guid=font_guid,type=2)
            elif obj.type.name=='Material' and pointer['guid'] in text_materials:
                binding.redirects[pointer['guid']]=dict(font_data['material'],guid=font_guid,type=2)
            if pointer['guid'] in binding.redirects:binding.script_guids.add(binding.redirects[pointer['guid']]['guid'])
        for key,file_id in data['objectMap'].items():
            obj=binding.original(key);binding.learn(recovery.fields(obj),next(iter(docs[str(file_id)].values())),obj)
        restored=[]
        for row in data['scripts']:
            fields=docs[str(row['nativeFileID'])]['MonoBehaviour'];changes=restore_original_empty_values(recovery.fields(binding.original(row['original'])),fields)
            if changes:restored.append(dict(original=row['original'],fields=changes))
            full='.'.join(filter(None,(row['namespace'],row['type'])))
            if full not in binding.scripts:raise ValueError('Port current purchase component: '+full)
            fields['m_Script']=binding.scripts[full]
            if row['type']=='DailyDungeonBuyCountDialog':fields['LanguageFont']=dict(fileID=11400000,guid=font_guid,type=2)
        binding.script_guids.add(font_guid);converted=binding.replace(docs);cursor=0
        while cursor<len(binding.queue):
            item=binding.queue[cursor][2];cursor+=1
            if isinstance(item,dict):binding.replace(item)
        outputs=[]
        def write(relative,raw):
            target=ROOT/relative;staged=folder/'staged'/relative;staged.parent.mkdir(parents=True,exist_ok=True);staged.write_bytes(raw)
            outputs.append(dict(path=relative,previous=identity(target) if target.is_file() else None,staged=identity(staged)))
        prefab='unity/Assets/Game/Resources/Dungeons/UI/DailyDungeonBuyCountDialog.prefab'
        write(prefab,native_bytes(converted));write(prefab+'.meta',(ROOT/(prefab+'.meta')).read_bytes())
        for relative,token,item in binding.queue:
            raw=native_bytes(binding.replace(item)) if isinstance(item,dict) else item;target='unity/Assets/Official/Dungeons/Purchase/'+relative.as_posix();write(target,raw)
            kind,={r['type'] for r in binding.proof.values() if r.get('guid')==token}
            file_id={'Material':2100000,'Shader':4800000,'AnimationClip':7400000,'MonoBehaviour':11400000,'Texture2D':2800000,'Sprite':21300000,'AnimatorController':9100000}.get(kind)
            if file_id is None:raise ValueError('Declare current purchase importer: '+kind)
            importer='ShaderImporter:\n  externalObjects: {}\n' if kind=='Shader' else 'NativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: '+str(file_id)+'\n'
            write(target+'.meta',('fileFormatVersion: 2\nguid: '+token+'\n'+importer).encode())
        proof=dict(manifest=recovery.apk.version,apk_sha256=recovery.apk.source.apk_sha256,source=identity(path),selection=selected,generator=identity(Path(__file__).resolve()),
            images=used,language_font=identity(font),outputs=outputs,runtime_scripts=binding.script_sources,dependencies=binding.proof,native_inputs=binding.inputs,restorations=restored,
            scope='Complete current native purchase hierarchy staged for the existing local purchase host. Native quantity control, currency cost content and local purchase transaction remain to be validated before installation.')
        (folder/'source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print('Staged current native purchase dialog:',len(converted),'documents;',len(binding.queue),'dependencies.',flush=True)
    finally:recovery.apk.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);stage(parser.parse_args().work.resolve())
