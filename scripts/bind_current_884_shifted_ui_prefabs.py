"""Bind existing home and partner UI prefabs to equal current native object graphs."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess

from bind_current_region_label_graphs import pointers
from bind_current_unchanged_map14_prefab_graphs import graph
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource

RECEIPT='assets/reference/current-884-index-shifted-ui-prefabs-source-manifest.json'
ITEMS=(
 ('assets/reference/home-activity-entry-native-source-manifest.json','unity/Assets/Official/Home/UI/ActivityEntry/ActivityEntryBtn.prefab','ActivityEntryBtn',2),
 ('assets/reference/home-bottom-bar-native-source-manifest.json','unity/Assets/Official/Home/UI/BottomBar/PublicBottomBar.prefab','PublicBottomBar',2),
 ('assets/reference/home-first-pay-entry-native-source-manifest.json','unity/Assets/Official/Home/UI/FirstPayEntry/FirstPayBtn.prefab','FirstPayBtn',2),
 ('assets/reference/partner-detail-window-native-source-manifest.json','unity/Assets/Official/Partners/UI/DetailWindow/NpcFriendshipPropItemGroup.prefab','NpcFriendshipPropItemGroup',4),
 ('assets/reference/partner-detail-properties-native-source-manifest.json','unity/Assets/Official/Partners/UI/Friendship/NpcFriendshipPropItemGroup.prefab','NpcFriendshipPropItemGroup',4),
)


def sha(raw):return hashlib.sha256(raw).hexdigest()


def canonical(value,external):
    if isinstance(value,dict):
        if 'm_FileID' in value and 'm_PathID' in value:
            file_id,path_id=value['m_FileID'],value['m_PathID']
            assert isinstance(file_id,int) and isinstance(path_id,int)
            if not path_id:return {'null':True}
            assert file_id>=0 and file_id<=len(external)
            return {'file':external[file_id-1].lower() if file_id else '<local>','path':path_id}
        return {key:canonical(item,external) for key,item in value.items()}
    if isinstance(value,list):return [canonical(item,external) for item in value]
    if isinstance(value,tuple):return tuple(canonical(item,external) for item in value)
    return value


def bind(work):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve()
    marker=json.loads((work/'.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    inputs={}
    def read(path):
        assert path not in dirty,('Concurrent edit',path)
        raw=(ROOT/path).read_bytes();inputs[path]=sha(raw);return raw
    comparison=json.loads((work/'comparison.json').read_bytes())
    source=OfficialSource();cache=source.prepared_path/'native-conversion'
    codepath=(source.prepared_path/'code-manifest.json').relative_to(ROOT).as_posix()
    code=json.loads(read(codepath));assert code['manifest']==source.version and code['apk_sha256']==source.apk_sha256
    managed=cache/'inputs/Managed'
    for name,row in code['assemblies'].items():assert sha(read((managed/name).relative_to(ROOT).as_posix()))==row['decoded_sha256']
    metadata=(source.prepared_path/'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata))==code['metadata_sha256']
    schemas=CurrentSchemas(managed);results=[]
    with CurrentNativeApk(cache,source.version) as apk:
        union=apk.native_union_identity;assert sha(read(union['path']))==union['sha256']
        for history_path,target,name,changed_count in ITEMS:
            history=json.loads(read(history_path));assert history['manifest']=='884_156692'
            rows=[x for x in history['native_recovery']['prefabs'] if x['name']==name]
            assert rows and all(row['originalRoot']==rows[0]['originalRoot'] and row['originalSource']==rows[0]['originalSource'] for row in rows)
            selected=rows[0]
            original=selected['originalSource'];assert original['manifest']=='884_156692'
            raw,meta=read(target),read(target+'.meta');expected=history['installed_output_sha256']
            assert expected[target] in (sha(raw),sha(raw.replace(b'\r\n',b'\n')))
            assert expected[target+'.meta'] in (sha(meta),sha(meta.replace(b'\r\n',b'\n')))
            download=comparison['downloads'][original['bundle_hash']];old_file=Path(download['path']).resolve()
            assert old_file.parent==work and old_file.name==original['bundle_hash']+'.bundle'
            bundle=old_file.read_bytes();assert sha(bundle)==download['sha256']==original.get('raw_sha256',original.get('bundle_sha256'))
            assert len(bundle)==original.get('raw_size',original.get('bundle_size')) and hashlib.md5(bundle).hexdigest()==original['bundle_hash']
            old=UnityPy.load(Apk.decode(bundle));previous,=[obj for obj in old.objects if str(obj.path_id)==original['path_id']]
            assert selected['originalRoot'].lower()==previous.assets_file.name.lower()+':'+str(previous.path_id)
            current,=[obj for obj in apk.objects(original['bundle']) if str(obj.path_id)==original['path_id']]
            old_graph,new_graph=graph(previous),graph(current);assert set(old_graph)==set(new_graph)
            old_external=[x.path for x in previous.assets_file.externals];new_external=[x.path for x in current.assets_file.externals]
            changed_indices=[i+1 for i in range(max(len(old_external),len(new_external))) if
                (old_external[i] if i<len(old_external) else None)!=(new_external[i] if i<len(new_external) else None)]
            normalized=[];checked=0
            for pid in old_graph:
                before=previous.assets_file.objects[int(pid)];after=current.assets_file.objects[int(pid)]
                assert before.type.name==after.type.name
                if old_graph[pid]!=new_graph[pid]:
                    old_fields=schemas.read(before) if before.type.name=='MonoBehaviour' else before.read_typetree(check_read=True)
                    new_fields=schemas.read(after) if after.type.name=='MonoBehaviour' else after.read_typetree(check_read=True)
                    assert canonical(old_fields,old_external)==canonical(new_fields,new_external),(name,pid,before.type.name)
                    normalized.append(dict(path_id=pid,type=before.type.name,previous_sha256=old_graph[pid],sha256=new_graph[pid]))
                elif any(struct.pack('<i',i) in after.get_raw_data() for i in changed_indices):
                    fields=schemas.read(after) if after.type.name=='MonoBehaviour' else after.read_typetree(check_read=True)
                    for pointer in pointers(fields):
                        file_id,path_id=pointer['m_FileID'],pointer['m_PathID']
                        if path_id and file_id in changed_indices:
                            assert file_id<=len(old_external) and file_id<=len(new_external)
                            assert old_external[file_id-1].lower()==new_external[file_id-1].lower(),(name,pid,pointer)
                    checked+=1
            assert len(normalized)==changed_count
            results.append(dict(name=name,output=dict(path=target,sha256=sha(raw),meta_sha256=sha(meta)),
                historical_source=original,historical_bundle_url=download['url'],current_source=apk.provenance(current),
                old_graph=old_graph,current_graph=new_graph,historical_external=old_external,current_external=new_external,
                normalized_reference_changes=normalized,unchanged_objects_checked=checked))
    for name in ('scripts/bind_current_884_shifted_ui_prefabs.py','scripts/bind_current_region_label_graphs.py',
        'scripts/bind_current_unchanged_map14_prefab_graphs.py','scripts/current_component_schemas.py',
        'scripts/current_native_apk.py','scripts/official_apk.py'):
        read(name)
    for path,digest in inputs.items():assert sha((ROOT/path).read_bytes())==digest,path
    assert not (ROOT/RECEIPT).exists()
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,items=results,
        method='Compared complete original native object graphs. Changed objects have identical complete typed fields after resolving external file indices to their original archive paths. Unchanged objects were checked for references affected by external table shifts.',
        scope='Existing activity entry, first-pay entry, bottom bar and partner property prefabs only; retain their already converted projections and GUIDs.')
    (ROOT/RECEIPT).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Bound existing home and partner UI prefabs to the current equal native graphs.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    bind(parser.parse_args().work)
