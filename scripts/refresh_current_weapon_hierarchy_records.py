"""Refresh existing unchanged weapon hierarchy records from the selected source."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import subprocess

from bind_current_materials import sha
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from replace_current_shader_supplements import encode


def stage(work):
    source=OfficialSource();work.mkdir(parents=True,exist_ok=True)
    historical_path='assets/reference/battle-animation/weapon-prefabs-source-manifest.json'
    historical_raw=(ROOT/historical_path).read_bytes();historical=json.loads(historical_raw)
    expected={r['path']:r['sha256']for r in historical['outputs']}
    candidates=[p for p in expected if p.endswith('.json')]
    comparison=json.loads((work/'current-hierarchy-comparison.json').read_bytes())
    if comparison['manifest']!=source.version or {r['path']for r in comparison['outputs']}!=set(candidates):raise ValueError('Captured existing weapon scope differs')
    changed={r['path']:r for r in comparison['outputs']if r['changes']}
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    inputs={historical_path:sha(historical_raw)};outputs=[];pending=[];schemas=CurrentSchemas()
    with CurrentNativeApk(source.prepared_path/'native-conversion',source.version)as apk:
        table={r['path']:r for r in read_asset_manifest(apk.source.manifest_bytes('DefaultPackage',apk.archive))}
        bundles={}
        for ordinal,path in enumerate(candidates,1):
            if path in changed:
                pending.append(dict(path=path,reason='Current hierarchy objects or references changed; migrate native hierarchy and dependencies together',
                    changed_types=sorted({r['type']for r in changed[path]['changes']})))
                continue
            raw=(ROOT/path).read_bytes();meta=(ROOT/(path+'.meta')).read_bytes()
            if path in dirty or path+'.meta'in dirty or sha(raw)!=expected[path]or sha(meta)!=expected[path+'.meta']:raise ValueError('Existing weapon hierarchy record changed: '+path)
            data=json.loads(raw);result=deepcopy(data);route=table[data['path']]
            if route['guid']!=data['guid']:
                pending.append(dict(path=path,reason='Current asset route GUID differs; synchronize the explicit consumer catalog'));continue
            bundle=route['bundle']
            if bundle not in bundles:bundles[bundle]={str(o.path_id):o for o in apk.objects(bundle)}
            nodes=[];failure=None
            for node in result['nodes']:
                for typ,record in [('GameObject',node['game_object'])]+[(c['type'],c)for c in node['components']]:
                    obj=bundles[bundle].get(record['source']['path_id'])
                    if obj is None or sha(obj.get_raw_data())!=record['payload_sha256']:
                        failure='Current complete object bytes differ';break
                    if obj.type.name=='MonoBehaviour':
                        script=obj.read(check_read=False).m_Script.read()
                        actual_type=(script.m_Namespace+'.'if script.m_Namespace else'')+script.m_ClassName
                        if actual_type!=typ:failure='Current script type differs';break
                        fields=schemas.read(obj)
                    else:
                        if obj.type.name!=typ:failure='Current native type differs';break
                        fields=obj.read_typetree(check_read=True)
                    if fields!=record['fields']:failure='Current decoded fields differ';break
                    record['source']=apk.provenance(obj)
                    nodes.append(dict(type=typ,path_id=str(obj.path_id),cab=obj.assets_file.name,sha256=record['payload_sha256']))
                if failure:break
            if failure:
                pending.append(dict(path=path,reason=failure));continue
            payload=(json.dumps(result,ensure_ascii=False,separators=(',',':'))+'\n').encode()
            if b'\r\n'in raw:payload=payload.replace(b'\n',b'\r\n')
            # Current provenance is the only changed data. Runtime fields,
            # local PPtr values, hierarchy order and consumer keys stay exact.
            restored=deepcopy(result)
            for before,after in zip(data['nodes'],restored['nodes']):
                after['game_object']['source']=before['game_object']['source']
                for a,b in zip(before['components'],after['components']):b['source']=a['source']
            if restored!=data:raise ValueError('Hierarchy update changed runtime fields')
            target=work/'staged'/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(payload)
            outputs.append(dict(path=path,type='TextAsset',previous_sha256=sha(raw),sha256=sha(payload),meta_sha256=sha(meta),
                source=result['nodes'][0]['game_object']['source'],objects=nodes,
                operation='Refresh provenance only after every current complete native object and strictly decoded field equals the existing hierarchy record; preserve all runtime fields and legacy keys'))
            if ordinal%100==0:print('Staged current unchanged weapon hierarchy records:',len(outputs),flush=True)
        inputs[apk.native_union_identity['path']]=apk.native_union_identity['sha256']
    for path in [source.prepared_path/'code-manifest.json',source.prepared_path/'official-code/global-metadata.dat']:
        inputs[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
    managed=source.prepared_path/'native-conversion/changed-inputs/Managed'
    if not managed.is_dir():managed=source.prepared_path/'native-conversion/inputs/Managed'
    for path in managed.glob('*.dll'):inputs[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
    tools=['scripts/refresh_current_weapon_hierarchy_records.py','scripts/current_component_schemas.py','scripts/official_unity_schema.py','scripts/current_native_apk.py','scripts/official_apk.py']
    proof=dict(format=1,manifest=source.version,apk_manifest=source.apk_version,apk_sha256=source.apk_sha256,
        inputs=[dict(path=p,sha256=s)for p,s in inputs.items()],generators=[dict(path=p,sha256=sha((ROOT/p).read_bytes()))for p in tools],
        schema_sha256=sha(encode(schemas.records)),outputs=outputs,pending=pending,
        scope='Existing weapon source hierarchy JSON records only. Unchanged complete native object bytes and current strict field decoding allow the same-format provenance refresh without runtime validation. Native prefab/material/texture/animation dependency payloads remain covered by their own receipts; changed hierarchies are excluded.')
    (work/'hierarchy-record-plan.json').write_bytes(encode(proof))
    print('Staged weapon hierarchy records:',len(outputs),'changed hierarchy records pending:',len(pending),flush=True)


def install(work):
    destination=ROOT/'assets/reference/current-weapon-hierarchy-records-source-manifest.json'
    if destination.exists():raise FileExistsError(destination)
    proof=json.loads((work/'hierarchy-record-plan.json').read_bytes())
    for row in proof['inputs']+proof['generators']:
        if sha((ROOT/row['path']).read_bytes())!=row['sha256']:raise ValueError('Weapon hierarchy input changed')
    for row in proof['outputs']:
        if sha((ROOT/row['path']).read_bytes())!=row['previous_sha256']or sha((ROOT/(row['path']+'.meta')).read_bytes())!=row['meta_sha256']or sha((work/'staged'/row['path']).read_bytes())!=row['sha256']:raise ValueError('Concurrent weapon hierarchy record change')
    for row in proof['outputs']:(ROOT/row['path']).write_bytes((work/'staged'/row['path']).read_bytes())
    destination.write_bytes(encode(proof));print('Installed current unchanged weapon hierarchy records:',len(proof['outputs']),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True);parser.add_argument('--install',action='store_true')
    args=parser.parse_args();work=args.work.resolve()
    if not work.is_relative_to((ROOT/'output/validation').resolve()):raise ValueError('Use an isolated validation directory')
    install(work)if args.install else stage(work)
