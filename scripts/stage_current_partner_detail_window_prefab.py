"""Stage all native hierarchy and field changes in the existing partner detail window."""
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

TARGETS = ('unity/Assets/Official/Partners/UI/DetailWindow/NpcDetailPanel.prefab',)
RECEIPT = 'assets/reference/current-partner-detail-window-prefab-source-manifest.json'
HISTORY = 'assets/reference/partner-detail-window-native-source-manifest.json'
QUALITY_SCRIPT = 'unity/Assets/Game/Runtime/Official/TreasureIconUI/ItemIconTreasureQualityEffect.cs'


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
    selected,=[r for r in history['native_recovery']['prefabs'] if r['name']=='NpcDetailPanel']
    original=selected['originalSource'];cab,pid=selected['originalRoot'].split(':')
    bundle=work/(original['bundle_hash']+'.bundle');old_raw=bundle.read_bytes()
    assert sha(old_raw)==original['bundle_sha256'] and hashlib.md5(old_raw).hexdigest()==original['bundle_hash']
    assert len(old_raw)==original['bundle_size']
    env=UnityPy.load(Apk.decode(old_raw));env.path=str(work)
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
    visit(previous,history['roots']['NpcDetailPanel']['fileID'])
    assert set(mapping.values())==set(local)
    updated=copy.deepcopy(local);changes=[];bindings=[];native=[]
    lookup=json.loads((work/'catalog-reference-guid-paths.json').read_bytes())
    selection=json.loads((work/'resource-source-selection.json').read_bytes())
    covered={r['path']:r['proofs'] for r in selection['covered']}
    clips=json.loads(read('assets/reference/current-native-animation-assets-source-manifest.json'))
    assert clips['manifest']==source.version
    with CurrentNativeApk(source.prepared_path/'native-conversion',source.version) as apk:
        current,=[o for o in apk.objects(original['bundle']) if o.assets_file.name.lower()==cab.lower() and str(o.path_id)==pid]
        before,after=graph(previous),graph(current)
        assert set(mapping)==set(before)
        removed,added=set(before)-set(after),set(after)-set(before)
        assert len(removed)==13 and len(added)==1 and len(after)==3230
        next_id=114000000000000001
        for key in added:
            while next_id in local:next_id+=1
            mapping[key]=next_id
        old_external=[x.path for x in previous.assets_file.externals];new_external=[x.path for x in current.assets_file.externals]
        def typed(obj, counterpart=None):
            if obj.type.name!='MonoBehaviour':return obj.read_typetree(check_read=True)
            return schemas.read(obj if counterpart is None else SimpleNamespace(assets_file=obj.assets_file,read=counterpart.read,read_typetree=obj.read_typetree))
        def equal(a,b):return exact_numbers(canonical(a,old_external))==exact_numbers(canonical(b,new_external))
        def external_pointer(value):
            obj=UnityPy.classes.PPtr(**value,assetsfile=current.assets_file).deref()
            key=obj.assets_file.name.lower()+':'+str(obj.path_id)
            if key in history['objects']:
                record=history['objects'][key]
                guid=history['isolated_serialization_guids'].get(record['guid'],record['guid'])
                path,=lookup[guid]
                proofs=[r for r in covered[path] if r['manifest']==source.version]
                digest=sha(read(path));metadata=read(path+'.meta')
                proof=next(r for r in proofs if r['sha256'] in (digest,sha((ROOT/path).read_bytes().replace(b'\r\n',b'\n'))))
                owner=json.loads(read(proof['receipt']))
                assert (path,proof['sha256'],source.version,proof['pointer'],proof.get('meta_sha256')) in set(records(owner))
                if proof.get('meta_sha256'):assert sha(metadata)==proof['meta_sha256']
            else:
                record,=[r for r in clips['outputs'] if r['cab'].lower()==obj.assets_file.name.lower() and r['source']['path_id']==str(obj.path_id)]
                assert record['source']==apk.provenance(obj) and record['original_sha256']==sha(obj.get_raw_data())
                path=record['path'];payload=read(path);metadata=read(path+'.meta')
                assert sha(payload)==record['sha256'] and sha(metadata)==record['meta_sha256']
                guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})',metadata)[1].decode();proof=dict(receipt='assets/reference/current-native-animation-assets-source-manifest.json',source=record['source'])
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
            left,right=typed(a,b),typed(b)
            differences=deltas(left,right)
            for path,value in differences:
                assert path[0] in {'m_Component','m_Children','m_fontAsset','m_sharedMaterial','m_text','m_fontSize','m_SizeDelta','m_Animations'},(key,path)
                parent=updated[mapping[key]][b.type.name]
                for part in path[:-1]:parent=parent[part]
                parent[path[-1]]=convert(value)
                changes.append(dict(native_id=key,local_id=mapping[key],field=list(path)))
            native.append(dict(path_id=key,type=b.type.name,previous_sha256=before[key],sha256=after[key],fields_sha256=sha(json.dumps(exact_numbers(canonical(right,new_external)),sort_keys=True).encode())))
        for key in removed:
            obj=previous.assets_file.objects[int(key)]
            if obj.type.name=='GameObject':assert obj.peek_name()=='OverrideMask'
            elif obj.type.name=='MonoBehaviour':assert obj.read(check_read=False).m_Script.read().m_ClassName in {'UIBloomGraphicElement','UIBloomGroup','LayoutElement','Image'}
            else:assert obj.type.name in {'RectTransform','CanvasRenderer'}
            del updated[mapping[key]]
        key,=added;obj=current.assets_file.objects[int(key)];fields=typed(obj)
        assert obj.type.name=='MonoBehaviour' and obj.read(check_read=False).m_Script.read().m_ClassName=='ItemIconTreasureQualityEffect'
        assert obj.read(check_read=False).m_GameObject.read().m_Name=='NpcTreasureIcon'
        script_meta=read(QUALITY_SCRIPT+'.meta');read(QUALITY_SCRIPT)
        script_guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})',script_meta)[1].decode()
        fields={k:convert(v) for k,v in fields.items() if k!='m_Script'}
        body=dict(m_ObjectHideFlags=0,m_CorrespondingSourceObject=dict(fileID=0),m_PrefabInstance=dict(fileID=0),m_PrefabAsset=dict(fileID=0),m_EditorHideFlags=0,m_EditorClassIdentifier='')
        body.update(fields);body['m_Script']=dict(fileID=11500000,guid=script_guid,type=3)
        updated[mapping[key]]={'MonoBehaviour':body}
        new_native=dict(path_id=key,type=obj.type.name,sha256=sha(obj.get_raw_data()),fields=typed(obj))
        current_source=apk.provenance(current)
        assert sha(read(apk.native_union_identity['path']))==apk.native_union_identity['sha256']
    sections=[]
    for match in re.finditer(rb'(?ms)^--- !u!(\d+) &(-?\d+)\r?\n.*?(?=^--- !u!|\Z)',raw):
        key=int(match[2])
        if key not in updated:continue
        if updated[key]==local[key]:sections.append(match[0]);continue
        body=yaml.dump(updated[key],Dumper=PrefabDumper,allow_unicode=True,sort_keys=False,width=1000000)
        sections.append(b'--- !u!'+match[1]+b' &'+match[2]+b'\n'+body.encode())
    sections.append(b'--- !u!114 &'+str(mapping[next(iter(added))]).encode()+b'\n'+yaml.dump(updated[mapping[next(iter(added))]],Dumper=PrefabDumper,allow_unicode=True,sort_keys=False,width=1000000).encode())
    candidate=raw[:raw.index(b'--- !u!')]+b''.join(sections)
    parsed=documents(candidate.decode('utf-8-sig'));assert parsed==updated and len(parsed)==len(after)
    for key in removed:assert not re.search(rb'fileID: '+str(mapping[key]).encode()+rb'\b',candidate)
    staged=work/'partner-detail-window-candidate.prefab';assert not staged.exists();staged.write_bytes(candidate)
    for path in ('official-source.json',Path(__file__).relative_to(ROOT).as_posix(),'scripts/current_component_schemas.py','scripts/current_native_apk.py','scripts/prepare_current_partner_native.py','scripts/bind_current_reindexed_control_subtrees.py','scripts/bind_current_884_shifted_ui_prefabs.py'):
        read(path)
    for path,digest in inputs.items():assert sha((ROOT/path).read_bytes())==digest,path
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,outputs=[dict(path=target,previous_sha256=sha(raw),sha256=sha(candidate),meta_sha256=sha(meta),staged=staged.relative_to(ROOT).as_posix())],
        format_changed=True,installed=False,historical_source=original,current_source=current_source,historical_bundle_sha256=sha(old_raw),mapping=mapping,removed_native=sorted(removed),added_native=new_native,native_objects=native,changes=changes,external_bindings=bindings,
        operation='Only the existing complete 884 detail window is selected. Map its authenticated historical hierarchy/component order to the complete installed projection. Decode both full native graphs using authenticated current schemas; apply every actual changed field and hierarchy entry, including current font/material bindings, localized defaults, sizes and treasure quality component. Preserve unchanged local adapters and metadata. Animation CAB relocation resolves through independent current clip proofs. Native Unity import, complete affected window interactions, save recovery and rendered inspection are required before install.')
    (work/'partner-detail-window-plan.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf-8')
    print('Staged complete current detail window:',len(before),'->',len(after),'objects;',len(changes),'changed fields',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    stage(parser.parse_args().work.resolve())
