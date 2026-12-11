"""Reinstall existing dynamic FZY4K font objects and retain verified local references."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import struct
import subprocess

import yaml

from bind_current_existing_font_copies import native_match
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from install_current_map_scene_tiles import ROOT,historical,sha,encode,install
from official_source import OfficialSource
from prepare_current_partner_native import documents,pointer
from refresh_current_battle_bgm_assets import Dumper
from replace_current_native_images import serialization_format

RECEIPT='assets/reference/current-reinstalled-dynamic-font-assets-source-manifest.json'


def stage(work,removal_path,selection_path):
    assert work.parent==(ROOT/'output/validation').resolve();work.mkdir(exist_ok=True)
    assert not (ROOT/RECEIPT).exists()
    source=OfficialSource();removal=json.loads(removal_path.read_bytes());selection=json.loads(selection_path.read_bytes())
    assert source.version==removal['manifest']==selection['manifest']
    inputs,outputs,pending,staged,dependencies={ },[],[],{},{}
    def read(path):
        raw=(ROOT/path).read_bytes();assert path not in inputs or inputs[path]==sha(raw),path
        inputs[path]=sha(raw);return raw
    candidates={};receipts={};removed_materials={}
    for row in removal['removal']:
        if row['kind']=='obsolete_payload' and row['path'].endswith('.mat') and not (ROOT/row['path']).exists():
            meta=historical(removal['head'],row['path']+'.meta')
            removed_materials[re.search(rb'(?m)^guid: ([a-f0-9]{32})',meta)[1].decode()]=(row,meta)
    for row in selection['covered']:
        p=row['path'];meta=ROOT/(p+'.meta')
        if not (ROOT/p).is_file() or not meta.is_file():continue
        m=re.search(rb'(?m)^guid: ([a-f0-9]{32})',meta.read_bytes())
        if m:candidates.setdefault(m[1].decode(),[]).append(row)
    schemas=CurrentSchemas()
    for p in ('code-manifest.json','official-code/global-metadata.dat'):
        read((source.prepared_path/p).relative_to(ROOT).as_posix())
    with CurrentNativeApk(source.prepared_path/'native-conversion',source.version) as apk:
        union=apk.native_union_identity
        native,=[o for o in apk.objects('defaultpackage_assets_textmesh_pro_assets_fonts_&_materials.bundle')
                  if o.type.name=='MonoBehaviour' and o.read(check_read=False).m_Name=='FZY4K SDF - dynamic']
        fields=schemas.read(native)
        script=pointer(fields['m_Script'],native).read();assert (script.m_Namespace,script.m_ClassName)==('TMPro','TMP_FontAsset')
        ttf=apk.asset('textmesh_pro_fonts_fzy4k','/FZY4K.TTF');ttf_bytes=bytes(ttf.read().m_FontData)

        def dependency(ref,obj):
            guid=ref['guid'];key=guid+':'+str(obj.path_id)
            if key in dependencies:return
            if guid in removed_materials and obj.type.name=='Material':
                row,meta=removed_materials[guid];p=row['path'];old=historical(removal['head'],p)
                assert row['sha256'] in (sha(old),sha(old.replace(b'\r\n',b'\n')),sha(old.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')))
                before=documents(old.decode('utf-8-sig').replace('\r\n','\n'))[2100000]['Material']
                relative=p.split('/Native/',1)[1]
                native_cache=source.prepared_path/'native-conversion'
                checkpoint_name=(native_cache/'native-export-source-manifest.json').relative_to(ROOT).as_posix()
                checkpoint=json.loads(read(checkpoint_name));assert checkpoint['manifest']==source.version and checkpoint['input_manifest_sha256']==union['sha256']
                exports={r['path']:r['sha256'] for r in checkpoint['outputs']}
                exported='ExportedProject/Assets/'+relative
                raw=read((native_cache/'native-export'/exported).relative_to(ROOT).as_posix());assert sha(raw)==exports[exported]
                value=documents(raw.decode('utf-8-sig').replace('\r\n','\n'))[2100000]['Material']
                actual=obj.read_typetree();assert value['m_Name']==actual['m_Name']
                shader_obj=pointer(actual['m_Shader'],obj);dependency(before['m_Shader'],shader_obj)
                value['m_Shader']=before['m_Shader']
                tex_envs=dict(actual['m_SavedProperties']['m_TexEnvs'])
                for name,tex in value['m_SavedProperties']['m_TexEnvs'].items():
                    local=before['m_SavedProperties']['m_TexEnvs'][name]['m_Texture']
                    native_pointer=tex_envs[name]['m_Texture']
                    if native_pointer['m_PathID']:dependency(local,pointer(native_pointer,obj))
                    else:assert local==dict(fileID=0)
                    tex['m_Texture']=local
                payload=('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!21 &2100000\n'+yaml.dump(dict(Material=value),Dumper=Dumper,sort_keys=False,allow_unicode=True,width=1000000)).encode()
                assert serialization_format(old)==serialization_format(payload)
                staged[p],staged[p+'.meta']=payload,meta
                outputs.append(dict(path=p,sha256=sha(payload),meta_sha256=sha(meta),source=apk.provenance(obj),object_sha256=sha(obj.get_raw_data()),
                    format='Same complete current native material field schema and installed shader/atlas references; direct replacement'))
                dependencies[key]=dict(path=p,sha256=sha(payload),meta_sha256=sha(meta),source=apk.provenance(obj),object_sha256=sha(obj.get_raw_data()))
                return
            row,=candidates[guid];p=row['path'];raw,meta=read(p),read(p+'.meta')
            choices=[proof for proof in row['proofs'] if proof['sha256'] in (sha(raw),sha(raw.replace(b'\r\n',b'\n')))]
            assert choices,('Current dependency changed',p)
            actual=None
            for proof in choices:
                name=proof['receipt']
                if name not in receipts:
                    receipt_raw=historical(selection['head'],name);doc=json.loads(receipt_raw)
                    assert doc['manifest']==source.version;receipts[name]=(doc,sha(receipt_raw))
                doc,digest=receipts[name]
                if obj.type.name=='Font':
                    matches=raw==ttf_bytes
                else:matches=native_match(doc,obj,apk)
                if matches:actual=dict(path=name,revision=selection['head'],sha256=digest,record_pointer=proof['pointer']);break
            assert actual,('Actual current native dependency unbound',p,obj.type.name)
            dependencies[key]=dict(path=p,sha256=sha(raw),meta_sha256=sha(meta),current_receipt=actual,
                source=apk.provenance(obj),object_sha256=sha(obj.get_raw_data()))

        targets=[r for r in removal['removal'] if r['kind']=='obsolete_payload' and r['path'].endswith('.asset')
                 and any(r['path'].endswith(s) for s in ('/FZY4K-Dynamic.asset','/FZY4K SDF - dynamic.asset'))]
        for row in targets:
            path=row['path']
            if (ROOT/path).exists():continue
            try:
                old=historical(removal['head'],path)
                if sha(old)!=row['sha256']:old=old.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
                assert sha(old)==row['sha256'];meta=historical(removal['head'],path+'.meta')
                docs=documents(old.decode('utf-8-sig').replace('\r\n','\n'));assert len(docs)==1
                local_id,=docs;before=docs[local_id]['MonoBehaviour'];value=deepcopy(before)
                assert before['m_Name']==fields['m_Name'] and before['m_Version']==fields['m_Version']
                def project(native_value,local,field=()):
                    if isinstance(native_value,dict):
                        if native_value.keys()=={'m_FileID','m_PathID'}:
                            if field==('m_Script',):
                                assert local==dict(fileID=11500000,guid='71c1514a6bd24e1e882cebbe1904ce04',type=3)
                                return local
                            if not native_value['m_PathID']:
                                if field==('m_SourceFontFile',) and local.get('guid'):
                                    dependency(local,ttf);return local
                                assert local==dict(fileID=0),field;return local
                            obj=pointer(native_value,native);dependency(local,obj);return local
                        assert isinstance(local,dict) and native_value.keys()<=local.keys(),field
                        result=deepcopy(local)
                        for key,child in native_value.items():result[key]=project(child,local[key],field+(key,))
                        return result
                    if isinstance(native_value,list):
                        assert isinstance(local,list) and (not native_value or local),field
                        return [project(child,local[min(i,len(local)-1)],field+(str(i),)) for i,child in enumerate(native_value)]
                    if field==('m_SourceFontFileGUID',) and local:
                        assert before['m_SourceFontFile']['guid']==local;return local
                    return int(native_value) if isinstance(native_value,bool) else native_value
                value=project(fields,value)
                payload=(f'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &{local_id}\n'+yaml.dump(dict(MonoBehaviour=value),Dumper=Dumper,sort_keys=False,allow_unicode=True,width=1000000)).encode()
                assert serialization_format(old)==serialization_format(payload), 'Font serialized field schema changed'
                if b'\r\n' in old:payload=payload.replace(b'\n',b'\r\n')
                staged[path],staged[path+'.meta']=payload,meta
                outputs.append(dict(path=path,sha256=sha(payload),meta_sha256=sha(meta),source=apk.provenance(native),object_sha256=sha(native.get_raw_data()),
                    format='Same TMP font version and complete serialized field schema; current glyph and metric contents; existing local references retained'))
                print('Prepared current dynamic font:',path,flush=True)
            except (AssertionError,KeyError,ValueError) as error:
                pending.append(dict(path=path,reason=str(error)));print('Pending dynamic font:',path,str(error),flush=True)
    assert outputs,'No complete current font selected'
    staged[RECEIPT]=encode(dict(manifest=source.version,apk_sha256=source.apk_sha256,native_inputs=union,
        inputs=[dict(path=p,sha256=h) for p,h in sorted(inputs.items())],dependencies=list(dependencies.values()),outputs=outputs,
        operation='Install previously used dynamic font assets from current native fields; local TTF references retain current source bytes for dynamic glyph generation'))
    for p,raw in staged.items():
        target=work/'staged'/p;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
    (work/'install-plan.json').write_bytes(encode(dict(inputs=inputs,outputs={p:sha(v) for p,v in staged.items()})))
    (work/'pending.json').write_bytes(encode(pending));print(json.dumps(dict(fonts=len(outputs),pending=len(pending),work=str(work))))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('action',choices=('stage','install'))
    parser.add_argument('--work',required=True,type=Path);parser.add_argument('--removal-plan',type=Path);parser.add_argument('--selection',type=Path)
    args=parser.parse_args()
    if args.action=='stage':stage(args.work.resolve(),args.removal_plan.resolve(),args.selection.resolve())
    else:install(args.work.resolve())
