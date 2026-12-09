"""Stage all native hierarchy and field changes in the existing home quick-buy window."""
import argparse
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
from types import SimpleNamespace
import yaml
from bind_current_884_shifted_ui_prefabs import canonical
from bind_current_reindexed_control_subtrees import exact_numbers
from bind_current_unchanged_map14_prefab_graphs import graph
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records, sha
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from prepare_current_partner_native import documents

TARGETS = ('unity/Assets/Official/Home/UI/CurrencyWindows/ShopQuickBuyDialog.prefab',)
RECEIPT = 'assets/reference/current-home-quick-buy-window-source-manifest.json'
HISTORY = 'assets/reference/home-currency-windows-native-source-manifest.json'
OPTIONS_SCRIPT = 'unity/Assets/Game/Runtime/Official/HomeCurrencyWindowsUI/QuickBuyItemOptions.cs'


class PrefabDumper(yaml.SafeDumper):
    pass


def represent_mapping(dumper, value):
    pointer = 'fileID' in value and set(value) <= {'fileID', 'guid', 'type'}
    return dumper.represent_mapping('tag:yaml.org,2002:map', value, flow_style=pointer or set(value) == {'rid'})


PrefabDumper.add_representer(dict, represent_mapping)


def stage(work):
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    dirty = set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    inputs = {}
    def read(path):
        assert path not in dirty, ('Concurrent edit',path)
        raw=(ROOT/path).read_bytes();inputs[path]=sha(raw);return raw
    source=OfficialSource();history=json.loads(read(HISTORY));target,=TARGETS
    raw,meta=read(target),read(target+'.meta')
    assert history['installed_output_sha256'][target] == sha(raw)
    selected,=[r for r in history['native_recovery']['prefabs'] if r['name']=='ShopQuickBuyDialog']
    original=selected['originalSource'];cab,pid=selected['originalRoot'].split(':')
    bundle=work/(original['bundle_hash']+'.bundle');old_raw=bundle.read_bytes()
    assert sha(old_raw)==original.get('bundle_sha256',original.get('raw_sha256')) and hashlib.md5(old_raw).hexdigest()==original['bundle_hash']
    assert len(old_raw)==original.get('bundle_size',original.get('raw_size'))
    env=UnityPy.load(Apk.decode(old_raw));env.path=str(work/'quick-buy-raw-only');(work/'quick-buy-raw-only').mkdir(exist_ok=True)
    previous,=[o for o in env.objects if o.assets_file.name.lower()==cab.lower() and str(o.path_id)==pid]
    code=json.loads(read((source.prepared_path/'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code['manifest']==source.version and code['apk_sha256']==source.apk_sha256
    for name,row in code['assemblies'].items():
        assert sha(read((source.prepared_path/'native-conversion/inputs/Managed'/name).relative_to(ROOT).as_posix()))==row['decoded_sha256']
    assert sha(read((source.prepared_path/'official-code/global-metadata.dat').relative_to(ROOT).as_posix()))==code['metadata_sha256']
    schemas=CurrentSchemas(source.prepared_path/'native-conversion/inputs/Managed')
    local=documents(raw.decode('utf-8-sig'));mapping={}
    def visit(obj, local_id):
        go=obj.read();body=local[local_id]['GameObject'];assert go.m_Name==body['m_Name']
        mapping[str(obj.path_id)]=local_id
        components=[p.component.deref() for p in go.m_Component];installed=[p['component']['fileID'] for p in body['m_Component']]
        assert len(components)==len(installed)
        for component,key in zip(components,installed):
            assert component.type.name==next(iter(local[key]))
            assert str(component.path_id) not in mapping
            mapping[str(component.path_id)]=key
        a=components[0].read();b=next(iter(local[installed[0]].values()))
        assert len(a.m_Children)==len(b['m_Children'])
        for child,key in zip(a.m_Children,b['m_Children']):
            visit(child.read().m_GameObject.deref(),next(iter(local[key['fileID']].values()))['m_GameObject']['fileID'])
    visit(previous,history['roots']['ShopQuickBuyDialog']['fileID'])
    assert set(mapping.values())==set(local)
    updated=copy.deepcopy(local);changes=[];bindings=[];native=[]
    lookup=json.loads((work/'catalog-reference-guid-paths.json').read_bytes())
    selection=json.loads((work/'quick-buy-source-selection.json').read_bytes())
    covered={r['path']:r['proofs'] for r in selection['covered']}
    clips=json.loads(read('assets/reference/current-native-animation-assets-source-manifest.json'))
    assert clips['manifest']==source.version
    with CurrentNativeApk(source.prepared_path/'native-conversion',source.version) as apk:
        current,=[o for o in apk.objects(original['bundle']) if o.assets_file.name.lower()==cab.lower() and str(o.path_id)==pid]
        before,after=graph(previous),graph(current)
        assert set(mapping)==set(before)
        removed,added=set(before)-set(after),set(after)-set(before)
        assert len(removed)==1 and len(added)==50 and len(after)==438
        next_id=114000000000000001
        for key in sorted(added):
            while next_id in local:next_id+=1
            mapping[key]=next_id;next_id+=1
        old_external=[x.path for x in previous.assets_file.externals];new_external=[x.path for x in current.assets_file.externals]
        def typed(obj, counterpart=None):
            if obj.type.name!='MonoBehaviour':return obj.read_typetree(check_read=True)
            if counterpart is not None and counterpart.read(check_read=False).m_Script.read().m_ClassName=='SetCountSlider':
                from UnityPy.helpers.TypeTreeNode import TypeTreeNode
                script=counterpart.read(check_read=False).m_Script.read();schemas.tree(script.m_AssemblyName,'SetCountSlider')
                nodes=[];skip=False
                for node in schemas.cache[script.m_AssemblyName+':SetCountSlider']:
                    if node['level']==1:skip=node['name'] in {'mCountFormatKey','mZeroCountFormatKey'}
                    if not skip:nodes.append(node)
                return obj.read_typetree(nodes=TypeTreeNode.from_list([TypeTreeNode(n['level'],n['type'],n['name'],0,0,m_MetaFlag=n['flags']) for n in nodes]),check_read=True)
            if counterpart is not None and counterpart.read(check_read=False).m_Script.read().m_ClassName=='QuickBuyDialog':
                from UnityPy.helpers.TypeTreeNode import TypeTreeNode
                script=counterpart.read(check_read=False).m_Script.read()
                schemas.tree(script.m_AssemblyName,'QuickBuyDialog')
                tree=copy.deepcopy(schemas.cache[script.m_AssemblyName+':QuickBuyDialog'])
                at=next(i for i,n in enumerate(tree) if n['level']==1 and n['name']=='mItemOptions')
                end=next(i for i in range(at+1,len(tree)) if tree[i]['level']==1)
                pointer=copy.deepcopy(tree[at:end]);tree[at]['name']='mIconSlot';tree[at]['type']='PPtr<Transform>'
                pointer[0]['name']='mCurrentCountTxt';pointer[0]['type']='PPtr<TextMeshProUGUI>'
                tree[end:end]=pointer
                return obj.read_typetree(nodes=TypeTreeNode.from_list([TypeTreeNode(n['level'],n['type'],n['name'],0,0,m_MetaFlag=n['flags']) for n in tree]),check_read=True)
            return schemas.read(obj if counterpart is None else SimpleNamespace(assets_file=obj.assets_file,read=counterpart.read,read_typetree=obj.read_typetree))
        def equal(a,b):return exact_numbers(canonical(a,old_external))==exact_numbers(canonical(b,new_external))
        def external_pointer(value):
            obj=UnityPy.classes.PPtr(**value,assetsfile=current.assets_file).deref()
            key=obj.assets_file.name.lower()+':'+str(obj.path_id)
            if key in history['objects']:
                record=history['objects'][key]
                guid=history.get('isolated_serialization_guids',{}).get(record['guid'],record['guid'])
                path,=lookup[guid]
                proofs=[r for r in covered[path] if r['manifest']==source.version]
                digest=sha(read(path));metadata=read(path+'.meta')
                proof=next(r for r in proofs if r['sha256'] in (digest,sha((ROOT/path).read_bytes().replace(b'\r\n',b'\n'))))
                owner=json.loads(read(proof['receipt']))
                assert (path,proof['sha256'],source.version,proof['pointer'],proof.get('meta_sha256')) in set(records(owner))
                if proof.get('meta_sha256'):assert sha(metadata)==proof['meta_sha256']
            else:
                options=[r for r in clips['outputs'] if r['cab'].lower()==obj.assets_file.name.lower() and r['source']['path_id']==str(obj.path_id)]
                if not options and obj.type.name=='Sprite':
                    receipt='assets/reference/current-existing-sprites-source-manifest.json';owner=json.loads(read(receipt))
                    record,=[r for r in owner['sprites'] if r['source']==apk.provenance(obj)]
                    assert record['object_sha256']==sha(obj.get_raw_data())
                    options=[dict(record,original_sha256=record['object_sha256'])]
                    proof=dict(receipt=receipt,source=record['source'])
                elif not options:
                    receipt='assets/reference/character-creation/current-trial-selection-animation-source-manifest.json'
                    owner=json.loads(read(receipt))
                    assert owner['native_clip']['source']==apk.provenance(obj) and owner['native_clip']['sha256']==sha(obj.get_raw_data()),(key,obj.type.name,obj.peek_name(),apk.provenance(obj))
                    record,=owner['outputs'];proof=dict(receipt=receipt,source=owner['native_clip'])
                else:
                    record,=options
                    assert record['source']==apk.provenance(obj) and record['original_sha256']==sha(obj.get_raw_data())
                    if obj.type.name!='Sprite':proof=dict(receipt='assets/reference/current-native-animation-assets-source-manifest.json',source=record['source'])
                path=record['path'];payload=read(path);metadata=read(path+'.meta')
                assert sha(payload)==record['sha256'] and sha(metadata)==record['meta_sha256']
                guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})',metadata)[1].decode()
            payload=(ROOT/path).read_bytes();header,=re.findall(rb'(?m)^--- !u!\d+ &(-?\d+)',payload)
            bindings.append(dict(native=key,source=apk.provenance(obj),object_sha256=sha(obj.get_raw_data()),path=path,sha256=sha(payload),proof=proof))
            return dict(fileID=int(header),guid=guid,type=2)
        def convert(value):
            if isinstance(value,dict):
                if set(value)=={'m_FileID','m_PathID'}:
                    if value['m_PathID']==0:return dict(fileID=0)
                    if value['m_FileID']==0 and str(value['m_PathID']) in mapping:return dict(fileID=mapping[str(value['m_PathID'])])
                    return external_pointer(value)
                if value=={'class':'StateGameObjectConfig','ns':'','asm':'Framework'}:
                    return dict(**{'class':'WorldStateGameObjectConfig','ns':'Zjcs.Official.WorldUI','asm':'Zjcs.Official.WorldUI'})
                return {k:convert(v) for k,v in value.items()}
            if isinstance(value,list):return [convert(x) for x in value]
            return value
        def deltas(a,b,path=()):
            if equal(a,b):return []
            if isinstance(a,dict) and isinstance(b,dict):
                if set(a)=={'m_FileID','m_PathID'}:return [(path,b)]
                assert a.keys()==b.keys(),path
                return [d for k in a for d in deltas(a[k],b[k],path+(k,))]
            if isinstance(a,list) and isinstance(b,list) and len(a)==len(b):return [d for i in range(len(a)) for d in deltas(a[i],b[i],path+(i,))]
            return [(path,b)]
        for key in sorted(set(before)&set(after)):
            a,b=previous.assets_file.objects[int(key)],current.assets_file.objects[int(key)]
            assert a.type.name==b.type.name
            try:left,right=typed(a,b),typed(b)
            except Exception as error:raise RuntimeError((key,a.type.name,b.read(check_read=False).m_Script.read().m_ClassName if b.type.name=='MonoBehaviour' else '',a.byte_size,b.byte_size)) from error
            if b.type.name=='MonoBehaviour' and b.read(check_read=False).m_Script.read().m_ClassName=='QuickBuyDialog':
                assert set(left)-set(right)=={'mIconSlot','mCurrentCountTxt'} and set(right)-set(left)=={'mItemOptions'}
                body=updated[mapping[key]]['MonoBehaviour'];del body['mIconSlot'];del body['mCurrentCountTxt']
                body['mItemOptions']=convert(right['mItemOptions'])
                left={k:v for k,v in left.items() if k not in {'mIconSlot','mCurrentCountTxt'}}
                right={k:v for k,v in right.items() if k!='mItemOptions'}
                changes.append(dict(native_id=key,field=['mItemOptions'],removed_fields=['mIconSlot','mCurrentCountTxt']))
            if b.type.name=='MonoBehaviour' and b.read(check_read=False).m_Script.read().m_ClassName=='SetCountSlider':
                assert set(right)-set(left)=={'mCountFormatKey','mZeroCountFormatKey'}
                for field in sorted(set(right)-set(left)):
                    updated[mapping[key]]['MonoBehaviour'][field]=right[field];changes.append(dict(native_id=key,field=[field]))
                right={k:v for k,v in right.items() if k in left}
            differences=deltas(left,right)
            for path,value in differences:
                assert path and path[0]!='m_Script',(key,path)
                parent=updated[mapping[key]][b.type.name]
                for part in path[:-1]:parent=parent[part]
                parent[path[-1]]=convert(value)
                changes.append(dict(native_id=key,local_id=mapping[key],field=list(path)))
            native.append(dict(path_id=key,type=b.type.name,previous_sha256=before[key],sha256=after[key],fields_sha256=sha(json.dumps(exact_numbers(canonical(right,new_external)),sort_keys=True).encode())))
        for key in removed:
            obj=previous.assets_file.objects[int(key)]
            assert obj.type.name=='MonoBehaviour' and obj.read(check_read=False).m_Script.read().m_ClassName=='UIBloomGroup'
            del updated[mapping[key]]
        new_native=[]
        for key in sorted(added):
            obj=current.assets_file.objects[int(key)];fields=typed(obj)
            body=dict(m_ObjectHideFlags=0,m_CorrespondingSourceObject=dict(fileID=0),m_PrefabInstance=dict(fileID=0),m_PrefabAsset=dict(fileID=0))
            if obj.type.name=='MonoBehaviour':
                script=obj.read(check_read=False).m_Script.read();full=(script.m_Namespace+'.' if script.m_Namespace else '')+script.m_ClassName
                if full=='QuickBuyItemOptions':
                    pointer=dict(fileID=11500000,guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})',(ROOT/(OPTIONS_SCRIPT+'.meta')).read_bytes())[1].decode(),type=3)
                else:
                    pointer=history['script_bindings'][full]['pointer']
                    script_path=history['script_bindings'][full]['path'];read(script_path);read(script_path+'.meta')
                body.update(m_EditorHideFlags=0,m_EditorClassIdentifier='')
                body.update({k:convert(v) for k,v in fields.items() if k!='m_Script'});body['m_Script']=pointer
            else:body.update(convert(fields))
            updated[mapping[key]]={obj.type.name:body}
            new_native.append(dict(path_id=key,type=obj.type.name,sha256=sha(obj.get_raw_data()),fields=fields,class_id=obj.type.value))
        current_source=apk.provenance(current)
        assert sha(read(apk.native_union_identity['path']))==apk.native_union_identity['sha256']
    sections=[]
    for match in re.finditer(rb'(?ms)^--- !u!(\d+) &(-?\d+)\r?\n.*?(?=^--- !u!|\Z)',raw):
        key=int(match[2])
        if key not in updated:continue
        if updated[key]==local[key]:sections.append(match[0]);continue
        body=yaml.dump(updated[key],Dumper=PrefabDumper,allow_unicode=True,sort_keys=False,width=1000000)
        sections.append(b'--- !u!'+match[1]+b' &'+match[2]+b'\n'+body.encode())
    for row in new_native:
        key=mapping[row['path_id']]
        sections.append(b'--- !u!'+str(row['class_id']).encode()+b' &'+str(key).encode()+b'\n'+yaml.dump(updated[key],Dumper=PrefabDumper,allow_unicode=True,sort_keys=False,width=1000000).encode())
    candidate=raw[:raw.index(b'--- !u!')]+b''.join(sections)
    parsed=documents(candidate.decode('utf-8-sig'));assert parsed==updated and len(parsed)==len(after)
    for key in removed:assert not re.search(rb'fileID: '+str(mapping[key]).encode()+rb'\b',candidate)
    staged=work/'home-quick-buy-window-candidate.prefab';assert not staged.exists() or staged.read_bytes()==candidate;staged.write_bytes(candidate)
    for path in ('official-source.json',Path(__file__).relative_to(ROOT).as_posix(),'scripts/current_component_schemas.py','scripts/current_native_apk.py','scripts/prepare_current_partner_native.py','scripts/bind_current_reindexed_control_subtrees.py','scripts/bind_current_884_shifted_ui_prefabs.py'):
        read(path)
    for path,digest in inputs.items():assert sha((ROOT/path).read_bytes())==digest,path
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,outputs=[dict(path=target,previous_sha256=sha(raw),sha256=sha(candidate),meta_sha256=sha(meta),staged=staged.relative_to(ROOT).as_posix())],
        format_changed=True,installed=False,historical_source=original,current_source=current_source,historical_bundle_sha256=sha(old_raw),mapping=mapping,removed_native=sorted(removed),added_native=new_native,native_objects=native,changes=changes,external_bindings=bindings,
        operation='Only the existing complete 884 quick-buy window is selected. Authenticate its historical hierarchy and installed projection, decode both native graphs completely, and apply all current fields and hierarchy changes. Historical QuickBuyDialog and SetCountSlider layouts retain only their authenticated historical fields, with complete native-byte consumption. Preserve unchanged local adapters, GUIDs and object IDs; reuse independently authenticated current external dependencies. The current item-options component and group purchase transactions require isolated import, interaction, persistence and render validation before installation.')
    (work/'home-quick-buy-window-plan.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf-8')
    print('Staged complete current quick-buy window:',len(before),'->',len(after),'objects;',len(changes),'changed fields',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    stage(parser.parse_args().work.resolve())
