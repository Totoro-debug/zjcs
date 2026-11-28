"""Recover current dungeon UI source hierarchies before binding generic runtime assets."""
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import Apk,ROOT
from official_source import OfficialSource
from current_component_records import ComponentRecords
from prepare_current_battle_hud import identity,work_directory
from prepare_current_partner_native import PartnerNativeRecovery,documents

PREVIOUS=ROOT/'assets/reference/dungeon-ui/884_156692/source-manifest.json'


def recover(work):
    work=work_directory(work);source=OfficialSource();cache=source.prepared_path/'native-conversion'
    previous=json.loads(PREVIOUS.read_bytes());bundle_names={r['name']for r in previous['bundle_inputs']}
    roots=set(previous['prefab_roots']);paths={p for p in roots if p.endswith('.prefab')}
    native=cache/'native-export/ExportedProject/Assets'
    export_path=cache/'native-export-source-manifest.json';export=json.loads(export_path.read_bytes())
    if (export['manifest']!=source.version
        or export['input_manifest_sha256']!=identity(cache/'source-manifest.json')['sha256']
        or export['code_manifest_sha256']!=identity(source.prepared_path/'code-manifest.json')['sha256']):
        raise ValueError('The current native export input identity differs')
    required={('ExportedProject/Assets/'+p+suffix)for p in roots for suffix in ('','.meta')}
    verified={r['path']:r['sha256']for r in export['outputs']if r['path']in required}
    missing=required-verified.keys()
    if missing:raise ValueError('Complete the selected current native UI exports: '+str(sorted(missing)))
    for name,digest in verified.items():
        if identity(cache/'native-export'/name)['sha256']!=digest:raise ValueError('A selected native UI export changed: '+name)
    del export
    index_path=cache/'component-fields-all/source-manifest.json';index_identity=identity(index_path)
    selected_path=work/'current-dungeon-component-index.json'
    saved=json.loads(selected_path.read_bytes())if selected_path.exists()else None
    if saved and saved['manifest']==source.version and saved['source']==index_identity and set(saved['bundles'])==bundle_names:
        selected=saved['records']
    else:
        reader=ComponentRecords(index_path)
        selected=[row for row in reader.selected(lambda name:True)if row['bundle']in bundle_names]
        if reader.metadata['manifest']!=source.version:raise ValueError('Dungeon native component source differs')
        selected_path.write_text(json.dumps(dict(manifest=source.version,source=index_identity,bundles=sorted(bundle_names),records=selected),ensure_ascii=False)+'\n',encoding='utf-8')
    recovery=object.__new__(PartnerNativeRecovery);recovery.apk=Apk.current()
    recovery.cache=cache;recovery.native=native;recovery.export_name='native-export';recovery.field_cache=cache/'component-fields-all'
    recovery.cached={r['cab'].lower()+':'+r['path_id']:r for r in selected}
    recovery.native_verified=verified;recovery.schema_managed=cache/'inputs/Managed';recovery.typed={};recovery.schemas=None;recovery.outputs=[]
    recovery.bundle='defaultpackage_assets_prefabs_ui_dailydungeon.bundle';recovery.objects=recovery.apk.objects(recovery.bundle)
    recovery.proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,prefabs=[],
        selection=identity(PREVIOUS),component_cache=identity(index_path),native_export=identity(export_path),
        native_export_complete=False,
        scope='Each selected prefab and metadata file is individually checked against the current export checkpoint, then matched to the current APK/CDN hierarchy and component identities. Global export completion, runtime binding and installation are separate requirements.',
        generator=identity(Path(__file__).resolve()))
    by_path={}
    try:
        for bundle in sorted(bundle_names):
            if not bundle.startswith('defaultpackage_assets_prefabs_'):continue
            for name,ptr in recovery.apk.container(bundle):
                key=name.removeprefix('Assets/').casefold()
                if key not in {p.casefold()for p in paths}:continue
                root=ptr.deref()
                if root.type.name!='GameObject':raise ValueError('A current UI address is not a prefab: '+name)
                if key in by_path:raise ValueError('Ambiguous current dungeon prefab address: '+name)
                by_path[key]=root
        absent={p for p in paths if p.casefold()not in by_path}
        if absent:raise ValueError('Review changed current dungeon prefab membership: '+str(sorted(absent)))
        destination=work/'current-dungeon-native'
        for relative in sorted(paths):
            root=by_path[relative.casefold()];bundle=recovery.apk.provenance(root)['bundle']
            name=root.read().m_Name
            docs=documents((native/relative).read_text('utf-8'))
            candidates=[]
            for id,doc in docs.items():
                go=doc.get('GameObject')
                if go is None or go['m_Name']!=name:continue
                transform=next(iter(docs[go['m_Component'][0]['component']['fileID']].values()))
                if not transform['m_Father']['fileID']:candidates.append(id)
            native_root,=candidates
            recovery.recover(name,destination,bundle=bundle,native_relative=relative,source_root=root,native_root_id=native_root)
        recovery.finalize()
        proof=recovery.proof;proof['inputs']=[identity(cache/'native-export'/name)for name in sorted(verified)]
        dependencies={}
        for _,_,data,_ in recovery.outputs:
            for key in data['unresolved']:
                if key in dependencies:continue
                cab,path_id=key.rsplit(':',1)
                file=recovery.apk.env.get_cab(cab)
                if file is None:file=recovery.apk.env.find_file(cab)
                obj=file.objects[int(path_id)]
                body=recovery.fields(obj)
                name=body.get('m_Name','');typ=obj.type.name
                if typ=='MonoBehaviour':
                    script=obj.read(check_read=False).m_Script.read()
                    typ='.'.join(filter(None,(script.m_Namespace,script.m_ClassName)))
                dependencies[key]=dict(type=typ,name=name,source=recovery.apk.provenance(obj),fields=body,
                    object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest())
        dependency_path=destination/'dependencies.json'
        dependency_path.write_text(json.dumps(dependencies,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        proof['dependency_fields']=identity(dependency_path)
        proof['schema_inputs']=[]if recovery.schemas is None else [identity(p)for p in sorted(recovery.schema_managed.glob('*.dll'))]
        (destination/'source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print('Recovered',len(proof['prefabs']),'complete current dungeon UI source prefabs; runtime binding remains pending.',flush=True)
        return proof
    finally:recovery.apk.close()


def verify(work):
    from conversion_provenance import verify_recorded_source
    work=work_directory(work);folder=work/'current-dungeon-native'
    proof=json.loads((folder/'source-manifest.json').read_bytes());source=OfficialSource()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Recovered dungeon source differs')
    verify_recorded_source(proof['generator'])
    for row in [proof['selection'],proof['component_cache'],proof['native_export'],*proof['inputs'],*proof['schema_inputs'],proof['dependency_fields']]:
        if identity(ROOT/row['path'])!=row:raise ValueError('Recovered dungeon source input changed: '+row['path'])
    seen=set();pending=set();objects=0;components=0
    for row in proof['prefabs']:
        path=folder/row['output']
        if identity(path)['sha256']!=row['output_sha256']:raise ValueError('Recovered native prefab changed: '+str(path))
        data=json.loads(path.read_bytes())
        if row['originalRoot']in seen or data['objectMap'][row['originalRoot']]!=data['root']:raise ValueError('Recovered root identity differs')
        seen.add(row['originalRoot'])
        if len(data['objectMap'])!=row['mapped_objects']or len(data['bindings'])!=row['recovered_components']:raise ValueError('Recovered native component counts differ')
        if set(map(str,data['documents']))!=set(map(str,data['objectMap'].values())):raise ValueError('A source object was lost from the recovered prefab')
        pending.update(data['unresolved']);objects+=row['mapped_objects'];components+=row['recovered_components']
    dependencies=json.loads((folder/'dependencies.json').read_bytes())
    if pending!=dependencies.keys():raise ValueError('Complete the recovered external dependency fields first')
    if len(seen)!=74:raise ValueError('Current dungeon prefab selection differs')
    print('Verified 74 current source hierarchies,',objects,'objects,',components,'components and',len(dependencies),'decoded external dependencies; runtime binding/installation remains pending.',flush=True)
    return proof


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--verify',action='store_true');args=parser.parse_args()
    (verify if args.verify else recover)(args.work.resolve())
