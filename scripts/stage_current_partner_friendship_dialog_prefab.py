"""Stage the existing partner friendship dialog with the current native component list."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess

from bind_current_region_label_graphs import pointers
from bind_current_unchanged_map14_prefab_graphs import graph
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from prepare_current_partner_native import documents

HISTORY = 'assets/reference/partner-friendship-dialog-source-manifest.json'
TARGET = 'unity/Assets/Official/Partners/UI/FriendshipDialog/NpcFriendshipDialog.prefab'


def sha(data): return hashlib.sha256(data).hexdigest()


def stage(work):
    work=work.resolve()
    assert work.parent==(ROOT/'output/validation').resolve()
    marker=json.loads((work/'.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    inputs={}
    def read(path):
        assert path not in dirty, ('Concurrent edit',path)
        raw=(ROOT/path).read_bytes();inputs[path]=sha(raw);return raw
    history=json.loads(read(HISTORY));assert history['manifest']=='884_156692'
    before,meta=read(TARGET),read(TARGET+'.meta')
    expected=history['installed_output_sha256']
    assert expected[TARGET] in (sha(before),sha(before.replace(b'\r\n',b'\n')))
    assert expected[TARGET+'.meta'] in (sha(meta),sha(meta.replace(b'\r\n',b'\n')))
    selected,=[r for r in history['native_recovery']['prefabs'] if r['name']=='NpcFriendshipDialog']
    original=selected['originalSource'];assert original['manifest']=='884_156692'
    comparison=json.loads((work/'comparison.json').read_bytes())
    downloaded=comparison['downloads'][original['bundle_hash']]
    old_file=Path(downloaded['path']).resolve();assert old_file.parent==work and old_file.name==original['bundle_hash']+'.bundle'
    raw=old_file.read_bytes();assert sha(raw)==downloaded['sha256']==original.get('raw_sha256',original.get('bundle_sha256'))
    assert len(raw)==original.get('raw_size',original.get('bundle_size')) and hashlib.md5(raw).hexdigest()==original['bundle_hash']
    old=UnityPy.load(Apk.decode(raw));previous,=[o for o in old.objects if str(o.path_id)==original['path_id']]
    assert selected['originalRoot'].lower()==previous.assets_file.name.lower()+':'+str(previous.path_id)
    source=OfficialSource();cache=source.prepared_path/'native-conversion';codepath=(source.prepared_path/'code-manifest.json').relative_to(ROOT).as_posix()
    code=json.loads(read(codepath));assert code['manifest']==source.version and code['apk_sha256']==source.apk_sha256
    managed=cache/'inputs/Managed'
    for name,record in code['assemblies'].items():assert sha(read((managed/name).relative_to(ROOT).as_posix()))==record['decoded_sha256']
    metadata=(source.prepared_path/'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata))==code['metadata_sha256']
    schemas=CurrentSchemas(managed)
    with CurrentNativeApk(cache,source.version) as apk:
        union=apk.native_union_identity;assert sha(read(union['path']))==union['sha256']
        current,=[o for o in apk.objects(original['bundle']) if str(o.path_id)==original['path_id']]
        old_graph,new_graph=graph(previous),graph(current)
        removed=set(old_graph)-set(new_graph);added=set(new_graph)-set(old_graph)
        changed={k for k in set(old_graph)&set(new_graph) if old_graph[k]!=new_graph[k]}
        assert not added and len(removed)==1 and len(changed)==4
        removed_obj=previous.assets_file.objects[int(next(iter(removed)))]
        assert removed_obj.type.name=='MonoBehaviour' and removed_obj.read(check_read=False).m_Script.read().m_ClassName=='UIBloomGroup'
        owner=removed_obj.read(check_read=False).m_GameObject.deref()
        offsets={'4768107638550599827':(32,44),'1341478440007080083':(88,),'-3238088970003375981':(88,)}
        assert owner.read().m_Name=='BgDialog1' and changed=={str(owner.path_id),*offsets}
        normalized=[]
        for pid,positions in offsets.items():
            old_object=previous.assets_file.objects[int(pid)];new_object=current.assets_file.objects[int(pid)]
            assert old_object.type.name==new_object.type.name=='MonoBehaviour'
            fields=schemas.read(new_object);typed=list(pointers(fields))
            old_bytes,new_bytes=old_object.get_raw_data(),new_object.get_raw_data()
            assert len(old_bytes)==len(new_bytes)
            rebuilt=bytearray(old_bytes);references=[]
            for offset in positions:
                old_index,new_index=struct.unpack_from('<i',old_bytes,offset)[0],struct.unpack_from('<i',new_bytes,offset)[0]
                path_id=struct.unpack_from('<q',new_bytes,offset+4)[0]
                assert old_index>0 and new_index>0 and path_id!=0
                assert any(p['m_FileID']==new_index and p['m_PathID']==path_id for p in typed)
                old_ref=previous.assets_file.externals[old_index-1].path
                new_ref=current.assets_file.externals[new_index-1].path
                assert old_ref.lower()==new_ref.lower()
                references.append(dict(offset=offset,path_id=path_id,archive=new_ref,old_index=old_index,new_index=new_index))
                struct.pack_into('<i',rebuilt,offset,new_index)
            assert bytes(rebuilt)==new_bytes
            normalized.append(dict(path_id=pid,previous_sha256=sha(old_bytes),sha256=sha(new_bytes),references=references))
        old_go=owner.read_typetree(check_read=True);new_go=current.assets_file.objects[owner.path_id].read_typetree(check_read=True)
        old_components=old_go.pop('m_Component');new_components=new_go.pop('m_Component')
        assert old_go==new_go
        assert [x for x in old_components if x['component']['m_PathID']!=removed_obj.path_id]==new_components
        old_external=[e.path for e in previous.assets_file.externals];new_external=[e.path for e in current.assets_file.externals]
        changed_refs=[i+1 for i in range(max(len(old_external),len(new_external))) if
            (old_external[i] if i<len(old_external) else None)!=(new_external[i] if i<len(new_external) else None)]
        for pid in new_graph:
            if pid in offsets:continue
            obj=current.assets_file.objects[int(pid)]
            if not any(struct.pack('<i',i) in obj.get_raw_data() for i in changed_refs):continue
            fields=schemas.read(obj) if obj.type.name=='MonoBehaviour' else obj.read_typetree(check_read=True)
            assert not [p for p in pointers(fields) if p['m_PathID'] and p['m_FileID'] in changed_refs],pid
        current_source=apk.provenance(current)
    data=documents(before.decode('utf-8-sig'));binding=history['script_bindings']['UIBloomGroup']['pointer']['guid']
    bloom,=[(pid,body['MonoBehaviour']) for pid,body in data.items() if body.get('MonoBehaviour',{}).get('m_Script',{}).get('guid')==binding]
    bloom_id,fields=bloom;root_id=fields['m_GameObject']['fileID']
    assert data[root_id]['GameObject']['m_Name']=='BgDialog1'
    assert len([v for v in data.values() if v.get('GameObject',{}).get('m_Name')=='BgDialog1'])==1
    component_line=re.compile(rb'(?m)^  - component: \{fileID: '+str(bloom_id).encode()+rb'\}\r?\n')
    assert len(component_line.findall(before))==1
    replacement=component_line.sub(b'',before)
    section=re.compile(rb'(?ms)^--- !u!114 &'+str(bloom_id).encode()+rb'\r?\n.*?(?=^--- !u!|\Z)')
    assert len(section.findall(replacement))==1
    replacement=section.sub(b'',replacement)
    after=documents(replacement.decode('utf-8-sig'))
    assert set(data)-set(after)=={bloom_id} and not(set(after)-set(data))
    for pid in after:
        if pid==root_id:
            assert [x for x in data[pid]['GameObject']['m_Component'] if x['component']['fileID']!=bloom_id]==after[pid]['GameObject']['m_Component']
            other=dict(data[pid]['GameObject']);other.pop('m_Component');rest=dict(after[pid]['GameObject']);rest.pop('m_Component');assert other==rest
        else:assert data[pid]==after[pid]
    assert not re.search(rb'fileID: '+str(bloom_id).encode()+rb'\b',replacement)
    staged=work/'partner-friendship-dialog-candidate.prefab';assert not staged.exists();staged.write_bytes(replacement)
    for name in ('scripts/stage_current_partner_friendship_dialog_prefab.py','scripts/bind_current_region_label_graphs.py',
                 'scripts/bind_current_unchanged_map14_prefab_graphs.py','scripts/current_component_schemas.py',
                 'scripts/current_native_apk.py','scripts/official_apk.py','scripts/prepare_current_partner_native.py'):
        read(name)
    for path,digest in inputs.items():assert sha((ROOT/path).read_bytes())==digest,path
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,
        historical_source=original,current_source=current_source,old_graph=old_graph,current_graph=new_graph,
        historical_external=old_external,current_external=new_external,changed_external_indices=changed_refs,
        removed_native=dict(path_id=str(removed_obj.path_id),type='UIBloomGroup',sha256=sha(removed_obj.get_raw_data())),
        normalized_native_references=normalized,
        removed_local_file_id=bloom_id,output=dict(path=TARGET,previous_sha256=sha(before),sha256=sha(replacement),meta_sha256=sha(meta)),
        format_changed=True,installed=False)
    (work/'partner-friendship-dialog-plan.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Staged current partner friendship dialog component layout; Unity validation required.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    stage(parser.parse_args().work)
