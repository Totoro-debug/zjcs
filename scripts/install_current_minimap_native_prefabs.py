"""Reinstall selected, previously used prefabs from current complete native fields."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import struct
import subprocess

import yaml

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from home_native_cache_verification import code_receipt_matches
from install_current_map_scene_tiles import ROOT, historical, sha, encode, install
from inventory_resource_source_versions import records
from official_source import OfficialSource
from prepare_current_partner_native import PartnerNativeRecovery, documents
from refresh_current_battle_bgm_assets import Dumper


RECEIPT='assets/reference/official-map/current-minimap-native-prefabs-source-manifest.json'
GROUPS=('NativeMiniMapMarks','NativeMiniMapResourcePoints','NativeMiniMapDescriptions',
        'NativeMiniMapFilter','NativeMiniMapMarkDialogs','NativeMiniMapWindows')


class PackedEnumArray(str):
    """Keep Unity's unquoted little-endian enum-array scalar spelling."""


Dumper.add_representer(PackedEnumArray,lambda dumper,value:
    dumper.represent_scalar('tag:yaml.org,2002:int',str(value)))


def stage(work,removal_path,selection_path,receipt=RECEIPT,only_names=None,groups=GROUPS,dependency_receipts=(),script_aliases=None):
    assert work.parent==(ROOT/'output/validation').resolve()
    work.mkdir(exist_ok=True)
    assert not (ROOT/receipt).exists()
    source=OfficialSource();cache=source.prepared_path/'native-conversion'
    removal=json.loads(removal_path.read_bytes());selection=json.loads(selection_path.read_bytes())
    assert removal['manifest']==selection['manifest']==source.version
    targets=[r for r in removal['removal'] if r['kind']=='obsolete_payload' and r['path'].endswith('.prefab')
             and any('/'+name+'/' in r['path'] for name in groups) and not (ROOT/r['path']).exists()]
    if only_names:targets=[r for r in targets if Path(r['path']).stem in only_names]
    inputs,outputs,pending,staged={ },[],[],{}
    def read(path):
        raw=(ROOT/path).read_bytes()
        assert path not in inputs or inputs[path]==sha(raw),path
        inputs[path]=sha(raw);return raw
    checkpoint_path=(cache/'native-export-source-manifest.json').relative_to(ROOT).as_posix()
    checkpoint=json.loads(read(checkpoint_path))
    assert checkpoint['manifest']==source.version
    assert code_receipt_matches(source.prepared_path/'code-manifest.json',checkpoint['code_manifest_sha256'],source.version)
    code_path=(source.prepared_path/'code-manifest.json').relative_to(ROOT).as_posix();read(code_path)
    verified={r['path']:r['sha256'] for r in checkpoint['outputs']}
    candidates={};scripts={};receipts={};dependencies={};managed_types={}
    for row in selection['covered']:
        path=row['path'];meta=ROOT/(path+'.meta')
        if not (ROOT/path).is_file() or not meta.is_file():continue
        guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})',meta.read_bytes())
        if guid:candidates.setdefault(guid[1].decode(),[]).append(row)
    for path in subprocess.check_output(['git','ls-files','-z','unity/Assets/Game','unity/Packages'],cwd=ROOT).decode().split('\0'):
        if path.endswith('.cs.meta') and (ROOT/path).is_file():
            guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})',(ROOT/path).read_bytes())
            if guid:scripts[guid[1].decode()]=path[:-5]
    for base in (ROOT/'unity/Library/PackageCache').glob('*'):
        if not base.name.startswith(('com.unity.ugui@','com.unity.textmeshpro@')):continue
        for meta in base.rglob('*.cs.meta'):
            guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})',meta.read_bytes())
            if guid:scripts[guid[1].decode()]=meta.relative_to(ROOT).as_posix()[:-5]
    for dependency_receipt in dict.fromkeys(([RECEIPT] if (ROOT/RECEIPT).is_file() else [])+list(dependency_receipts)):
        current_raw=read(dependency_receipt);current=json.loads(current_raw)
        assert current['manifest']==source.version
        for index,row in enumerate(current['outputs']):
            path=row['path'];meta=read(path+'.meta');guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})',meta)[1].decode()
            proof=dict(receipt=dependency_receipt,pointer='/outputs/'+str(index),sha256=row['sha256'],meta_sha256=row['meta_sha256'],current=True)
            existing=[r for r in candidates.get(guid,[]) if r['path']==path]
            if existing:existing[0]['proofs'].append(proof)
            else:candidates.setdefault(guid,[]).append(dict(path=path,proofs=[proof]))

    def dependency(ref,native_class=None):
        guid=ref['guid']
        if guid.startswith('0000000000000000'):return
        if guid in dependencies:return
        if guid in scripts:
            path=scripts[guid];raw=read(path);meta=read(path+'.meta')
            assert ref['fileID']==11500000
            if native_class:
                text=raw.decode('utf-8-sig')
                alias=(script_aliases or {}).get(native_class)
                assert re.search(r'\bclass\s+'+re.escape(native_class)+r'\b',text) or re.search(
                    r'Port of UnityEngine\.UI\.Ext\.'+re.escape(native_class)+r'\b',text) or (
                    alias==path and re.search(r'\bclass\s+'+re.escape(Path(path).stem)+r'\b',text)), (path,native_class)
            dependencies[guid]=dict(path=path,sha256=sha(raw),meta_sha256=sha(meta),kind='Existing local MonoScript',
                native_class=native_class,explicit_adapter=(script_aliases or {}).get(native_class)==path)
            return
        rows=candidates.get(guid,[])
        assert len(rows)==1, ('Current dependency missing or ambiguous',guid)
        row=rows[0];path=row['path'];raw=read(path);meta=read(path+'.meta')
        choices=[p for p in row['proofs'] if p['sha256'] in (sha(raw),sha(raw.replace(b'\r\n',b'\n')))]
        assert choices, ('Dependency changed',path)
        p=choices[0];name=p['receipt']
        if name not in receipts:
            receipt_raw=read(name) if p.get('current') else historical(selection['head'],name);doc=json.loads(receipt_raw)
            assert doc['manifest']==source.version
            receipts[name]=(doc,sha(receipt_raw),set((p,h,v) for p,h,v,_,_ in records(doc)))
        doc,digest,record_set=receipts[name]
        assert (path,p['sha256'],source.version) in record_set,path
        if p.get('meta_sha256'):
            assert p['meta_sha256'] in (sha(meta),sha(meta.replace(b'\r\n',b'\n'))),path
        proof=dict(path=name,sha256=digest,record_pointer=p['pointer'])
        if not p.get('current'):proof['revision']=selection['head']
        dependencies[guid]=dict(path=path,sha256=sha(raw),meta_sha256=sha(meta),current_receipt=proof)

    with CurrentNativeApk(cache,source.version) as apk:
        assert apk.native_union_identity['sha256']==checkpoint['input_manifest_sha256']
        recovery=object.__new__(PartnerNativeRecovery)
        recovery.apk=apk;recovery.cache=cache;recovery.native=cache/'native-export/ExportedProject/Assets'
        recovery.export_name='native-export';recovery.native_verified=verified;recovery.cached={};recovery.typed={}
        recovery.schema_managed=cache/'inputs/Managed';recovery.schemas=CurrentSchemas(recovery.schema_managed)
        recovery.outputs=[];recovery.proof={'prefabs':[]};recovery.bundle='';recovery.objects=[]
        union=apk.native_union_identity
        for target in targets:
            path=target['path'];group=next(g for g in groups if '/'+g+'/' in path)
            relative=path.split('/'+group+'/',1)[1]
            try:
                assert not (ROOT/(path+'.meta')).exists(),path
                old=historical(removal['head'],path)
                if sha(old)!=target['sha256']:old=old.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
                assert sha(old)==target['sha256']
                meta=historical(removal['head'],path+'.meta')
                subtree_name=None
                if Path(relative).name=='ResourcePointManager.prefab':
                    relative='Prefabs/Map/Map_13/MiniMap/MiniMap_13.prefab'
                    subtree_name='MiniMapResourcePointManager'
                if 'ExportedProject/Assets/'+relative not in verified:
                    # Some existing local directories flattened the official
                    # path. Resolve only a unique authenticated native export;
                    # the complete object/field comparison below still applies.
                    matches=[name for name in verified if name.startswith('ExportedProject/Assets/')
                             and Path(name).name==Path(relative).name]
                    assert len(matches)==1,('Native export path is missing or ambiguous',relative,matches)
                    relative=matches[0].removeprefix('ExportedProject/Assets/')
                for suffix in ('','.meta'):
                    name='ExportedProject/Assets/'+relative+suffix
                    assert sha(read((cache/'native-export'/name).relative_to(ROOT).as_posix()))==verified[name]
                source_meta=(recovery.native/(relative+'.meta')).read_bytes()
                bundle=re.search(rb'(?m)^  assetBundleName: (\S+)',source_meta)[1].decode()+'.bundle'
                if subtree_name:
                    native_docs=documents((recovery.native/relative).read_text('utf-8-sig'))
                    native_root,=[pid for pid,doc in native_docs.items() if doc.get('GameObject',{}).get('m_Name')==subtree_name]
                    original,=[obj for obj in apk.objects(bundle) if obj.type.name=='GameObject' and obj.peek_name()==subtree_name]
                    recovery.recover(subtree_name,work/'recovered',bundle=bundle,native_relative=relative,source_root=original,native_root_id=native_root)
                else:recovery.recover(Path(relative).stem,work/'recovered',bundle=bundle,native_relative=relative)
                _,_,data,record=recovery.outputs[-1]
                a=documents(old.decode('utf-8-sig').replace('\r\n','\n'));b=deepcopy(data['documents'])
                assert a.keys()==b.keys(), 'Hierarchy object IDs changed'
                for pid,doc in b.items():
                    translator=doc.get('MonoBehaviour',{}).get('translator')
                    if not isinstance(translator,dict):continue
                    old_block=re.search(rb'(?ms)^--- !u!\d+ &'+str(pid).encode()+rb'\r?\n(.*?)(?=^--- !u!|\Z)',old)[1]
                    for field in ('layerMixModes','layerBlendModes'):
                        current_array=translator.get(field)
                        if not isinstance(current_array,list):continue
                        assert current_array and all(isinstance(v,int) for v in current_array)
                        original=re.search(rb'(?m)^    '+field.encode()+rb': ([a-fA-F0-9]+)\r?$',old_block)[1].decode()
                        packed=struct.pack('<'+'i'*len(current_array),*current_array).hex()
                        assert original.lower()==packed,('Packed native enum array changed',pid,field)
                        a[pid]['MonoBehaviour']['translator'][field]=PackedEnumArray(packed)
                        translator[field]=PackedEnumArray(packed)
                script_classes={row['nativeFileID']:row['type'] for row in data['scripts']}
                aliases={};pointer_bindings={};content_changes=[]

                def compare(before,after,field=(),pid=None):
                    if isinstance(before,dict) and isinstance(after,dict):
                        if after.keys()=={'class','ns','asm'} and before.keys()==after.keys():
                            if before==after:return
                            assert before['class']==after['class'] and before['ns'] and before['asm'],field
                            options=[p for p in scripts.values() if Path(p).stem==before['class']]
                            matches=[]
                            for p in options:
                                raw=read(p);text=raw.decode('utf-8-sig')
                                if not re.search(r'\bnamespace\s+'+re.escape(before['ns'])+r'\b',text):continue
                                folder=(ROOT/p).parent
                                while folder.is_relative_to(ROOT/'unity') and not list(folder.glob('*.asmdef')):folder=folder.parent
                                assembly,=folder.glob('*.asmdef')
                                if json.loads(read(assembly.relative_to(ROOT).as_posix()))['name']==before['asm']:matches.append(p)
                            assert len(matches)==1,('Managed type binding',before,matches)
                            key=json.dumps(after,sort_keys=True);aliases[key]=before
                            managed_types[key]=dict(original=after,local=before,path=matches[0],sha256=inputs[matches[0]])
                            return
                        if 'guid' in after:
                            assert before.keys()==after.keys(),field
                            if after['guid'].startswith('0000000000000000'):
                                assert before==after,field
                            else:
                                key=json.dumps(after,sort_keys=True)
                                assert key not in aliases or aliases[key]==before,field
                                aliases[key]=before
                                dependency(before,script_classes.get(pid) if field[-1:] == ('m_Script',) else None)
                            return
                        if after.keys()=={'originalCAB','originalPathID'}:
                            assert 'guid' in before,field
                            key=json.dumps(after,sort_keys=True)
                            assert key not in pointer_bindings or pointer_bindings[key]==before,field
                            pointer_bindings[key]=before;dependency(before);return
                        assert before.keys()==after.keys(), ('Fields changed',field,list(before.keys()-after.keys()),list(after.keys()-before.keys()))
                        for key in before:compare(before[key],after[key],field+(str(key),),pid)
                    elif isinstance(before,list) and isinstance(after,list):
                        if field[-1:]==('GoConfig',) and len(before)!=len(after):
                            def local_references(value):
                                if isinstance(value,dict):
                                    assert 'guid' not in value and 'originalPathID' not in value,field
                                    if value.keys()=={'fileID'}:assert not value['fileID'] or value['fileID'] in b,field
                                    else:
                                        for child in value.values():local_references(child)
                                elif isinstance(value,list):
                                    for child in value:local_references(child)
                            local_references(after)
                            content_changes.append(dict(field='/'.join(field),operation='Use complete current state-to-local-GameObject configuration'))
                            return
                        assert len(before)==len(after),('Array content changed',field)
                        for i,(x,y) in enumerate(zip(before,after)):compare(x,y,field+(str(i),),pid)
                    elif before is None and (after=='' or after==[] and field[-1:] == ('valueGuidInternal',)):return
                    elif isinstance(before,(float,int)) and isinstance(after,(float,int)):
                        assert struct.pack('<f',before)==struct.pack('<f',after),(field,before,after)
                    else:assert before==after,(field,before,after)

                for pid in a:compare(a[pid],b[pid],pid=pid)
                def remap(value):
                    if isinstance(value,dict):
                        key=json.dumps(value,sort_keys=True)
                        if key in aliases:return deepcopy(aliases[key])
                        if key in pointer_bindings:return deepcopy(pointer_bindings[key])
                        return {k:(None if k=='valueGuidInternal' and v==[] else remap(v)) for k,v in value.items()}
                    if isinstance(value,list):return [remap(v) for v in value]
                    return value
                b=remap(b)
                payload=b'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n'
                headers={int(pid):int(kind) for kind,pid in re.findall(rb'(?m)^--- !u!(\d+) &(-?\d+)',old)}
                for pid,doc in b.items():payload+=f'--- !u!{headers[pid]} &{pid}\n'.encode()+yaml.dump(doc,Dumper=Dumper,sort_keys=False,allow_unicode=True,width=1000000).encode()
                from install_current_weapon_prefabs import schemas as serialized_schemas
                assert serialized_schemas(old)==serialized_schemas(payload), 'Serialized component layout changed'
                if b'\r\n' in old:payload=payload.replace(b'\n',b'\r\n')
                staged[path],staged[path+'.meta']=payload,meta
                graph=[]
                for identity,local_id in data['objectMap'].items():
                    cab,pid=identity.rsplit(':',1)
                    owner=apk.env.get_cab(cab)
                    if owner is None:owner=apk.env.get_cab(next(o.assets_file.name for o in apk.objects(bundle) if o.assets_file.name.lower()==cab))
                    obj=owner.objects[int(pid)]
                    graph.append(dict(source=apk.provenance(obj),object_sha256=sha(obj.get_raw_data()),local_file_id=local_id,type=obj.type.name))
                outputs.append(dict(path=path,sha256=sha(payload),meta_sha256=sha(meta),source=record['originalSource'],objects=graph,
                    content_changes=content_changes,
                    format='Same complete native hierarchy, serialized fields and bindings; direct replacement'))
            except (AssertionError,KeyError,ValueError,StopIteration,FileNotFoundError) as error:
                pending.append(dict(path=path,reason=str(error)))
                print('Pending original prefab:',path,str(error)[:250],flush=True)
    assert outputs,'No complete current prefabs selected'
    staged[receipt]=encode(dict(manifest=source.version,apk_sha256=source.apk_sha256,native_inputs=union,
        inputs=[dict(path=p,sha256=h) for p,h in sorted(inputs.items())],dependencies=dependencies,
        managed_type_bindings=list(managed_types.values()),outputs=outputs,
        operation='Reinstall only selected previously used prefabs with complete current fields and existing reference identities'))
    for path,raw in staged.items():
        dest=work/'staged'/path;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
    (work/'install-plan.json').write_bytes(encode(dict(inputs=inputs,outputs={p:sha(v) for p,v in staged.items()})))
    (work/'pending.json').write_bytes(encode(pending))
    print(json.dumps(dict(installed_candidates=len(outputs),pending=len(pending),work=str(work))))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('action',choices=('stage','install'))
    parser.add_argument('--work',required=True,type=Path);parser.add_argument('--removal-plan',type=Path);parser.add_argument('--selection',type=Path)
    parser.add_argument('--receipt',default=RECEIPT)
    parser.add_argument('--only-name',action='append')
    parser.add_argument('--group',action='append',help='Existing asset directory containing the native export-relative paths')
    parser.add_argument('--dependency-receipt',action='append',default=[])
    parser.add_argument('--script-alias',action='append',default=[],metavar='NATIVE_CLASS=EXISTING_SCRIPT_PATH')
    args=parser.parse_args()
    if args.action=='stage':stage(args.work.resolve(),args.removal_plan.resolve(),args.selection.resolve(),args.receipt,args.only_name,args.group or GROUPS,
                                 args.dependency_receipt,dict(item.split('=',1) for item in args.script_alias))
    else:install(args.work.resolve())
