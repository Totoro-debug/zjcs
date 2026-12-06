"""Stage the existing fast-hang-up item with the current native slider fields."""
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

HISTORY = 'assets/reference/home-currency-windows-native-source-manifest.json'
TARGET = 'unity/Assets/Official/Home/UI/CurrencyWindows/PayMoneyChangeDialog.prefab'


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
    selected,=[r for r in history['native_recovery']['prefabs'] if r['name']=='PayMoneyChangeDialog']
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
    classes=[source.prepared_path/'official-code/client-source'/'SetCountSlider.cs']
    for path,digest in source.verify_code_files(classes).items():assert sha(read(path))==digest,path
    schemas=CurrentSchemas(managed)
    with CurrentNativeApk(cache,source.version) as apk:
        union=apk.native_union_identity;assert sha(read(union['path']))==union['sha256']
        current,=[o for o in apk.objects(original['bundle']) if str(o.path_id)==original['path_id']]
        old_graph,new_graph=graph(previous),graph(current)
        removed=set(old_graph)-set(new_graph);added=set(new_graph)-set(old_graph)
        changed={k for k in set(old_graph)&set(new_graph) if old_graph[k]!=new_graph[k]}
        assert not added and len(removed)==1 and len(changed)==2
        removed_obj=previous.assets_file.objects[int(next(iter(removed)))]
        assert removed_obj.type.name=='MonoBehaviour' and removed_obj.read(check_read=False).m_Script.read().m_ClassName=='UIBloomGroup'
        owner=removed_obj.read(check_read=False).m_GameObject.deref();assert owner.read().m_Name=='BgDialog1'
        old_go=owner.read_typetree(check_read=True);new_go=current.assets_file.objects[owner.path_id].read_typetree(check_read=True)
        old_components=old_go.pop('m_Component');new_components=new_go.pop('m_Component');assert old_go==new_go
        assert [x for x in old_components if x['component']['m_PathID']!=removed_obj.path_id]==new_components
        changed_id,=changed-{str(owner.path_id)}
        old_obj=previous.assets_file.objects[int(changed_id)];new_obj=current.assets_file.objects[int(changed_id)]
        assert old_obj.type.name==new_obj.type.name=='MonoBehaviour'
        assert old_obj.read(check_read=False).m_Script.read().m_ClassName=='SetCountSlider'
        assert new_obj.read(check_read=False).m_Script.read().m_ClassName=='SetCountSlider'
        current_fields=schemas.read(new_obj)
        assert current_fields['mCountFormatKey']=='ui_common_contrast_1' and current_fields['mZeroCountFormatKey']==''
        text=current_fields['mCountFormatKey'].encode('utf8')
        insertion=struct.pack('<i',len(text))+text+b'\0'*((-len(text))%4)+struct.pack('<i',0)
        original_bytes,current_bytes=old_obj.get_raw_data(),new_obj.get_raw_data()
        assert current_bytes.count(insertion)==1 and current_bytes.replace(insertion,b'',1)==original_bytes
        old_external=[e.path for e in previous.assets_file.externals];new_external=[e.path for e in current.assets_file.externals]
        changed_refs=[i+1 for i in range(max(len(old_external),len(new_external))) if
            (old_external[i] if i<len(old_external) else None)!=(new_external[i] if i<len(new_external) else None)]
        for pid in new_graph:
            obj=current.assets_file.objects[int(pid)]
            if not any(struct.pack('<i',i) in obj.get_raw_data() for i in changed_refs):continue
            fields=schemas.read(obj) if obj.type.name=='MonoBehaviour' else obj.read_typetree(check_read=True)
            assert not [p for p in pointers(fields) if p['m_PathID'] and p['m_FileID'] in changed_refs],pid
        current_source=apk.provenance(current)
    data=documents(before.decode('utf-8-sig'));binding=history['script_bindings']['SetCountSlider']['pointer']['guid']
    slider,=[(pid,body['MonoBehaviour']) for pid,body in data.items() if body.get('MonoBehaviour',{}).get('m_Script',{}).get('guid')==binding]
    slider_id,fields=slider;assert 'mCountFormatKey' not in fields and 'mZeroCountFormatKey' not in fields
    bloom_guid=history['script_bindings']['UIBloomGroup']['pointer']['guid']
    bloom_id,bloom_fields=next((pid,body['MonoBehaviour']) for pid,body in data.items() if body.get('MonoBehaviour',{}).get('m_Script',{}).get('guid')==bloom_guid and data[body['MonoBehaviour']['m_GameObject']['fileID']]['GameObject']['m_Name']=='BgDialog1')
    owner_id=bloom_fields['m_GameObject']['fileID']
    section=re.compile(rb'(?ms)^--- !u!114 &'+str(slider_id).encode()+rb'\r?\n.*?(?=^--- !u!|\Z)');match,=section.findall(before)
    anchor=re.compile(rb'(?m)^(  CurrentCountText: \{fileID: -?\d+\})\r?\n');assert len(anchor.findall(match))==1
    newline=b'\r\n' if b'\r\n' in match else b'\n'
    changed_section=anchor.sub(lambda m:m.group(1)+newline+b'  mCountFormatKey: ui_common_contrast_1'+newline+b"  mZeroCountFormatKey: ''"+newline,match)
    replacement=before.replace(match,changed_section,1)
    component=re.compile(rb'(?m)^  - component: \{fileID: '+str(bloom_id).encode()+rb'\}\r?\n');assert len(component.findall(replacement))==1;replacement=component.sub(b'',replacement)
    bloom_section=re.compile(rb'(?ms)^--- !u!114 &'+str(bloom_id).encode()+rb'\r?\n.*?(?=^--- !u!|\Z)');assert len(bloom_section.findall(replacement))==1;replacement=bloom_section.sub(b'',replacement)
    assert not re.search(rb'fileID: '+str(bloom_id).encode()+rb'\b',replacement)
    after=documents(replacement.decode('utf-8-sig'));assert set(data)-set(after)=={bloom_id} and not(set(after)-set(data))
    for pid in after:
        if pid==slider_id:
            restored=dict(after[pid]['MonoBehaviour']);assert restored.pop('mCountFormatKey')=='ui_common_contrast_1';assert restored.pop('mZeroCountFormatKey')==''
            assert restored==data[pid]['MonoBehaviour']
        elif pid==owner_id:
            assert [x for x in data[pid]['GameObject']['m_Component'] if x['component']['fileID']!=bloom_id]==after[pid]['GameObject']['m_Component']
            old=dict(data[pid]['GameObject']);old.pop('m_Component');new=dict(after[pid]['GameObject']);new.pop('m_Component');assert old==new
        else:assert data[pid]==after[pid]
    staged=work/'currency-exchange-candidate.prefab';assert not staged.exists();staged.write_bytes(replacement)
    for name in ('scripts/stage_current_currency_exchange_prefab.py','scripts/bind_current_region_label_graphs.py',
                 'scripts/bind_current_unchanged_map14_prefab_graphs.py','scripts/current_component_schemas.py',
                 'scripts/current_native_apk.py','scripts/official_apk.py','scripts/prepare_current_partner_native.py'):
        read(name)
    for path,digest in inputs.items():assert sha((ROOT/path).read_bytes())==digest,path
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,
        historical_source=original,current_source=current_source,old_graph=old_graph,current_graph=new_graph,
        historical_external=old_external,current_external=new_external,changed_external_indices=changed_refs,
        changed_native=dict(path_id=changed_id,type='SetCountSlider',previous_sha256=sha(original_bytes),sha256=sha(current_bytes),
            added_fields=dict(mCountFormatKey=current_fields['mCountFormatKey'],mZeroCountFormatKey=current_fields['mZeroCountFormatKey'])),
        changed_local_file_id=slider_id,removed_native=dict(path_id=str(removed_obj.path_id),type='UIBloomGroup',sha256=sha(removed_obj.get_raw_data())),removed_local_file_id=bloom_id,output=dict(path=TARGET,previous_sha256=sha(before),sha256=sha(replacement),meta_sha256=sha(meta)),
        format_changed=True,installed=False)
    (work/'currency-exchange-plan.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Staged current currency exchange window; Unity validation required.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    stage(parser.parse_args().work)
