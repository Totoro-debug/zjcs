"""Stage the complete selected native speed prefab with its dependency closure."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import uuid
import yaml
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import PartnerNativeRecovery, identity as object_id, pointer, documents
from prepare_current_battle_hud import CurrentBattleHudSources, identity, work_directory
from prepare_current_battle_speed_ui import DEST
from prepare_unity_profession_reward_sprites import Dumper

TARGET=ROOT/'unity/Assets/Official/Combat/Speed/Resources/Combat/Speed/FightMainPanelSpeedUI.prefab'
PAYLOAD=ROOT/'unity/Assets/Official/Combat/Speed/Dependencies'
PANEL=ROOT/'assets/reference/battle-hud/current-panel-source-manifest.json'
RECEIPT=ROOT/'assets/reference/battle-hud/current-speed-ui-native-source-manifest.json'


def sha(raw):return hashlib.sha256(raw).hexdigest()


def stage(work):
    work=work_directory(work);source=OfficialSource();panel=json.loads(PANEL.read_bytes())
    if panel['manifest']!=source.version or panel['apk_sha256']!=source.apk_sha256:raise ValueError('Current HUD source differs')
    record,=[r for r in panel['prefabs'] if r['name']=='FightMainPanelSpeedUI']
    recovered=ROOT/record['output'];native=ROOT/record['nativeSource']
    for path,expected in ((recovered,record['output_sha256']),(native,record['native_sha256']),
            (Path(str(native)+'.meta'),record['nativeMeta_sha256'])):
        if sha(path.read_bytes())!=expected:raise ValueError('Changed current recovered speed input: '+str(path))
    recovery=PartnerNativeRecovery(native_cache=source.prepared_path/'battle-hud-native',export_name='native-export',bundle=record['asset']['bundle'])
    try:
        data=json.loads(recovered.read_bytes());docs={int(k):v for k,v in copy.deepcopy(data['documents']).items()}
        layout=object.__new__(CurrentBattleHudSources);layout.apk=recovery.apk;layout.recovery=recovery
        objects={key:layout.original(key) for key in data['objectMap']}
        external=dict(data['external'])
        def learn(original,value,owner):
            if isinstance(original,dict) and 'm_FileID'in original and original.get('m_PathID') and isinstance(value,dict) and value.get('guid'):
                key=object_id(pointer(original,owner))
                if key in external and external[key]!=value:raise ValueError('Conflicting native speed pointer: '+key)
                external[key]=value
            elif isinstance(original,dict) and isinstance(value,dict):
                for key in original.keys()&value.keys():
                    if key!='m_Script':learn(original[key],value[key],owner)
            elif isinstance(original,list) and isinstance(value,list) and len(original)==len(value):
                for a,b in zip(original,value):learn(a,b,owner)
        for key,obj in objects.items():learn(recovery.fields(obj),next(iter(docs[data['objectMap'][key]].values())),obj)
        hud_path=ROOT/'assets/reference/battle-hud/current-images-source-manifest.json';hud=json.loads(hud_path.read_bytes())
        images={r['identity'].lower():r for r in hud['sprites']}
        damage_path=ROOT/'assets/reference/battle-hud/damage-ui-native-source-manifest.json';damage=json.loads(damage_path.read_bytes())
        scripts=json.loads((work/'current-speed-ui-script-source-manifest.json').read_bytes())
        planned_scripts={r['path']:r for r in scripts['outputs']};outputs={};shared={};bindings=[];inputs=[identity(PANEL),identity(recovered),identity(native),identity(hud_path),identity(damage_path)]
        def runtime_guid(path):
            meta=Path(str(path)+'.meta');key=meta.relative_to(ROOT).as_posix()
            if key in planned_scripts:
                row=planned_scripts[key];raw=(ROOT/row['staged']).read_bytes()
                if sha(raw)!=row['sha256']:raise ValueError('Changed staged speed script')
            else:
                raw=meta.read_bytes();shared[key]=sha(raw);shared[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
            return re.search(rb'(?m)^guid: ([a-f0-9]{32})',raw)[1].decode()
        native_index={}
        for meta in recovery.native.rglob('*.meta'):
            match=re.search(rb'(?m)^guid: ([a-f0-9]{32})',meta.read_bytes())
            if match:native_index[match[1].decode()]=Path(str(meta)[:-5])
        export=json.loads((recovery.cache/'native-export-source-manifest.json').read_bytes())
        checked={r['path']:r['sha256'] for r in export['outputs']};closure={}
        def dependency(old_guid):
            if old_guid in closure:return closure[old_guid]['guid']
            path=native_index[old_guid];relative=path.relative_to(recovery.native)
            if path.suffix not in ('.controller','.anim','.asset'):raise ValueError('Review extra speed dependency: '+str(relative))
            for item in (path,Path(str(path)+'.meta')):
                if sha(item.read_bytes())!=checked[item.relative_to(recovery.cache/'native-export').as_posix()]:raise ValueError('Changed native dependency')
                inputs.append(identity(item))
            new_guid=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-battle-speed-dependency:'+relative.as_posix()).hex
            closure[old_guid]=dict(guid=new_guid,source=identity(path),output=(PAYLOAD/relative).relative_to(ROOT).as_posix())
            text=path.read_text('utf-8-sig')
            if relative.parts[:3]==('Wwise','ScriptableObjects','Event'):
                values=documents(text);body=next(iter(values.values()))['MonoBehaviour']
                if body['objectName']!='Main_Cursor_Normal' or body['id']!=3772241779:raise ValueError('Review native speed click event')
                body['m_Script']=dict(fileID=11500000,guid=runtime_guid(DEST/'BattleSpeedSoundEvent.cs'),type=3)
                text='%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\n'+yaml.dump(next(iter(values.values())),Dumper=Dumper,sort_keys=False,allow_unicode=True,width=1000000)
            else:
                def animation_script(match):
                    file_id,old=match.groups();script=native_index[old]
                    if script.name!='Unity.TextMeshPro.dll' or int(file_id)!=1453722849:
                        raise ValueError('Review animation script binding: '+str(script)+'/'+file_id)
                    target=ROOT/'unity/Library/PackageCache/com.unity.textmeshpro@3.0.6/Scripts/Runtime/TextMeshProUGUI.cs'
                    return 'script: {fileID: 11500000, guid: '+runtime_guid(target)+', type: 3}'
                text=re.sub(r'script: \{fileID: (-?\d+), guid: ([a-f0-9]{32}), type: 3\}',animation_script,text)
                for value in set(re.findall(r'guid: ([a-f0-9]{32})',text)):
                    if value.startswith('0000000000000000'):continue
                    if value not in native_index:
                        if value==runtime_guid(ROOT/'unity/Library/PackageCache/com.unity.textmeshpro@3.0.6/Scripts/Runtime/TextMeshProUGUI.cs'):continue
                        raise ValueError('Unknown native animation GUID: '+value)
                    text=text.replace('guid: '+value,'guid: '+dependency(value))
            outputs[PAYLOAD/relative]=text.replace('\r\n','\n').replace('\n','\r\n').encode()
            meta=Path(str(path)+'.meta').read_text('utf-8-sig').replace('guid: '+old_guid,'guid: '+new_guid)
            outputs[Path(str(PAYLOAD/relative)+'.meta')]=meta.replace('\r\n','\n').replace('\n','\r\n').encode()
            return new_guid
        for key,old in list(external.items()):
            obj=layout.original(key);raw_sha=sha(obj.get_raw_data());path=None
            if key.lower() in images:
                row=images[key.lower()]
                if row['object_sha256']!=raw_sha:raise ValueError('Current speed sprite differs')
                external[key]=dict(fileID=21300000,guid=row['guid'],type=2);path=ROOT/row['path']
            elif key in damage['resources']:
                row=damage['resources'][key]
                if row['original_sha256']!=raw_sha:raise ValueError('Current shared speed font differs')
                new_guid=damage['closure_guids'].get(row['guid'],row['guid'])
                candidates=[ROOT/name for name in damage['installed'] if name.endswith('/'+row['output'])]
                if not candidates:
                    candidates=[ROOT/name[:-5] for name in damage['installed'] if name.endswith('.meta') and
                        re.search(rb'(?m)^guid: ([a-f0-9]{32})',(ROOT/name).read_bytes())[1].decode()==new_guid]
                path,=candidates
                if sha(path.read_bytes())!=damage['installed'][path.relative_to(ROOT).as_posix()]:raise ValueError('Shared speed font payload changed')
                external[key]=dict(fileID=old['fileID'],guid=new_guid,type=2)
            elif old['guid'].startswith('0000000000000000'):
                if obj.type.name!='Material' or obj.read().m_Name!='Sprites-Default':raise ValueError('Review builtin speed dependency')
            else:external[key]=dict(fileID=old['fileID'],guid=dependency(old['guid']),type=2)
            if path:
                for item in (path,Path(str(path)+'.meta')):shared[item.relative_to(ROOT).as_posix()]=sha(item.read_bytes())
            bindings.append(dict(original=key,type=obj.type.name,object_sha256=raw_sha,source=recovery.apk.provenance(obj),pointer=external[key]))
        def convert(value,owner):
            if isinstance(value,dict) and 'm_FileID'in value and 'm_PathID'in value:
                if not value['m_PathID']:return dict(fileID=0)
                key=object_id(pointer(value,owner))
                if key in data['objectMap']:return dict(fileID=data['objectMap'][key])
                if key in external:return external[key]
                raise ValueError('Unbound original speed field pointer: '+key)
            if isinstance(value,dict):return {k:convert(v,owner) for k,v in value.items()}
            if isinstance(value,list):return [convert(v,owner) for v in value]
            if isinstance(value,bool):return int(value)
            return value
        count=0;originals=[]
        for key,obj in objects.items():
            fields=next(iter(docs[data['objectMap'][key]].values()))
            for name,value in recovery.fields(obj).items():
                if name=='m_Script':continue
                fields[name]=convert(value,obj);count+=1
            originals.append(dict(original=key,type=obj.type.name,sha256=sha(obj.get_raw_data()),source=recovery.apk.provenance(obj)))
        world=ROOT/'unity/Assets/Game/Runtime/Official/WorldUI';packages=ROOT/'unity/Library/PackageCache'
        paths={name:DEST/(name+'.cs') for name in ('FightMainPanelItem','FightMainPanelSpeedUI','GameSpeedRedDotItem','FightMainPanelSpeedModule','ButtonSound')}
        paths.update({name:world/(name+'.cs') for name in ('NoDrawingRayCast',)})
        paths.update({name:world/('World'+name+'.cs') for name in ('CountRedDotImage','MaintainGlobalScaleUI','MultiLanguageText')})
        paths['TMPro.TextMeshProUGUI']=packages/'com.unity.textmeshpro@3.0.6/Scripts/Runtime/TextMeshProUGUI.cs'
        ui=packages/'com.unity.ugui@1.0.0/Runtime/UI/Core'
        for name in ('Button','Image'):paths['UnityEngine.UI.'+name]=ui/(name+'.cs')
        for name in ('LayoutElement','HorizontalLayoutGroup','ContentSizeFitter'):paths['UnityEngine.UI.'+name]=ui/'Layout'/(name+'.cs')
        for row in data['scripts']:
            name='.'.join(filter(None,(row['namespace'],row['type'])))
            docs[row['nativeFileID']]['MonoBehaviour']['m_Script']=dict(fileID=11500000,guid=runtime_guid(paths[name]),type=3)
        def references(value):
            if isinstance(value,dict):
                if isinstance(value.get('type'),dict) and value['type'].get('class')=='StateAnimatorConfig':
                    value['type']=dict(**{'class':'StateAnimatorConfig'},ns='Zjcs.Official.BattleSpeedUI',asm='Zjcs.Official.BattleSpeedUI')
                for child in value.values():references(child)
            elif isinstance(value,list):
                for child in value:references(child)
        for document in docs.values():references(document)
        text='%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n';ids={'GameObject':1,'RectTransform':224,'CanvasRenderer':222,'MonoBehaviour':114,'Animator':95}
        for key,document in docs.items():
            kind,=document;text+='--- !u!'+str(ids[kind])+' &'+str(key)+'\n'+yaml.dump(document,Dumper=Dumper,sort_keys=False,allow_unicode=True,width=1000000)
        outputs[TARGET]=text.replace('\n','\r\n').encode()
        target_guid=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-battle-speed-prefab').hex
        outputs[Path(str(TARGET)+'.meta')]=('fileFormatVersion: 2\r\nguid: '+target_guid+'\r\nPrefabImporter:\r\n  externalObjects: {}\r\n  userData:\r\n  assetBundleName:\r\n  assetBundleVariant:\r\n').encode()
        folders=set()
        for path in outputs:
            parent=path.parent
            while not parent.exists() and parent.is_relative_to(ROOT/'unity/Assets'):
                folders.add(parent);parent=parent.parent
        for folder in sorted(folders):
            value=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-battle-speed-folder:'+folder.relative_to(ROOT).as_posix()).hex
            outputs[Path(str(folder)+'.meta')]=('fileFormatVersion: 2\r\nguid: '+value+'\r\nfolderAsset: yes\r\nDefaultImporter:\r\n  externalObjects: {}\r\n  userData:\r\n  assetBundleName:\r\n  assetBundleVariant:\r\n').encode()
        rows=[]
        for path,raw in outputs.items():
            target=work/'battle-speed-staged'/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
            rows.append(dict(path=path.relative_to(ROOT).as_posix(),staged=target.relative_to(ROOT).as_posix(),sha256=sha(raw)))
        proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,objects=originals,restored_fields=count,
            bindings=bindings,shared_resources=shared,dependency_closure=closure,scripts=scripts,outputs=rows,generator=identity(Path(__file__).resolve()),
            scope='Staged complete native speed prefab and dependencies; scene integration and real validation required before activation.')
        (work/'current-speed-ui-native-source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print('Staged current native speed:',len(docs),'objects;',count,'fields;',len(closure),'dependencies;',len(rows),'outputs.',flush=True)
        return proof
    finally:recovery.apk.close()


def check_sources(proof):
    from conversion_provenance import verify_recorded_source
    source=OfficialSource()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Current native speed source changed')
    for row in (proof['generator'],proof['scripts']['generator']):verify_recorded_source(row)
    for row in proof['inputs']+proof['scripts']['inputs']:
        if row['path'].startswith('scripts/'):verify_recorded_source(row)
        elif identity(ROOT/row['path'])!=row:raise ValueError('Current native speed input changed: '+row['path'])
    for path,value in proof['shared_resources'].items():
        if sha((ROOT/path).read_bytes())!=value:raise ValueError('Current shared native speed dependency changed: '+path)


def activate(work):
    work=work_directory(work);proof=json.loads((work/'current-speed-ui-native-source-manifest.json').read_bytes())
    check_sources(proof)
    result=json.loads((work/'native-speed-ui-result.json').read_bytes())
    if not result.get('passed'):raise ValueError('Complete the native speed Play Mode flow before activation')
    from prepare_current_battle_speed_native_validation import fingerprint
    if result.get('inputs')!=fingerprint(proof):raise ValueError('Rerun the current exact native speed validation inputs')
    project=work/'movement-effects-unity'
    fixture=ROOT/'scripts/fixtures/current_battle_speed_native_validation.cs'
    if (project/'Assets/Game/Validation/CurrentNativeSpeed/CurrentBattleSpeedNativeValidationRunner.cs').read_bytes()!=fixture.read_bytes():raise ValueError('Validate the exact current native speed fixture')
    rows=proof['outputs']+proof['scripts']['outputs']
    for row in rows:
        path=ROOT/row['path'];staged=ROOT/row['staged']
        if sha(staged.read_bytes())!=row['sha256'] or sha((project/Path(row['path']).relative_to('unity')).read_bytes())!=row['sha256']:raise ValueError('Validate the exact current native speed output: '+row['path'])
        if path.exists() and sha(path.read_bytes())!=row['sha256']:raise ValueError('Preserve an existing changed native speed file: '+row['path'])
    for row in rows:
        path=ROOT/row['path'];path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes((ROOT/row['staged']).read_bytes())
    for group in (proof,proof['scripts']):group['outputs']=[dict(path=r['path'],sha256=r['sha256']) for r in group['outputs']]
    proof['fixture']=identity(fixture)
    proof['scope']='Complete current native speed bundle and bound source library; production main-HUD mounting remains a separate pending integration.'
    RECEIPT.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
    verify()


def verify():
    from conversion_provenance import verify_recorded_source
    proof=json.loads(RECEIPT.read_bytes());check_sources(proof);verify_recorded_source(proof['fixture'])
    for row in proof['outputs']+proof['scripts']['outputs']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Installed native speed file changed: '+row['path'])
    print('Verified complete current native speed bundle and source library; main-HUD integration remains pending.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path)
    parser.add_argument('--activate',action='store_true');parser.add_argument('--verify',action='store_true');args=parser.parse_args()
    if args.verify:verify()
    elif args.work is None:parser.error('--work is required')
    elif args.activate:activate(args.work.resolve())
    else:stage(args.work.resolve())
