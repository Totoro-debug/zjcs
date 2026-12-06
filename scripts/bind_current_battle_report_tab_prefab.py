"""Bind the installed battle-report player tab to its identical current native object graph."""
import argparse,hashlib,json,re,struct,subprocess
from pathlib import Path
from bind_current_region_label_graphs import pointers
from bind_current_unchanged_map14_prefab_graphs import graph
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk,ROOT,UnityPy
from official_source import OfficialSource
HISTORY='assets/reference/battle-hud/result-report-source-manifest.json'
TARGET='unity/Assets/Game/Resources/Combat/BattleReport/FightEndReportPlayerTabViewItem.prefab'
RECEIPT='assets/reference/battle-hud/current-result-report-player-tab-source-manifest.json'
def sha(raw):return hashlib.sha256(raw).hexdigest()
def bind(work):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve()
    marker=json.loads((work/'.zjcs-validation.json').read_text(encoding='utf-8-sig'));assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    assert not (ROOT/RECEIPT).exists();dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'));inputs={}
    def read(path):
        assert path not in dirty,('Concurrent edit',path);raw=(ROOT/path).read_bytes();inputs[path]=sha(raw);return raw
    history=json.loads(read(HISTORY));assert history['manifest']=='884_156692'
    selected,=[r for r in history['native'] if r['native']['path']==TARGET];original=selected['source'];assert original['manifest']==history['manifest']
    payload,meta=read(TARGET),read(TARGET+'.meta');assert selected['native']['sha256'] in (sha(payload),sha(payload.replace(b'\r\n',b'\n')))
    guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})',meta)[1].decode()
    comparison=json.loads((work/'comparison-derived.json').read_bytes());row,=[r for r in comparison['results'] if r['path']==TARGET];assert row['status']=='same graph' and row['original']==original
    downloaded=comparison['downloads'][original['bundle_hash']];old_file=Path(downloaded['path']).resolve();assert old_file.parent==work and old_file.name==original['bundle_hash']+'.bundle'
    raw=old_file.read_bytes();assert len(raw)==original['bundle_size'] and sha(raw)==downloaded['sha256']==original['bundle_sha256'] and hashlib.md5(raw).hexdigest()==original['bundle_hash']
    before_env=UnityPy.load(Apk.decode(raw));before,=[o for o in before_env.objects if str(o.path_id)==original['path_id']]
    source=OfficialSource();cache=source.prepared_path/'native-conversion';code_path=(source.prepared_path/'code-manifest.json').relative_to(ROOT).as_posix();code=json.loads(read(code_path));assert code['manifest']==source.version and code['apk_sha256']==source.apk_sha256
    managed=cache/'inputs/Managed'
    for name,record in code['assemblies'].items():assert sha(read((managed/name).relative_to(ROOT).as_posix()))==record['decoded_sha256']
    metadata=(source.prepared_path/'official-code/global-metadata.dat').relative_to(ROOT).as_posix();assert sha(read(metadata))==code['metadata_sha256']
    schemas=CurrentSchemas(managed)
    with CurrentNativeApk(cache,source.version) as apk:
        union=apk.native_union_identity;assert sha(read(union['path']))==union['sha256'];after,=[o for o in apk.objects(original['bundle']) if str(o.path_id)==original['path_id']]
        assert before.assets_file.name.lower()==after.assets_file.name.lower();old_graph,new_graph=graph(before),graph(after);assert old_graph==new_graph
        a=[e.path for e in before.assets_file.externals];b=[e.path for e in after.assets_file.externals]
        changed=[i+1 for i in range(max(len(a),len(b))) if (a[i] if i<len(a) else None)!=(b[i] if i<len(b) else None)];decoded=[]
        for pid in new_graph:
            obj=after.assets_file.objects[int(pid)]
            if not any(struct.pack('<i',i) in obj.get_raw_data() for i in changed):continue
            fields=schemas.read(obj) if obj.type.name=='MonoBehaviour' else obj.read_typetree(check_read=True)
            assert not [p for p in pointers(fields) if p['m_PathID'] and p['m_FileID'] in changed],pid
            decoded.append(dict(path_id=pid,type=obj.type.name))
        current=apk.provenance(after)
    for name in ('scripts/bind_current_battle_report_tab_prefab.py','scripts/bind_current_region_label_graphs.py','scripts/bind_current_unchanged_map14_prefab_graphs.py','scripts/current_component_schemas.py','scripts/current_native_apk.py','scripts/official_apk.py'):read(name)
    for name,digest in inputs.items():assert sha((ROOT/name).read_bytes())==digest,name
    result=dict(manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,historical_source=original,
        outputs=[dict(path=TARGET,sha256=sha(payload),meta_sha256=sha(meta),guid=guid,source=current,
            original_root=before.assets_file.name.lower()+':'+str(before.path_id),native_objects=new_graph,
            previous_external=a,current_external=b,changed_external_indices=changed,fully_decoded_candidates=decoded)],
        operation='Bind the existing same-format player report tab to an identical current native object graph; preserve installed payload and metadata. Referenced assets retain separate provenance.')
    (ROOT/RECEIPT).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Bound unchanged native battle report player tab.',flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True);bind(parser.parse_args().work)
