"""Refresh changed, same-format shaders from the retained inline-object scope."""
import argparse
import difflib
import json
from pathlib import Path
import re
import subprocess

from bind_current_map_entity_materials import matching_hash
from bind_current_materials import sha
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from replace_current_native_shader_domains import FILTER,update_filter
from replace_current_native_shaders import program_domains


def replace(work,selection):
    work=work.resolve();selection=selection.resolve()
    validation=(ROOT/'output/validation').resolve()
    if not work.is_relative_to(validation)or not selection.is_relative_to(validation):raise ValueError('Use isolated validation directories')
    work.mkdir(parents=True,exist_ok=True)
    destination=ROOT/'assets/reference/current-retained-shader-programs-source-manifest.json'
    if destination.exists():raise FileExistsError(destination)
    previous_path=ROOT/'assets/reference/current-inline-native-objects-source-manifest.json'
    previous_raw=previous_path.read_bytes();previous=json.loads(previous_raw)
    candidates={r['path']:r for r in json.loads((selection/'candidates.json').read_bytes())}
    selected=OfficialSource();cache=selected.prepared_path/'native-conversion/all-assets/windows-shaders'
    cache_path=cache/'source-manifest.json';cache_raw=cache_path.read_bytes();converted=json.loads(cache_raw)
    inventory=cache.parent/'inventory.json';inventory_raw=inventory.read_bytes()
    if converted['manifest']!=selected.version or not converted['completed']or converted['unresolved']or sha(inventory_raw)!=converted['inventory_sha256']:raise ValueError('Current Windows shader cache is incomplete')
    inputs={previous_path.relative_to(ROOT).as_posix():sha(previous_raw),cache_path.relative_to(ROOT).as_posix():sha(cache_raw),inventory.relative_to(ROOT).as_posix():sha(inventory_raw)}
    for digest in [converted['generator_sha256']]+[r['sha256']for r in converted['conversion_dependencies']]:
        converter=cache/'Converters'/(digest+'.py')
        if sha(converter.read_bytes())!=digest:raise ValueError('Retained shader converter changed')
        inputs[converter.relative_to(ROOT).as_posix()]=digest
    shaders={(r['source']['input'].removeprefix('inputs/DefaultPackage/'),r['source']['path_id']):r for r in converted['shaders']if r['source']['input'].startswith('inputs/DefaultPackage/')}
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    filter_path=ROOT/FILTER;filter_before=filter_path.read_bytes()
    index_before=subprocess.check_output(['git','show',':'+FILTER],cwd=ROOT)
    head_before=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT).decode().strip()
    plans=[];payloads={};filter_plans=[]
    with CurrentNativeApk(selected.prepared_path/'native-conversion',selected.version)as apk:
        for pending in previous['pending']:
            if pending['reason']!='Current original object contents changed':continue
            name=pending['path'];old=candidates[name]
            if old['type']!='Shader':raise ValueError('Unexpected changed native object type')
            if name in dirty or name+'.meta'in dirty:raise ValueError('Concurrent shader edit')
            raw=(ROOT/name).read_bytes();meta=(ROOT/(name+'.meta')).read_bytes()
            if not matching_hash(raw,old['output_sha256'])or not matching_hash(meta,old['meta_sha256']):raise ValueError('Retained shader output changed')
            receipt_raw=(ROOT/old['receipt']).read_bytes();receipt=json.loads(receipt_raw)
            record=receipt.get('objects',receipt.get('resources',{}))[old['identity']]
            if record['source']!=old['source']or record['original_sha256']!=old['original_sha256']:raise ValueError('Historical shader selection changed')
            current=shaders[pending['source']['bundle'],pending['source']['path_id']]
            payload=(cache/current['path']).read_bytes()
            if sha(payload)!=current['sha256']or current['generator_sha256']!=converted['generator_sha256']:raise ValueError('Current converted shader changed')
            for program in current['programs']:
                if sha((cache/program['path']).read_bytes())!=program['sha256']:raise ValueError('Current original GPU program changed')
            before,after=program_domains(raw),program_domains(payload)
            if len(before)!=len(after)or any(a[0]!=b[0]for a,b in zip(before,after)):raise ValueError('Shader container format changed; separate validation required')
            names=[re.search(rb'\bShader\s+("[^"\r\n]+")\s*\{',b)for b in (raw,payload)]
            if not all(names)or names[0][1]!=names[1][1]:raise ValueError('Shader load name changed')
            obj,=[o for o in apk.objects(pending['source']['bundle'])if o.type.name=='Shader'and str(o.path_id)==pending['source']['path_id']]
            if sha(obj.get_raw_data())!=current['source']['object_sha256']:raise ValueError('Windows shader differs from current official object')
            if b'\r\n'in raw:payload=payload.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
            row=dict(path=name,previous_sha256=sha(raw),sha256=sha(payload),meta_sha256=sha(meta),
                source=apk.provenance(obj),original_sha256=current['source']['object_sha256'],
                historical_original_sha256=old['original_sha256'],converted_path=(cache/current['path']).relative_to(ROOT).as_posix(),
                converted_sha256=current['sha256'],programs=current['programs'],shader_name=names[0][1].decode(),
                previous_programs_per_pass=len(before[0][2]),programs_per_pass=len(after[0][2]),pass_count=len(after),dialects=[p[0]for p in after])
            if before!=after:
                if len({len(p[2])for p in before})!=1 or len({len(p[2])for p in after})!=1:raise ValueError('Shared filter needs per-pass domains')
                filter_plans.append(row)
            plans.append(row);payloads[name]=payload;inputs[old['receipt']]=sha(receipt_raw)
        inputs[apk.native_union_identity['path']]=apk.native_union_identity['sha256']
    if not plans:raise ValueError('No changed retained shaders selected')
    filter_after=update_filter(filter_before,filter_plans)
    index_after=update_filter(index_before,filter_plans)
    for name,digest in inputs.items():
        if sha((ROOT/name).read_bytes())!=digest:raise ValueError('Shader input changed')
    if filter_path.read_bytes()!=filter_before or subprocess.check_output(['git','show',':'+FILTER],cwd=ROOT)!=index_before:raise ValueError('Shared shader configuration changed concurrently')
    for row in plans:
        if sha((ROOT/row['path']).read_bytes())!=row['previous_sha256']or sha((ROOT/(row['path']+'.meta')).read_bytes())!=row['meta_sha256']:raise ValueError('Shader changed during staging')
    (work/'filter-before.cs').write_bytes(filter_before)
    (work/'filter-index-before.cs').write_bytes(index_before)
    (work/'filter-index-after.cs').write_bytes(index_after)
    patch=''.join(difflib.unified_diff(index_before.decode().splitlines(True),index_after.decode().splitlines(True),fromfile='a/'+FILTER,tofile='b/'+FILTER))
    (work/'filter-index.patch').write_bytes(patch.encode())
    for row in plans:
        path=ROOT/row['path'];temporary=path.with_name(path.name+'.current.tmp')
        temporary.write_bytes(payloads[row['path']]);temporary.replace(path)
    filter_path.write_bytes(filter_after)
    proof=dict(format=1,manifest=selected.version,apk_manifest=selected.apk_version,apk_sha256=selected.apk_sha256,
        inputs=[dict(path=p,sha256=s)for p,s in inputs.items()],
        generators=[dict(path=p,sha256=sha((ROOT/p).read_bytes()))for p in ('scripts/replace_current_retained_shader_programs.py','scripts/replace_current_native_shaders.py','scripts/replace_current_native_shader_domains.py')],
        outputs=plans,program_filter=dict(path=FILTER,head_before=head_before,index_before_sha256=sha(index_before),index_after_sha256=sha(index_after),
            changed_entries={r['path'].removeprefix('unity/'):r['programs_per_pass']for r in filter_plans},
            gpu_stage_delta=sum(r['pass_count']*(r['programs_per_pass']-r['previous_programs_per_pass'])*2 for r in filter_plans)),
        operation='Replace only already installed shaders with matching names, pass counts and program container dialects. Keep metadata/GUIDs and update exact program domains and related build counts. Other sessions\' configuration edits remain in the working tree; only this batch\'s count changes are prepared for staging. Same-format assets require no runtime validation.')
    destination.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    print('Current retained shaders:',len(plans),'domain entries:',len(filter_plans),'GPU stage delta:',proof['program_filter']['gpu_stage_delta'],flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True);parser.add_argument('--selection',type=Path,required=True)
    args=parser.parse_args();replace(args.work,args.selection)
