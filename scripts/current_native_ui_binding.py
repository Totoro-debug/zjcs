"""Bind a recovered current UI subtree without dropping fields or dependencies."""
import copy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import uuid
import yaml
from official_apk import ROOT
from prepare_current_partner_native import identity as object_id, pointer
from prepare_current_battle_hud import CurrentBattleHudSources, identity
from prepare_unity_profession_reward_sprites import Dumper


def sha(raw):return hashlib.sha256(raw).hexdigest()


def bind(recovery,data,*,target,payload,outputs,script_paths,managed_namespace,managed_assembly,dependency_paths,detached_root=None):
    layout=object.__new__(CurrentBattleHudSources);layout.apk=recovery.apk;layout.recovery=recovery
    docs={int(k):v for k,v in copy.deepcopy(data['documents']).items()}
    objects={key:layout.original(key)for key in data['objectMap']};external=dict(data['external']);inputs=[];shared={}
    def learn(original,value,owner):
        if isinstance(original,dict) and 'm_FileID'in original and original.get('m_PathID') and isinstance(value,dict) and value.get('guid'):
            key=object_id(pointer(original,owner))
            if key in external and external[key]!=value:raise ValueError('Conflicting original UI pointer: '+key)
            external[key]=value
        elif isinstance(original,dict) and isinstance(value,dict):
            for key in original.keys()&value.keys():
                if key!='m_Script':learn(original[key],value[key],owner)
        elif isinstance(original,list) and isinstance(value,list) and len(original)==len(value):
            for a,b in zip(original,value):learn(a,b,owner)
    for key,obj in objects.items():learn(recovery.fields(obj),next(iter(docs[data['objectMap'][key]].values())),obj)
    def runtime_guid(path):
        meta=Path(str(path)+'.meta')
        if meta in outputs:raw=outputs[meta]
        else:
            raw=meta.read_bytes();shared[meta.relative_to(ROOT).as_posix()]=sha(raw);shared[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
        return re.search(rb'(?m)^guid: ([a-f0-9]{32})',raw)[1].decode()
    hud_path=ROOT/'assets/reference/battle-hud/current-images-source-manifest.json';hud=json.loads(hud_path.read_bytes())
    damage_path=ROOT/'assets/reference/battle-hud/damage-ui-native-source-manifest.json';damage=json.loads(damage_path.read_bytes())
    inputs.extend((identity(hud_path),identity(damage_path)));images={r['identity'].lower():r for r in hud['sprites']}
    damage_guids={}
    for name,value in damage['installed'].items():
        if not name.endswith('.meta'):continue
        meta=ROOT/name;raw=meta.read_bytes()
        if sha(raw)!=value:raise ValueError('Changed current shared font metadata: '+name)
        match=re.search(rb'(?m)^guid: ([a-f0-9]{32})',raw)
        if match:damage_guids[match[1].decode()]=Path(str(meta)[:-5])
    shared_seen=set()
    def share(path):
        name=path.relative_to(ROOT).as_posix()
        if name in shared_seen:return
        shared_seen.add(name)
        for item in (path,Path(str(path)+'.meta')):
            key=item.relative_to(ROOT).as_posix();value=sha(item.read_bytes())
            if key in damage['installed'] and value!=damage['installed'][key]:raise ValueError('Changed current font dependency: '+key)
            shared[key]=value
        if path.suffix not in ('.asset','.mat','.prefab','.controller'):return
        for value in set(re.findall(rb'guid: ([a-f0-9]{32})',path.read_bytes())):
            dep=damage_guids.get(value.decode())
            if dep is not None:share(dep)
    font_closure={};canonical_inputs=[]
    def canonical(path):
        name=path.relative_to(ROOT).as_posix();expected=damage['installed'][name];raw=path.read_bytes()
        if sha(raw)==expected:
            canonical_inputs.append(dict(path=name,sha256=expected,origin='working_tree'));return raw
        revision=subprocess.run(['git','rev-parse','HEAD'],check=True,capture_output=True,text=True).stdout.strip()
        blob=subprocess.run(['git','show',revision+':'+name],check=True,capture_output=True).stdout
        variants=(blob,blob.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n'))
        matches=[value for value in variants if sha(value)==expected]
        if not matches:raise ValueError('Recover the exact current-source shared font input: '+name)
        canonical_inputs.append(dict(path=name,sha256=expected,origin='verified_git_blob',commit=revision,
            purpose='Preserve another session\'s changed dynamic atlas; reconstruct the independently owned current font from its exact source receipt.'))
        return matches[0]
    def font_dependency(path):
        name=path.relative_to(ROOT).as_posix()
        if name in font_closure:return font_closure[name]
        raw=canonical(path);meta=Path(str(path)+'.meta');meta_raw=canonical(meta)
        original_guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})',meta_raw)[1].decode()
        value=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-ui-font:'+target.relative_to(ROOT).as_posix()+':'+name).hex
        destination=payload/'Fonts'/(hashlib.sha256(name.encode()).hexdigest()[:16]+path.suffix)
        result=dict(guid=value,path=destination.relative_to(ROOT).as_posix(),source_path=name,original_guid=original_guid)
        font_closure[name]=result
        if path.suffix in ('.asset','.mat','.shader'):
            for old in set(re.findall(rb'guid: ([a-f0-9]{32})',raw)):
                dep=damage_guids.get(old.decode())
                if dep is not None:raw=raw.replace(old,font_dependency(dep)['guid'].encode())
            raw=raw.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
        outputs[destination]=raw
        outputs[Path(str(destination)+'.meta')]=meta_raw.replace(original_guid.encode(),value.encode()).replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
        return result
    from prepare_unity_profession_skill_icons import ProfessionSprites
    known_textures={r['identity'].lower():r for r in hud['textures']}
    class Images(ProfessionSprites):
        def __init__(self):
            super().__init__(recovery.apk);self.folder=payload/'Images';self.reused={}
        def texture(self,obj):
            key=object_id(obj)
            if key in known_textures:
                row=known_textures[key];path=ROOT/row['path']
                if row['object_sha256']!=sha(obj.get_raw_data()) or row['sha256']!=sha(path.read_bytes()):raise ValueError('Current shared UI atlas changed')
                for item in (path,Path(str(path)+'.meta')):shared[item.relative_to(ROOT).as_posix()]=sha(item.read_bytes())
                self.reused[key]=row;return row
            return super().texture(obj)
        def write(self,kind,obj,native):
            row=super().write(kind,obj,native);path=ROOT/row['path'];meta=Path(str(path)+'.meta')
            value=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-ui-image:'+target.relative_to(ROOT).as_posix()+':'+kind+':'+row['identity']).hex
            self.outputs[meta]=self.outputs[meta].replace(row['guid'].encode(),value.encode())
            for item in (path,meta):self.outputs[item]=self.outputs[item].replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
            row.update(guid=value,sha256=sha(self.outputs[path]));return row
    additional_images=Images()
    export_path=recovery.cache/(recovery.export_name+'-source-manifest.json');export=json.loads(export_path.read_bytes())
    if export['manifest']!=recovery.apk.version:raise ValueError('Current individual UI export source differs')
    inputs.append(identity(export_path));checked={r['path']:r['sha256']for r in export['outputs']}
    index={}
    for path in (*dependency_paths,recovery.native/'Plugins/Unity.TextMeshPro.dll'):
        meta=Path(str(path)+'.meta');raw=meta.read_bytes();key=meta.relative_to(recovery.cache/recovery.export_name).as_posix()
        if sha(raw)!=checked[key]:raise ValueError('Changed selected native metadata: '+key)
        match=re.search(rb'(?m)^guid: ([a-f0-9]{32})',raw)
        if match:index[match[1].decode()]=path
    closure={};script_guids=set()
    def dependency(old_guid):
        if old_guid in closure:return closure[old_guid]['guid']
        path=index[old_guid];relative=path.relative_to(recovery.native)
        if path.suffix not in ('.controller','.anim'):raise ValueError('Review additional current UI dependency: '+str(relative))
        for item in (path,Path(str(path)+'.meta')):
            if sha(item.read_bytes())!=checked[item.relative_to(recovery.cache/recovery.export_name).as_posix()]:raise ValueError('Changed individual current UI dependency')
            inputs.append(identity(item))
        new_guid=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-ui-dependency:'+target.relative_to(ROOT).as_posix()+':'+relative.as_posix()).hex
        closure[old_guid]=dict(guid=new_guid,source=identity(path),output=(payload/relative).relative_to(ROOT).as_posix())
        text=path.read_text('utf-8-sig')
        def script(match):
            file_id,old=match.groups();source=index[old]
            if source.name!='Unity.TextMeshPro.dll' or int(file_id)!=1453722849:raise ValueError('Review current animation script: '+str(source)+'/'+file_id)
            value=runtime_guid(ROOT/'unity/Library/PackageCache/com.unity.textmeshpro@3.0.6/Scripts/Runtime/TextMeshProUGUI.cs');script_guids.add(value)
            return 'script: {fileID: 11500000, guid: '+value+', type: 3}'
        text=re.sub(r'script: \{fileID: (-?\d+), guid: ([a-f0-9]{32}), type: 3\}',script,text)
        for value in set(re.findall(r'guid: ([a-f0-9]{32})',text)):
            if value.startswith('0000000000000000') or value in script_guids:continue
            text=text.replace('guid: '+value,'guid: '+dependency(value))
        outputs[payload/relative]=text.replace('\r\n','\n').replace('\n','\r\n').encode()
        meta=Path(str(path)+'.meta').read_text('utf-8-sig').replace('guid: '+old_guid,'guid: '+new_guid)
        outputs[Path(str(payload/relative)+'.meta')]=meta.replace('\r\n','\n').replace('\n','\r\n').encode()
        return new_guid
    bindings=[]
    for key,old in list(external.items()):
        obj=layout.original(key);raw_sha=sha(obj.get_raw_data());path=None
        if key.lower()in images:
            row=images[key.lower()]
            if row['object_sha256']!=raw_sha:raise ValueError('Current original UI Sprite differs')
            external[key]=dict(fileID=21300000,guid=row['guid'],type=2);path=ROOT/row['path']
        elif obj.type.name=='Sprite':
            row=additional_images.sprite(obj);external[key]=dict(fileID=21300000,guid=row['guid'],type=2)
        elif key in damage['resources']:
            row=damage['resources'][key]
            if row['original_sha256']!=raw_sha:raise ValueError('Current shared UI font/material differs')
            new_guid=damage['closure_guids'].get(row['guid'],row['guid'])
            candidates=[ROOT/name for name in damage['installed']if name.endswith('/'+row['output'])]
            if not candidates:
                candidates=[ROOT/name[:-5]for name in damage['installed']if name.endswith('.meta') and
                    re.search(rb'(?m)^guid: ([a-f0-9]{32})',(ROOT/name).read_bytes())[1].decode()==new_guid]
            path,=candidates;cloned=font_dependency(path)
            external[key]=dict(fileID=old['fileID'],guid=cloned['guid'],type=2);path=None
        elif old['guid'].startswith('0000000000000000'):
            if obj.type.name!='Material' or obj.read().m_Name!='Sprites-Default':raise ValueError('Review builtin UI dependency')
        else:external[key]=dict(fileID=old['fileID'],guid=dependency(old['guid']),type=2)
        if path:share(path)
        bindings.append(dict(original=key,type=obj.type.name,object_sha256=raw_sha,source=recovery.apk.provenance(obj),pointer=external[key]))
    def convert(value,owner):
        if isinstance(value,dict) and 'm_FileID'in value and 'm_PathID'in value:
            if not value['m_PathID']:return dict(fileID=0)
            key=object_id(pointer(value,owner))
            if key in data['objectMap']:return dict(fileID=data['objectMap'][key])
            if key in external:return external[key]
            raise ValueError('Unbound original UI field: '+key)
        if isinstance(value,dict):return {k:convert(v,owner)for k,v in value.items()}
        if isinstance(value,list):return [convert(v,owner)for v in value]
        if isinstance(value,bool):return int(value)
        return value
    count=0;originals=[]
    for key,obj in objects.items():
        fields=next(iter(docs[data['objectMap'][key]].values()))
        for name,value in recovery.fields(obj).items():
            if name=='m_Script':continue
            if data['objectMap'][key]==detached_root and name=='m_Father':
                fields[name]=dict(fileID=0);count+=1;continue
            fields[name]=convert(value,obj);count+=1
        originals.append(dict(original=key,type=obj.type.name,sha256=sha(obj.get_raw_data()),source=recovery.apk.provenance(obj)))
    for row in data['scripts']:
        name='.'.join(filter(None,(row['namespace'],row['type'])))
        docs[row['nativeFileID']]['MonoBehaviour']['m_Script']=dict(fileID=11500000,guid=runtime_guid(script_paths[name]),type=3)
    def managed(value):
        if isinstance(value,dict):
            if isinstance(value.get('type'),dict) and value['type'].get('class')=='StateAnimatorConfig':
                value['type']=dict(**{'class':'StateAnimatorConfig'},ns=managed_namespace,asm=managed_assembly)
            for item in value.values():managed(item)
        elif isinstance(value,list):
            for item in value:managed(item)
    managed(docs)
    ids={'GameObject':1,'RectTransform':224,'MonoBehaviour':114,'Canvas':223,'CanvasGroup':225,'CanvasRenderer':222,'Animator':95}
    text='%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n'
    for key,document in docs.items():
        kind,=document;text+='--- !u!'+str(ids[kind])+' &'+str(key)+'\n'+yaml.dump(document,Dumper=Dumper,sort_keys=False,allow_unicode=True,width=1000000)
    outputs[target]=text.replace('\n','\r\n').encode()
    guid=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-ui-prefab:'+target.relative_to(ROOT).as_posix()).hex
    outputs[Path(str(target)+'.meta')]=('fileFormatVersion: 2\r\nguid: '+guid+'\r\nPrefabImporter:\r\n  externalObjects: {}\r\n  userData:\r\n  assetBundleName:\r\n  assetBundleVariant:\r\n').encode()
    outputs.update(additional_images.outputs)
    return dict(objects=originals,restored_fields=count,bindings=bindings,shared_resources=shared,dependency_closure=closure,inputs=inputs,
        additional_sprites=list(additional_images.sprites.values()),additional_textures=list(additional_images.textures.values()),
        reused_textures=list(additional_images.reused.values()),font_closure=font_closure,canonical_font_inputs=canonical_inputs)
