"""Stage existing dungeon panels after full native graph comparison."""
import argparse,hashlib,json,re,struct,subprocess
from pathlib import Path
from bind_current_region_label_graphs import pointers
from bind_current_884_shifted_ui_prefabs import canonical
from bind_current_unchanged_map14_prefab_graphs import graph
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk,ROOT,UnityPy
from official_source import OfficialSource
from prepare_current_partner_native import documents,script_id
HISTORY='assets/reference/dungeon-ui/884_156692/source-manifest.json'
BASE='unity/Assets/Game/Resources/Dungeons/UI/884_156692/'
NAMES=('ArenaAwardPanel','ArenaSeasonUpdateDialog','DailyDungeonBattleDataPanel')
SCRIPT='unity/Assets/Official/Dungeons/884_156692/Plugins/ApkSource.Assembly-CSharp.dll.meta'
def sha(raw):return hashlib.sha256(raw).hexdigest()
def stage(work):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve();marker=json.loads((work/'.zjcs-validation.json').read_text(encoding='utf-8-sig'));assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'));inputs={}
    def read(path):
        assert path not in dirty,('Concurrent edit',path);raw=(ROOT/path).read_bytes();inputs[path]=sha(raw);return raw
    history=json.loads(read(HISTORY));assert history['manifest']=='884_156692';binding=re.search(rb'(?m)^guid: ([0-9a-f]{32})',read(SCRIPT))[1].decode()
    source=OfficialSource();cache=source.prepared_path/'native-conversion'
    code_path=(source.prepared_path/'code-manifest.json').relative_to(ROOT).as_posix();code=json.loads(read(code_path));assert code['manifest']==source.version and code['apk_sha256']==source.apk_sha256;managed=cache/'inputs/Managed'
    for name,row in code['assemblies'].items():assert sha(read((managed/name).relative_to(ROOT).as_posix()))==row['decoded_sha256']
    metadata=(source.prepared_path/'official-code/global-metadata.dat').relative_to(ROOT).as_posix();assert sha(read(metadata))==code['metadata_sha256'];schemas=CurrentSchemas(managed);out=[]
    with CurrentNativeApk(cache,source.version) as apk:
        union=apk.native_union_identity;assert sha(read(union['path']))==union['sha256']
        for name in NAMES:
            target=BASE+name+'.prefab'
            selected,=[r for r in history['runtime_prefabs'] if r['path']==target]
            before,meta=read(target),read(target+'.meta')
            assert selected['sha256'] in (sha(before),sha(before.replace(b'\r\n',b'\n')))
            bundle_name='defaultpackage_assets_prefabs_ui_'+('arena' if name.startswith('Arena') else 'dailydungeon')+'.bundle'
            bundle,=[r for r in history['bundle_inputs'] if r['name']==bundle_name]
            raw=read(bundle['path']);assert sha(raw)==bundle['sha256'] and bundle['manifest']==history['manifest']
            env=UnityPy.load(Apk.decode(raw))
            previous,=[o for o in env.objects if o.type.name=='GameObject' and o.peek_name()==name]
            current,=[o for o in apk.objects(bundle_name) if o.path_id==previous.path_id]
            assert previous.assets_file.name.lower()==current.assets_file.name.lower()
            original=dict(bundle=bundle, cab=previous.assets_file.name, path_id=str(previous.path_id))
            old_graph,new_graph=graph(previous),graph(current)
            removed=set(old_graph)-set(new_graph);added=set(new_graph)-set(old_graph);changed={k for k in set(old_graph)&set(new_graph) if old_graph[k]!=new_graph[k]};assert not added and len(removed)==1;print(name,"removed",removed,"changed",len(changed),flush=True)
            removed_obj=previous.assets_file.objects[int(next(iter(removed)))];assert removed_obj.type.name=='MonoBehaviour' and removed_obj.read(check_read=False).m_Script.read().m_ClassName=='UIBloomGroup'
            owner=removed_obj.read(check_read=False).m_GameObject.deref();assert owner.read().m_Name==name and str(owner.path_id) in changed
            a=owner.read_typetree(check_read=True);b=current.assets_file.objects[owner.path_id].read_typetree(check_read=True);old_components=a.pop('m_Component');new_components=b.pop('m_Component');assert a==b and [x for x in old_components if x['component']['m_PathID']!=removed_obj.path_id]==new_components
            old_external=[e.path for e in previous.assets_file.externals];new_external=[e.path for e in current.assets_file.externals];changed_refs=[i+1 for i in range(max(len(old_external),len(new_external))) if (old_external[i] if i<len(old_external) else None)!=(new_external[i] if i<len(new_external) else None)]
            for pid in new_graph:
                obj=current.assets_file.objects[int(pid)]
                if pid in changed and pid!=str(owner.path_id):
                    old_obj=previous.assets_file.objects[int(pid)]
                    old_fields=schemas.read(old_obj) if obj.type.name=='MonoBehaviour' else old_obj.read_typetree(check_read=True)
                    new_fields=schemas.read(obj) if obj.type.name=='MonoBehaviour' else obj.read_typetree(check_read=True)
                    assert canonical(old_fields,old_external)==canonical(new_fields,new_external),(name,pid)
                    continue
                if not any(struct.pack('<i',i) in obj.get_raw_data() for i in changed_refs):continue
                fields=schemas.read(obj) if obj.type.name=='MonoBehaviour' else obj.read_typetree(check_read=True);assert not [p for p in pointers(fields) if p['m_PathID'] and p['m_FileID'] in changed_refs],pid
            data=documents(before.decode('utf-8-sig').replace('\r\n','\n'));bloom,=[(pid,body['MonoBehaviour']) for pid,body in data.items() if body.get('MonoBehaviour',{}).get('m_Script',{}).get('fileID')==script_id(removed_obj.read(check_read=False).m_Script.read())];bloom_id,fields=bloom;assert fields['m_Script']['guid']==binding;root_id=fields['m_GameObject']['fileID'];assert data[root_id]['GameObject']['m_Name']==name
            component=re.compile(rb'(?m)^  - component: \{fileID: '+str(bloom_id).encode()+rb'\}\r?\n');assert len(component.findall(before))==1;replacement=component.sub(b'',before)
            section=re.compile(rb'(?ms)^--- !u!114 &'+str(bloom_id).encode()+rb'\r?\n.*?(?=^--- !u!|\Z)');assert len(section.findall(replacement))==1;replacement=section.sub(b'',replacement);after=documents(replacement.decode('utf-8-sig').replace('\r\n','\n'));assert set(data)-set(after)=={bloom_id} and not(set(after)-set(data))
            for pid in after:
                if pid==root_id:
                    assert [x for x in data[pid]['GameObject']['m_Component'] if x['component']['fileID']!=bloom_id]==after[pid]['GameObject']['m_Component'];x=dict(data[pid]['GameObject']);x.pop('m_Component');y=dict(after[pid]['GameObject']);y.pop('m_Component');assert x==y
                else:assert data[pid]==after[pid]
            assert not re.search(rb'fileID: '+str(bloom_id).encode()+rb'\b',replacement);staged=work/(name+'-candidate.prefab');assert not staged.exists() or staged.read_bytes()==replacement;staged.write_bytes(replacement)
            out.append(dict(name=name,historical_source=original,current_source=apk.provenance(current),old_graph=old_graph,current_graph=new_graph,historical_external=old_external,current_external=new_external,changed_external_indices=changed_refs,removed_native=dict(path_id=str(removed_obj.path_id),type='UIBloomGroup',sha256=sha(removed_obj.get_raw_data())),removed_local_file_id=bloom_id,output=dict(path=target,previous_sha256=sha(before),sha256=sha(replacement),meta_sha256=sha(meta))))
    for path in ('scripts/stage_current_dungeon_panel_components.py','scripts/bind_current_region_label_graphs.py','scripts/bind_current_unchanged_map14_prefab_graphs.py','scripts/current_component_schemas.py','scripts/current_native_apk.py','scripts/official_apk.py','scripts/prepare_current_partner_native.py'):read(path)
    for path,digest in inputs.items():assert sha((ROOT/path).read_bytes())==digest,path
    result=dict(manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,items=out,format_changed=True,installed=False);(work/'dungeon-panel-plan.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n');print('Staged three current dungeon panels; Unity validation required.',flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True);stage(parser.parse_args().work)
