"""Stage the current confirmation hierarchy for the existing local route-leave host."""
import argparse
import copy
import json
import re
import uuid
from pathlib import Path
from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory
from prepare_current_dungeon_route_resources import open_current_recovery
from prepare_current_dungeon_window import WindowResources,native_bytes
from prepare_current_partner_native import documents
from prepare_partner_card_native import guid
from home_native_prefab import register_script,restore_original_empty_values
from UnityPy.classes.PPtr import PPtr


class LeaveResources(WindowResources):
    def register_scripts(self):
        super().register_scripts()
        runtime=ROOT/'unity/Assets/Game/Runtime'
        for name,path in {
            'CountRedDotImage':'Official/WorldUI/WorldCountRedDotImage.cs',
            'TopBarHandler':'Official/ProfessionUI/TopBarHandler.cs',
            'PopupWindowSound':'Official/ProfessionUI/PopupWindowSound.cs',
            'UGUIJszx.VerticalLayoutGroupJSZX':'Official/WorldUI/VerticalLayoutGroupJSZX.cs',
            'LocalDungeonLeaveView':'Presentation/World/OfficialDungeonLeaveView.cs',
        }.items():register_script(self,name,runtime/path)


def stage(work):
    work=work_directory(work);folder=work/'current-dungeon-leave';folder.mkdir(exist_ok=True)
    recovery,recovered=open_current_recovery(work)
    try:
        binding=LeaveResources(work,recovery=recovery,allow_checkpoint=True)
        selected,=[r for r in recovered['prefabs'] if r['name']=='DailyDungeonConfirmEnterPanel']
        path=work/'current-dungeon-native'/selected['output']
        if identity(path)['sha256']!=selected['output_sha256']:raise ValueError('Current native confirmation changed')
        data=json.loads(path.read_bytes());docs=copy.deepcopy(data['documents'])
        images=json.loads((ROOT/'assets/reference/dungeon-ui/current-images-source-manifest.json').read_bytes())
        if images['manifest']!=recovery.apk.version:raise ValueError('Use current native confirmation images')
        sprites={r['identity'].lower():r for r in images['sprites']};used=[]
        font=ROOT/'unity/Assets/Game/Resources/Combat/FZY4K-Dynamic.asset'
        font_guid=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-native-ui:language-font').hex
        font_docs=documents(font.read_text('utf-8-sig'))
        font_data,=[r['MonoBehaviour'] for r in font_docs.values() if 'MonoBehaviour' in r]
        text_materials={docs[str(r['nativeFileID'])]['MonoBehaviour']['m_sharedMaterial'].get('guid')
            for r in data['scripts'] if r['type']=='TextMeshProUGUI'}
        native_text_shader=None
        for key,pointer in data['external'].items():
            obj=binding.original(key);binding.objects[pointer['guid']]=obj
            if key.lower() in sprites:
                row=sprites[key.lower()]
                if identity(ROOT/row['path'])['sha256']!=row['sha256']:raise ValueError('Current leave image changed')
                binding.redirects[pointer['guid']]=dict(fileID=21300000,guid=row['guid'],type=2);used.append(identity(ROOT/row['path']))
            elif obj.type.name=='MonoBehaviour' and PPtr(**recovery.fields(obj)['m_Script'],assetsfile=obj.assets_file).deref().read(check_read=False).m_ClassName=='TMP_FontAsset':
                binding.redirects[pointer['guid']]=dict(fileID=11400000,guid=font_guid,type=2)
            elif obj.type.name=='Material' and pointer['guid'] in text_materials:
                original_shader=PPtr(**recovery.fields(obj)['m_Shader'],assetsfile=obj.assets_file).deref()
                if original_shader.read(check_read=False).m_ParsedForm.m_Name!='Hidden/JSZX/TextMeshPro':raise ValueError('Review the original confirmation text shader')
                native_material=documents(binding.native_path(pointer['guid'],obj).read_text('utf-8-sig'))
                material,=[r['Material'] for r in native_material.values() if 'Material' in r]
                shader_guid=material['m_Shader']['guid'];binding.objects[shader_guid]=original_shader
                shader=binding.load(shader_guid)
                if native_text_shader is not None and shader!=native_text_shader:raise ValueError('Review multiple original UI text shaders')
                native_text_shader=shader
                binding.redirects[pointer['guid']]=dict(font_data['material'],guid=font_guid,type=2)
            if pointer['guid'] in binding.redirects:binding.script_guids.add(binding.redirects[pointer['guid']]['guid'])
        restorations=[]
        for key,file_id in data['objectMap'].items():
            obj=binding.original(key);binding.learn(recovery.fields(obj),next(iter(docs[str(file_id)].values())),obj)
        team,=[r for r in data['scripts'] if r['type']=='TeamMemberConfirmPanel']
        outer,=[r for r in data['scripts'] if r['type']=='DailyDungeonConfirmEnterPanel']
        team_fields=copy.deepcopy(docs[str(team['nativeFileID'])]['MonoBehaviour'])
        outer_fields=docs[str(outer['nativeFileID'])]['MonoBehaviour']
        if outer_fields['m_GameObject']!=team_fields['m_GameObject'] or outer_fields['TeamMemberConfirmPanel']!={'fileID':team['nativeFileID']}:
            raise ValueError('Review native confirmation component ownership')
        for row in data['scripts']:
            fields=docs[str(row['nativeFileID'])]['MonoBehaviour'];original=recovery.fields(binding.original(row['original']))
            changes=restore_original_empty_values(original,fields)
            if changes:restorations.append(dict(original=row['original'],fields=changes))
            if row['nativeFileID'] in (team['nativeFileID'],outer['nativeFileID']):continue
            name='.'.join(filter(None,(row['namespace'],row['type'])))
            if name not in binding.scripts:raise ValueError('Port current leave component: '+name)
            fields['m_Script']=binding.scripts[name]
        def language_on_button(pointer):
            button=docs[str(pointer['fileID'])]['MonoBehaviour'];go_id=button['m_GameObject']['fileID']
            transform,=[r['RectTransform'] for r in docs.values() if 'RectTransform' in r and r['RectTransform']['m_GameObject']['fileID']==go_id]
            children={go_id}
            def visit(t):
                children.add(t['m_GameObject']['fileID'])
                for child in t['m_Children']:visit(docs[str(child['fileID'])]['RectTransform'])
            visit(transform)
            matches=[r for r in data['scripts'] if r['type']=='MultiLanguageText' and docs[str(r['nativeFileID'])]['MonoBehaviour']['m_GameObject']['fileID'] in children
                and docs[str(r['nativeFileID'])]['MonoBehaviour']['myKey'].endswith('_btn')]
            row,=matches;return dict(fileID=row['nativeFileID'])
        description,=[r for r in data['scripts'] if r['type']=='MultiLanguageText' and docs[str(r['nativeFileID'])]['MonoBehaviour']['myKey']=='{0}']
        description_go=docs[str(description['nativeFileID'])]['MonoBehaviour']['m_GameObject']['fileID']
        description_rect,=[r['RectTransform'] for r in docs.values() if 'RectTransform' in r and r['RectTransform']['m_GameObject']['fileID']==description_go]
        description_parent=docs[str(description_rect['m_Father']['fileID'])]['RectTransform']['m_GameObject']
        if docs[str(description_parent['fileID'])]['GameObject']['m_Name']!='TipsImg':raise ValueError('Review original local description host')
        view={k:v for k,v in team_fields.items() if k.startswith('m_') and k in ('m_ObjectHideFlags','m_CorrespondingSourceObject','m_PrefabInstance','m_PrefabAsset','m_GameObject','m_Enabled','m_EditorHideFlags','m_Name','m_EditorClassIdentifier')}
        countdown=docs[str(team_fields['CountDownText']['fileID'])]['MonoBehaviour']['m_GameObject']
        slider=docs[str(team_fields['Slider']['fileID'])]['MonoBehaviour']['m_GameObject']
        view.update(m_Script=binding.scripts['LocalDungeonLeaveView'],TitleText=team_fields['TitleText'],DescriptionText=dict(fileID=description['nativeFileID']),
            SaveText=language_on_button(team_fields['RefuseBtn']),SettleText=language_on_button(team_fields['ConfirmBtn']),
            RefuseBtn=team_fields['RefuseBtn'],ConfirmBtn=team_fields['ConfirmBtn'],BtnStateSwitcher=team_fields['BtnStateSwitcher'],references=team_fields['references'],
            CountDownObject=countdown,CountDownSlider=slider,DescriptionObject=description_parent,
            LanguageFont=dict(fileID=11400000,guid=font_guid,type=2))
        binding.script_guids.add(font_guid)
        docs[str(team['nativeFileID'])]['MonoBehaviour']=view
        go=docs[str(team_fields['m_GameObject']['fileID'])]['GameObject']
        go['m_Component']=[r for r in go['m_Component'] if r['component']['fileID']!=outer['nativeFileID']]
        del docs[str(outer['nativeFileID'])]
        converted=binding.replace(docs);cursor=0
        while cursor<len(binding.queue):
            item=binding.queue[cursor][2];cursor+=1
            if isinstance(item,dict):binding.replace(item)
        outputs=[]
        def write(relative,raw):
            target=ROOT/relative;staged=folder/'staged'/relative;staged.parent.mkdir(parents=True,exist_ok=True);staged.write_bytes(raw)
            outputs.append(dict(path=relative,previous=identity(target) if target.is_file() else None,staged=identity(staged)))
        prefab='unity/Assets/Game/Resources/Dungeons/UI/DailyDungeonConfirmEnterPanel.prefab'
        write(prefab,native_bytes(converted));write(prefab+'.meta',(ROOT/(prefab+'.meta')).read_bytes())
        if native_text_shader is None:raise ValueError('Bind the original UI text effect shader')
        # Keep Unity's texture payload and empty stream path verbatim. Re-emitting
        # the atlas through YAML changes an empty path to null, which Unity then
        # treats as an external texture stream named "null".
        font_raw=font.read_bytes()
        shader_line=('  m_Shader: {fileID: '+str(native_text_shader['fileID'])+', guid: '+native_text_shader['guid']+', type: '+str(native_text_shader['type'])+'}').encode()
        font_raw,count=re.subn(rb'^  m_Shader:[^\r\n]*',lambda _:shader_line,font_raw,flags=re.M)
        if count!=1:raise ValueError('Review the language font embedded material')
        font_target='unity/Assets/Official/Dungeons/Confirmation/LanguageFont.asset'
        write(font_target,font_raw)
        write(font_target+'.meta',('fileFormatVersion: 2\nguid: '+font_guid+'\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 11400000\n').encode())
        for relative,token,item in binding.queue:
            raw=native_bytes(binding.replace(item)) if isinstance(item,dict) else item;target='unity/Assets/Official/Dungeons/Confirmation/'+relative.as_posix();write(target,raw)
            kind,={r['type'] for r in binding.proof.values() if r.get('guid')==token}
            file_id={'Material':2100000,'Shader':4800000,'AnimationClip':7400000,'MonoBehaviour':11400000,'Texture2D':2800000,'Sprite':21300000,'AnimatorController':9100000}.get(kind)
            if file_id is None:raise ValueError('Declare current confirmation importer: '+kind)
            importer='ShaderImporter:\n  externalObjects: {}\n' if kind=='Shader' else 'NativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: '+str(file_id)+'\n'
            write(target+'.meta',('fileFormatVersion: 2\nguid: '+token+'\n'+importer).encode())
        proof=dict(manifest=recovery.apk.version,apk_sha256=recovery.apk.source.apk_sha256,source=identity(path),selection=selected,generator=identity(Path(__file__).resolve()),
            images=used,outputs=outputs,runtime_scripts=binding.script_sources,dependencies=binding.proof,native_inputs=binding.inputs,restorations=restorations,
            language_font=dict(source=identity(font),shader=native_text_shader,operation='Preserve the existing local Chinese font data and glyph atlas; bind the original current JSZX text shader required by the original serialized text-effect components.'),
            combined_components=dict(original=[team,outer],target=team['nativeFileID'],original_team_fields=team_fields),
            scope='Current native confirmation hierarchy staged for its existing sole runtime use: local route save/return or leave/settle. Original online team request/member-template behaviours are replaced by that existing host adaptation; the unused network countdown widgets are hidden. Native import, typed callbacks, actual local settlement/save, rendering and installation remain pending.')
        (folder/'source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print('Staged current local route-leave hierarchy:',len(converted),'native documents;',len(binding.queue),'dependencies.',flush=True)
    finally:recovery.apk.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);stage(parser.parse_args().work.resolve())
