"""Restore the current complete world status icon and its original count component."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import uuid

import yaml

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import PartnerNativeRecovery, identity as object_id, pointer
from prepare_current_battle_hud import CurrentBattleHudSources, identity, work_directory
from prepare_unity_profession_reward_sprites import Dumper


TARGET = ROOT/'unity/Assets/Official/Combat/Status/Resources/Combat/Status/BattleStatusItem.prefab'
RECEIPT = ROOT/'assets/reference/battle-hud/status-item-source-manifest.json'
HUD_RECEIPT = ROOT/'assets/reference/battle-hud/current-images-source-manifest.json'
RUNTIME = ROOT/'unity/Assets/Game/Runtime/Official/WorldUI'


def sha(raw): return hashlib.sha256(raw).hexdigest()


def guid(path):
    return re.search(rb'(?m)^guid: ([a-f0-9]{32})',Path(str(path)+'.meta').read_bytes())[1].decode()


def source_port(code, name):
    text = (code/'client-source'/(name+'.cs')).read_text('utf-8-sig')
    text = re.sub(r'^\s*//IL_[^\n]*\n','',text,flags=re.M)
    for line in ('using Framework;\n','using Framework.DependencyInjection;\n','using R3;\n'):
        text = text.replace(line,'')
    text = text.replace('\t[Inject]\n','')
    text = text.replace('protected DisposableBag mDisposableBag;', 'protected WorldStatusDisposableBag mDisposableBag;')
    text = text.replace('protected IResourceLoader ResourceLoader { get; set; }',
        'protected IWorldStatusResourceLoader ResourceLoader { get; private set; }\n\n'
        '\tpublic void BindResources(IWorldStatusResourceLoader resources)\n\t{\n'
        '\t\tResourceLoader = resources ?? throw new System.ArgumentNullException(nameof(resources));\n\t}')
    text = text.replace('\tprivate IFightRootProxy mFightRoot { get; set; }\n','')
    text = text.replace('Disposable.AddTo<AssetOperationHandle<Sprite>>(', 'WorldStatusDisposable.AddTo(')
    return 'namespace Zjcs.Official.WorldUI\n{\nusing MultiLanguageText = WorldMultiLanguageText;\n'+text+'\n}\n'


def services():
    source = RUNTIME.parent/'HomePlayerPanelUI/HomePanelDisposableBag.cs'
    text = source.read_text('utf-8-sig')
    start = text.index('public struct HomePanelDisposableBag')
    bag = text[start:text.rindex('}')].replace('HomePanelDisposableBag','WorldStatusDisposableBag')
    return '''using System;
using UnityEngine;
namespace Zjcs.Official.WorldUI
{
    // Desktop resource operations preserve the original load/retain/dispose boundary.
    public interface IWorldStatusSpriteHandle : IDisposable { Sprite Result { get; } }
    public interface IWorldStatusResourceLoader { IWorldStatusSpriteHandle LoadSprite(string path); }
    public static class WorldStatusDisposable
    {
        public static T AddTo<T>(T handle, ref WorldStatusDisposableBag bag) where T : IDisposable
        { bag.Add(handle); return handle; }
    }
'''+bag+'\n}\n'


def stage(work):
    work = work_directory(work)
    source = OfficialSource(); cache = source.prepared_path/'native-conversion'
    field_path = cache/'component-fields-all/source-manifest.json'
    field_proof = json.loads(field_path.read_bytes())
    anchor, = [row for row in field_proof['objects'] if row['type']=='FightStatusItem']
    recovery = PartnerNativeRecovery(bundle=anchor['bundle'])
    try:
        recovery.recover('BattleStatusItem',work/'recovered',bundle=anchor['bundle'],native_relative='Prefabs/Fight/Status/BattleStatusItem.prefab')
        recovery.finalize()
        layout = object.__new__(CurrentBattleHudSources); layout.apk=recovery.apk;layout.recovery=recovery
        native,_,data,record = recovery.outputs[0]
        export_path = cache/'native-export-source-manifest.json'; export=json.loads(export_path.read_bytes())
        checked={row['path']:row['sha256'] for row in export['outputs']}
        for path in (native,Path(str(native)+'.meta')):
            if sha(path.read_bytes())!=checked[path.relative_to(cache/'native-export').as_posix()]:
                raise ValueError('Changed individual current status prefab export')
        record['restored_layout']=layout.restore_layout(data)
        record['verified_layout_fields']=layout.validate_layout(data)
        docs=copy.deepcopy(data['documents']);external=dict(data['external'])
        objects={key:layout.original(key) for key in data['objectMap']}
        def learn(original,native_value,owner):
            if isinstance(original,dict) and 'm_FileID' in original and original.get('m_PathID') and isinstance(native_value,dict) and native_value.get('guid'):
                key=object_id(pointer(original,owner))
                if key in external and external[key]!=native_value:raise ValueError('Conflicting native status pointer: '+key)
                external[key]=native_value
            elif isinstance(original,dict) and isinstance(native_value,dict):
                for key in original.keys() & native_value.keys():
                    if key!='m_Script':learn(original[key],native_value[key],owner)
            elif isinstance(original,list) and isinstance(native_value,list) and len(original)==len(native_value):
                for a,b in zip(original,native_value):learn(a,b,owner)
        for key,obj in objects.items():learn(recovery.fields(obj),next(iter(docs[data['objectMap'][key]].values())),obj)
        hud=json.loads(HUD_RECEIPT.read_bytes())
        images={row['identity'].lower():row for row in hud['sprites']}
        damage_path=ROOT/'assets/reference/battle-hud/damage-ui-native-source-manifest.json'
        damage=json.loads(damage_path.read_bytes())
        bindings=[]; shared={}
        for key,old in list(external.items()):
            obj=layout.original(key);raw_sha=sha(obj.get_raw_data())
            if key.lower() in images:
                row=images[key.lower()]
                if row['object_sha256']!=raw_sha:raise ValueError('Current HUD Sprite object differs')
                external[key]=dict(fileID=21300000,guid=row['guid'],type=2)
                path=ROOT/row['path']
            elif key in damage['resources']:
                row=damage['resources'][key]
                if row['original_sha256']!=raw_sha:raise ValueError('Current damage font/material object differs')
                installed_guid=damage['closure_guids'].get(row['guid'],row['guid'])
                candidates=[ROOT/name for name in damage['installed'] if name.endswith('/'+row['output'])]
                if not candidates:
                    candidates=[ROOT/name[:-5] for name in damage['installed'] if name.endswith('.meta')
                        and re.search(rb'(?m)^guid: ([a-f0-9]{32})',(ROOT/name).read_bytes())[1].decode()==installed_guid]
                path,=candidates
                if identity(path)['sha256']!=damage['installed'][path.relative_to(ROOT).as_posix()]:
                    raise ValueError('Current shared status font/material payload changed')
                if guid(path)!=installed_guid:raise ValueError('Current status font/material GUID alias differs')
                external[key]=dict(fileID=old['fileID'],guid=installed_guid,type=2)
            elif old['guid']=='0000000000000000f000000000000000':
                path=None
                if obj.type.name!='Material' or obj.read().m_Name!='Sprites-Default':
                    raise ValueError('Review the current native engine material binding: '+key)
            else:raise ValueError('Bind an additional current status dependency: '+key)
            if path is not None:
                for item in (path,Path(str(path)+'.meta')):shared[item.relative_to(ROOT).as_posix()]=sha(item.read_bytes())
            bindings.append(dict(original=key,type=obj.type.name,object_sha256=raw_sha,source=recovery.apk.provenance(obj),pointer=external[key]))
        def convert(value,owner):
            if isinstance(value,dict) and 'm_FileID' in value and 'm_PathID' in value:
                if not value['m_PathID']:return dict(fileID=0)
                key=object_id(pointer(value,owner))
                if key in data['objectMap']:return dict(fileID=data['objectMap'][key])
                if key in external:return external[key]
                raise ValueError('Unbound original status field pointer: '+key)
            if isinstance(value,dict):return {k:convert(v,owner) for k,v in value.items()}
            if isinstance(value,list):return [convert(v,owner) for v in value]
            if isinstance(value,bool):return int(value)
            return value
        field_count=0; originals=[]
        for key,obj in objects.items():
            native_fields=next(iter(docs[data['objectMap'][key]].values()))
            for name,value in recovery.fields(obj).items():
                if name=='m_Script':continue
                native_fields[name]=convert(value,obj);field_count+=1
            originals.append(dict(original=key,type=obj.type.name,sha256=sha(obj.get_raw_data()),source=recovery.apk.provenance(obj)))
        code=source.prepared_path/'official-code'
        outputs={}
        runtime_names=('FightStatusItem','FightStatusItemBase')
        for name in runtime_names:outputs[RUNTIME/(name+'.cs')]=source_port(code,name).replace('\n','\r\n').encode('utf-8')
        outputs[RUNTIME/'WorldStatusSpriteServices.cs']=services().replace('\n','\r\n').encode('utf-8')
        for path in list(outputs):
            meta=Path(str(path)+'.meta')
            if not meta.exists():
                value=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:world-status-runtime:'+path.relative_to(ROOT).as_posix()).hex
                outputs[meta]=('fileFormatVersion: 2\r\nguid: '+value+'\r\nMonoImporter:\r\n'
                    '  externalObjects: {}\r\n  serializedVersion: 2\r\n  defaultReferences: []\r\n'
                    '  executionOrder: 0\r\n  icon: {instanceID: 0}\r\n  userData:\r\n  assetBundleName:\r\n  assetBundleVariant:\r\n').encode()
        def runtime_guid(path):
            meta=Path(str(path)+'.meta')
            return re.search(rb'(?m)^guid: ([a-f0-9]{32})',outputs.get(meta,meta.read_bytes() if meta.exists() else b''))[1].decode()
        script_paths={'FightStatusItem':RUNTIME/'FightStatusItem.cs','MultiLanguageText':RUNTIME/'WorldMultiLanguageText.cs',
            'TMPro.TextMeshPro':ROOT/'unity/Library/PackageCache/com.unity.textmeshpro@3.0.6/Scripts/Runtime/TextMeshPro.cs',
            'TMPro.TMPEffect':ROOT/'unity/Assets/Game/Runtime/Official/World/NativeText/TMPEffect.cs'}
        for row in data['scripts']:
            name='.'.join(filter(None,[row['namespace'],row['type']]))
            path=script_paths[name]
            docs[row['nativeFileID']]['MonoBehaviour']['m_Script']=dict(fileID=11500000,guid=runtime_guid(path),type=3)
        header='%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n'
        text=header
        class_ids={'GameObject':1,'RectTransform':224,'SpriteRenderer':212,'MeshRenderer':23,'MonoBehaviour':114}
        for file_id,document in docs.items():
            kind,=document
            text+='--- !u!'+str(class_ids[kind])+' &'+str(file_id)+'\n'+yaml.dump(document,Dumper=Dumper,sort_keys=False,allow_unicode=True,width=1000000)
        outputs[TARGET]=text.replace('\n','\r\n').encode('utf-8')
        planned=[]
        for path,raw in outputs.items():
            target=work/'staged'/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
            planned.append(dict(path=path.relative_to(ROOT).as_posix(),staged=target.relative_to(ROOT).as_posix(),sha256=sha(raw),previous_sha256=sha(path.read_bytes()) if path.exists() else None))
        background=ROOT/'unity/Assets/Official/Combat/HUD/Sprites/BG_Abnormal-56ca57608c.png'
        proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,prefab=record,
            individual_native_export=dict(receipt=identity(export_path),completed=export['completed'],scope='Only the hash-checked individual prefab and all original objects are used; no complete global export is claimed.'),
            objects=originals,restored_fields=field_count,bindings=bindings,shared_resources=shared,
            current_code=[identity(code/'client-source'/(name+'.cs')) for name in runtime_names],
            inputs=[identity(field_path),identity(native),identity(Path(str(native)+'.meta')),identity(damage_path)],
            service_adapter_template=identity(RUNTIME.parent/'HomePlayerPanelUI/HomePanelDisposableBag.cs'),
            previous_receipt=identity(RECEIPT),previous_hud_receipt=identity(HUD_RECEIPT),
            previous_runtime=identity(RUNTIME/'FightStatusItem.cs'),outputs=planned,
            removals=[identity(p) for p in (background,Path(str(background)+'.meta'))],generator=identity(Path(__file__).resolve()),
            adaptations=['Complete current hierarchy, component order, original language/count component and serialized fields.',
                'Original Sprite and string Show overloads, count formatting/visibility and enable/disable resource ownership.',
                'Explicit desktop sprite-operation service; existing desktop R3 bag port; unused injected fight-root service omitted.',
                'Native boolean fields use Unity integer YAML encoding; original activation/enabled values are preserved.',
                'Reuse exact current Sprite and font/material objects already installed by their source identity.'])
        (work/'current-status-item-source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print('Staged current full status item:',len(docs),'objects;',field_count,'original fields;',len(outputs),'outputs.',flush=True)
        return proof
    finally:recovery.apk.close()


def write_receipt(path,data):
    path.write_bytes((json.dumps(data,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode('utf-8'))


def activate(work):
    work=work_directory(work)
    proof=json.loads((work/'current-status-item-source-manifest.json').read_bytes())
    result=json.loads((work/'round-ui-result.json').read_bytes())
    if not result.get('passed'):raise ValueError('Complete the current native status Play Mode flow first')
    for row in [proof['generator'],proof['previous_receipt'],proof['previous_hud_receipt'],proof['service_adapter_template'],*proof['inputs'],*proof['current_code']]:
        if identity(ROOT/row['path'])!=row:raise ValueError('A current status source changed: '+row['path'])
    for name,value in proof['shared_resources'].items():
        if sha((ROOT/name).read_bytes())!=value:raise ValueError('A shared current status resource changed: '+name)
    project=work/'movement-effects-unity'
    for row in proof['outputs']:
        path=ROOT/row['path']
        if (sha(path.read_bytes()) if path.exists() else None)!=row['previous_sha256']:
            raise ValueError('A previous status resource changed: '+row['path'])
        for source in (ROOT/row['staged'],project/Path(row['path']).relative_to('unity')):
            if sha(source.read_bytes())!=row['sha256']:raise ValueError('Validate the exact current status output: '+row['path'])
    old_background=ROOT/proof['removals'][0]['path'];old_guid=guid(old_background)
    scan=subprocess.run(['rg','-l','-F',old_guid,'unity/Assets','-g','*.prefab','-g','*.asset','-g','*.mat','-g','*.cs','-g','*.json'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
    if scan.returncode!=0 or {Path(name).as_posix() for name in scan.stdout.splitlines()}!={TARGET.relative_to(ROOT).as_posix()}:
        raise ValueError('Rebind other legacy status background consumers first: '+scan.stdout)
    for row in proof['removals']:
        path=ROOT/row['path']
        if path.parent.resolve()!=(ROOT/'unity/Assets/Official/Combat/HUD/Sprites').resolve() or path.is_symlink() or identity(path)!=row:
            raise ValueError('Refusing an unowned or changed old status background')
    hud=json.loads(HUD_RECEIPT.read_bytes())
    retained=[row for row in hud['retained_legacy_consumers'] if row['consumer']['path']==TARGET.relative_to(ROOT).as_posix()]
    if len(retained)!=1 or retained[0]['consumer']['sha256']!=next(row['previous_sha256'] for row in proof['outputs'] if ROOT/row['path']==TARGET):
        raise ValueError('The preceding HUD status consumer receipt differs')
    for row in proof['outputs']:
        path=ROOT/row['path'];path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes((ROOT/row['staged']).read_bytes())
    for row in proof['removals']:(ROOT/row['path']).unlink()
    hud['retained_legacy_consumers']=[row for row in hud['retained_legacy_consumers'] if row not in retained]
    hud['removals'].extend(proof['removals'])
    hud.setdefault('consumer_resource_updates',[]).append(dict(generator=proof['generator'],receipt=RECEIPT.relative_to(ROOT).as_posix(),
        input_receipt=proof['previous_hud_receipt'],previous_consumers=retained,retired_resource_hashes=proof['removals'],
        operation='Complete current native world status prefab and source bindings retire this last old background-image dependency.'))
    write_receipt(HUD_RECEIPT,hud)
    proof['current_hud_receipt']=identity(HUD_RECEIPT)
    proof['installed']={row['path']:row['sha256'] for row in proof['outputs']}
    proof['outputs']=[dict(path=row['path'],sha256=row['sha256']) for row in proof['outputs']]
    write_receipt(RECEIPT,proof)
    verify()


def verify():
    from conversion_provenance import verify_recorded_source
    proof=json.loads(RECEIPT.read_bytes());source=OfficialSource()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Installed status source differs')
    verify_recorded_source(proof['generator'])
    for row in [*proof['inputs'],*proof['current_code'],*proof['outputs'],proof['current_hud_receipt']]:
        if sha((ROOT/row['path']).read_bytes())!=row['sha256']:raise ValueError('Current status source or output changed: '+row['path'])
    for name,value in proof['shared_resources'].items():
        if sha((ROOT/name).read_bytes())!=value:raise ValueError('A current shared status resource changed: '+name)
    for row in proof['removals']:
        if (ROOT/row['path']).exists():raise ValueError('An obsolete status background remains')
    print('Verified current full world status item:',len(proof['objects']),'original objects;',proof['restored_fields'],'fields; obsolete background removed without backup.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path)
    parser.add_argument('--activate',action='store_true');parser.add_argument('--verify',action='store_true');args=parser.parse_args()
    if args.verify:verify()
    else:
        if args.work is None:parser.error('--work is required')
        (activate if args.activate else stage)(args.work.resolve())
