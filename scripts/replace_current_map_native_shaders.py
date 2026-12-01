"""Stage or install existing map shaders from verified current Windows outputs."""
import argparse
import difflib
import json
from pathlib import Path
import re
import subprocess

from bind_current_map_entity_materials import matching_hash
from bind_current_materials import sha
from current_native_apk import CurrentNativeApk
from official_apk import ROOT,UnityPy
from official_source import OfficialSource
from replace_current_native_shader_domains import FILTER,update_filter
from replace_current_native_shaders import program_domains


def encode(value):return (json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode()


def containers(raw):
    return re.findall(rb'\b(CGPROGRAM|HLSLPROGRAM)\s*\n.*?END(?:CG|HLSL)',raw,re.S)


def selectors(raw):
    text=raw.decode().replace('\r\n','\n')
    return [v.strip()for v in re.findall(r'(?m)^\s*#(?:pragma multi_compile[^\r\n]*|if[^\r\n]*|elif[^\r\n]*|else[^\r\n]*|endif[^\r\n]*)',text)]


def configure(raw,plans,additions):
    text=raw.decode();newline='\r\n'if'\r\n'in text else'\n'
    for path in additions:
        if '["'+path+'"]'in text:raise ValueError('New shader filter path already exists')
        entries=list(re.finditer(r'(?m)^            \["[^"\r\n]+\.shader"\] = \d+,',text))
        if not entries:raise ValueError('Sparse shader dictionary was not found')
        at=entries[-1].end();text=text[:at]+newline+'            ["'+path+'"] = 0,'+text[at:]
    return update_filter(text.encode(),plans)


def stage(work):
    selected=OfficialSource();cache=selected.prepared_path/'native-conversion/all-assets/windows-shaders'
    cache_path=cache/'source-manifest.json';cache_raw=cache_path.read_bytes();converted=json.loads(cache_raw)
    inventory=cache.parent/'inventory.json';inventory_raw=inventory.read_bytes()
    if converted['manifest']!=selected.version or not converted['completed']or converted['unresolved']or sha(inventory_raw)!=converted['inventory_sha256']:raise ValueError('Current Windows shader cache is incomplete')
    inputs={cache_path.relative_to(ROOT).as_posix():sha(cache_raw),inventory.relative_to(ROOT).as_posix():sha(inventory_raw)}
    for digest in [converted['generator_sha256']]+[r['sha256']for r in converted['conversion_dependencies']]:
        file=cache/'Converters'/(digest+'.py')
        if sha(file.read_bytes())!=digest:raise ValueError('Retained shader converter changed')
        inputs[file.relative_to(ROOT).as_posix()]=digest
    selection_raw=(work/'selection.json').read_bytes();selection=json.loads(selection_raw)
    mapping={r['path']:r for r in converted['shaders']}
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    filter_before=(ROOT/FILTER).read_bytes();index_before=subprocess.check_output(['git','show',':'+FILTER],cwd=ROOT)
    plans=[];filter_plans=[];additions=[];loaded={};objects={};fallbacks={};configurations=[]
    with CurrentNativeApk(selected.prepared_path/'native-conversion',selected.version)as apk:
        union=apk.native_union_identity;union_data=json.loads((ROOT/union['path']).read_bytes())
        union_rows={(r['package'],r['name']):r for r in union_data['inputs']if r.get('format')=='UnityFS'}
        for row in selection:
            path=row['path'];receipt_path=ROOT/row['receipt'];receipt_raw=receipt_path.read_bytes();receipt=json.loads(receipt_raw)
            if row['old']not in receipt['outputs']:raise ValueError('Historical map shader selection changed')
            raw=(ROOT/path).read_bytes();meta=(ROOT/(path+'.meta')).read_bytes()
            if path in dirty or path+'.meta'in dirty:raise ValueError('Concurrent map shader modification: '+path)
            if not matching_hash(raw,row['old']['sha256']):raise ValueError('Existing map shader differs from receipt')
            if row['old'].get('meta_sha256')and not matching_hash(meta,row['old']['meta_sha256']):raise ValueError('Existing shader metadata changed')
            current=mapping[row['converted_path']]
            if current['source']['name']!=row['old']['original_shader']or current['source']!=row['current']:raise ValueError('Current shader identity/name changed')
            payload=(cache/current['path']).read_bytes()
            if sha(payload)!=current['sha256']or current['generator_sha256']!=converted['generator_sha256']:raise ValueError('Current Windows shader changed')
            for p in current['programs']:
                if sha((cache/p['path']).read_bytes())!=p['sha256']:raise ValueError('Current GPU program changed')
            source=current['source'];parts=Path(source['input']).parts
            if len(parts)!=3 or parts[0]!='inputs'or parts[1]not in ('DefaultPackage','Launch'):raise ValueError('Recover actual current shader package')
            package,bundle=parts[1:];key=package,bundle
            if key not in loaded:
                if package=='DefaultPackage':
                    loaded[key]={ (o.assets_file.name,str(o.path_id)):o for o in apk.objects(bundle)}
                else:
                    verified=apk.reader.read(package,bundle);decoded=apk.decode(verified.data);input_row=union_rows[key]
                    if sha(decoded)!=input_row['decoded_sha256']or sha(verified.data)!=input_row['raw_sha256']:raise ValueError('Launch shader input differs from current union')
                    env=UnityPy.load(decoded)
                    loaded[key]={(o.assets_file.name,str(o.path_id)):o for o in env.objects}
                    loaded[('source',bundle)]=dict(bundle=bundle,bundle_hash=input_row['hash'],package=package,**verified.provenance)
            obj=loaded[key][source['cab'],source['path_id']]
            if obj.type.name!='Shader'or sha(obj.get_raw_data())!=source['object_sha256']:raise ValueError('Current converted shader source differs')
            form=obj.read().m_ParsedForm
            if form.m_Name!=row['old']['original_shader']:raise ValueError('Actual current shader name differs')
            provenance=apk.provenance(obj)if package=='DefaultPackage'else dict(loaded['source',bundle],path_id=str(obj.path_id))
            objects[form.m_Name]=(obj,provenance);fallbacks[form.m_Name]=form.m_FallbackName
            if not containers(raw)or containers(raw)!=containers(payload):raise ValueError('Map shader program container format changed; separate validation required')
            name=re.search(rb'\bShader\s+"([^"\r\n]+)"',raw)[1]
            payload,count=re.subn(rb'\bShader\s+"[^"\r\n]+"',lambda _:b'Shader "'+name+b'"',payload,count=1)
            if count!=1:raise ValueError('Current shader load name was not preserved')
            fallback=re.findall(rb'(?mi)^\s*Fallback\s+([^\r\n]+)',raw)
            if len(fallback)!=1:raise ValueError('Resolve original local fallback declaration')
            payload,count=re.subn(rb'(?mi)^(\s*)Fallback\s+[^\r\n]+',lambda m:m[1]+b'Fallback '+fallback[0].strip(),payload)
            if count!=1:raise ValueError('Current native output lacks its explicit fallback binding')
            try:before,after=program_domains(raw),program_domains(payload)
            except ValueError:
                # Fixed defines and mutually exclusive pragma groups are not
                # independent Boolean keywords. Keep their complete selectors.
                if selectors(raw)!=selectors(payload):raise ValueError('Non-Boolean program selection changed; recover its configuration')
                before=after=None
            registered=re.findall(rb'\["'+re.escape(path.removeprefix('unity/').encode())+rb'"\] = (\d+),',index_before)
            sparse=after is not None and any(d[1]and len(d[2])<(1<<len(d[1]))for d in after)
            if after is not None and(registered or sparse):
                counts={len(d[2])for d in after}
                if len(counts)!=1:raise ValueError('Sparse filter needs per-pass program counts')
                new_count=next(iter(counts));old_count=int(registered[0])if registered else 0
                if not registered:additions.append(path.removeprefix('unity/'))
                if new_count!=old_count:filter_plans.append(dict(path=path,previous_programs_per_pass=old_count,programs_per_pass=new_count,pass_count=len(after)))
            if b'\r\n'in raw:payload=payload.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
            target=work/'staged'/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(payload)
            plans.append(dict(path=path,type='Shader',previous_sha256=sha(raw),sha256=sha(payload),meta_sha256=sha(meta),
                source=provenance,cab=obj.assets_file.name,original_sha256=source['object_sha256'],name=form.m_Name,
                native_name=name.decode(),source_fallback=form.m_FallbackName,native_fallback=fallback[0].strip().decode(),
                converted_path=(cache/current['path']).relative_to(ROOT).as_posix(),converted_sha256=current['sha256'],
                pass_count=len(containers(payload)),dialects=[d.decode()for d in containers(payload)],
                keyword_selection='Identical complete fixed/mutually-exclusive selectors'if after is None else'Explicit program domains',
                historical_receipt=row['receipt']))
            inputs[row['receipt']]=sha(receipt_raw)
        # Bound-entity fallbacks are local load-name adaptations of actual
        # official fallback names. Verify their current native source identity.
        binding_path=ROOT/'unity/Assets/Official/World/Map/13/Source/native-entity-shader-bindings.json'
        binding_raw=binding_path.read_bytes();bindings=json.loads(binding_raw)
        for binding in bindings['bindings']:
            if binding['engine']:
                engine,=[r for r in converted['native_engine_bindings']if r['source']['name']==binding['original_name']]
                apk.load_builtin('assets/bin/Data/unity default resources')
                native=apk.env.get_cab('unity default resources').objects[int(binding['path_id'])]
                if sha(native.get_raw_data())!=engine['source']['object_sha256']:raise ValueError('Current engine shader source differs')
                engine_receipt=ROOT/'assets/reference/official-map/map13-entity-shader-bindings-source-manifest.json'
                engine_raw=engine_receipt.read_bytes();historical=json.loads(engine_raw)
                original,=[r for r in historical['engine']if r['original']['name']==binding['original_name']]
                windows=Path(original['counterpart']['path']);windows_raw=windows.read_bytes()
                if sha(windows_raw)!=original['counterpart']['file_sha256']:raise ValueError('Windows engine shader resources changed')
                sdk=UnityPy.load(windows_raw);counterpart,=[o for o in sdk.objects if o.type.name=='Shader'and str(o.path_id)==str(engine['counterpart']['windows_file_id'])]
                if sha(counterpart.get_raw_data())!=engine['counterpart']['windows_object_sha256']:raise ValueError('Current Windows engine shader counterpart differs')
                inputs[engine_receipt.relative_to(ROOT).as_posix()]=sha(engine_raw);inputs[windows.as_posix()]=sha(windows_raw)
                continue
            if binding['original_name']not in objects:raise ValueError('Shader binding closure is outside selected current shaders')
            obj,_=objects[binding['original_name']]
            if obj.assets_file.name!=binding['cab']or str(obj.path_id)!=binding['path_id']:raise ValueError('Runtime shader lookup identity changed')
            if fallbacks[binding['original_name']]!=binding['original_fallback']:raise ValueError('Official fallback changed; update local binding graph')
            if binding['fallback_native_name']:
                expected='"'+binding['fallback_native_name']+'"'
                actual=next(p['native_fallback']for p in plans if p['path']=='unity/'+binding['path'])
                if actual!=expected:raise ValueError('Native fallback load-name binding changed')
            current,=[r for r in converted['shaders']if r['source']['input']=='inputs/DefaultPackage/defaultpackage_unityshaders.bundle'and r['source']['name']==binding['original_name']]
            for program in binding['programs']:
                matches=[p for p in current['programs']if p['pass_index']==program['pass_index']and sorted(p['keywords'])==sorted(program['keywords'])]
                if len(matches)!=1:raise ValueError('Source binding GPU program identity changed')
                source_program,=matches;source_raw=(ROOT/program['path']).read_bytes()
                if sha(source_raw)!=source_program['sha256']:raise ValueError('Existing source program differs from current native program')
                program['index']=source_program['index'];program['sha256']=sha(source_raw)
                inputs[program['path']]=sha(source_raw)
        bindings['manifest']=selected.version
        binding_after=encode(bindings)
        catalog_path=ROOT/'unity/Assets/Game/Resources/Map13/Native/entity-shader-catalog.asset'
        catalog_raw=catalog_path.read_bytes();catalog_meta=Path(str(catalog_path)+'.meta').read_bytes()
        if catalog_path.relative_to(ROOT).as_posix()in dirty or binding_path.relative_to(ROOT).as_posix()in dirty:raise ValueError('Concurrent shader catalog edit')
        catalog_after,count=re.subn(rb'(?m)^  manifest: [^\r\n]+',lambda _:b'  manifest: '+selected.version.encode(),catalog_raw)
        if count!=1:raise ValueError('Native shader catalog provenance field changed')
        for file,before,after in ((binding_path,binding_raw,binding_after),(catalog_path,catalog_raw,catalog_after)):
            name=file.relative_to(ROOT).as_posix();meta=Path(str(file)+'.meta').read_bytes()
            target=work/'staged'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(after)
            configurations.append(dict(path=name,previous_sha256=sha(before),sha256=sha(after),meta_sha256=sha(meta),operation='Update verified shader payload provenance while preserving lookup keys, shader GUIDs and catalog layout'))
        inputs[binding_path.relative_to(ROOT).as_posix()]=sha(binding_raw)
        inputs[union['path']]=union['sha256']
    after=configure(filter_before,filter_plans,additions);index_after=configure(index_before,filter_plans,additions)
    for path,digest in inputs.items():
        if sha((ROOT/path).read_bytes())!=digest:raise ValueError('Map shader input changed while staging')
    (work/'filter-before.cs').write_bytes(filter_before);(work/'filter-after.cs').write_bytes(after)
    (work/'filter-index-before.cs').write_bytes(index_before);(work/'filter-index-after.cs').write_bytes(index_after)
    patch=''.join(difflib.unified_diff(index_before.decode().splitlines(True),index_after.decode().splitlines(True),fromfile='a/'+FILTER,tofile='b/'+FILTER));(work/'filter-index.patch').write_bytes(patch.encode())
    plan=dict(format=1,manifest=selected.version,apk_manifest=selected.apk_version,apk_sha256=selected.apk_sha256,
        selection_sha256=sha(selection_raw),inputs=[dict(path=p,sha256=s)for p,s in inputs.items()],
        generators=[dict(path=p,sha256=sha((ROOT/p).read_bytes()))for p in ('scripts/replace_current_map_native_shaders.py','scripts/replace_current_native_shader_domains.py','scripts/replace_current_native_shaders.py')],
        outputs=plans,configurations=configurations,program_filter=dict(path=FILTER,changes=filter_plans,additions=additions,index_before_sha256=sha(index_before),index_after_sha256=sha(index_after),working_before_sha256=sha(filter_before),working_after_sha256=sha(after)),
        operation='Replace only selected existing map shaders with matching program container formats. Verify actual current DefaultPackage/Launch objects, preserve load names, native fallback bindings and metadata; synchronize exact sparse program domains. Fixed and mutually exclusive keyword selectors retain their existing format. Same-format replacement needs no runtime validation.')
    (work/'plan.json').write_bytes(encode(plan));print('Staged map shaders:',len(plans),'filter updates:',len(filter_plans),'new filter entries:',len(additions),flush=True)


def install(work):
    destination=ROOT/'assets/reference/official-map/current-map-native-shaders-source-manifest.json'
    if destination.exists():raise FileExistsError(destination)
    proof=json.loads((work/'plan.json').read_bytes())
    for r in proof['inputs']+proof['generators']:
        if sha((ROOT/r['path']).read_bytes())!=r['sha256']:raise ValueError('Staged shader input/generator changed')
    for r in proof['outputs']+proof['configurations']:
        if sha((ROOT/r['path']).read_bytes())!=r['previous_sha256']or sha((ROOT/(r['path']+'.meta')).read_bytes())!=r['meta_sha256']:raise ValueError('Concurrent shader change before install')
        if sha((work/'staged'/r['path']).read_bytes())!=r['sha256']:raise ValueError('Staged shader changed')
    f=proof['program_filter'];path=ROOT/f['path']
    if sha(path.read_bytes())!=f['working_before_sha256']or sha(subprocess.check_output(['git','show',':'+f['path']],cwd=ROOT))!=f['index_before_sha256']:raise ValueError('Shared program filter changed before install')
    for r in proof['outputs']+proof['configurations']:
        path=ROOT/r['path'];temp=path.with_name(path.name+'.current.tmp');temp.write_bytes((work/'staged'/r['path']).read_bytes());temp.replace(path)
    configured={r['path']:r['sha256']for r in proof['configurations']}
    for r in proof['inputs']:
        if r['path']in configured:r['sha256']=configured[r['path']]
    (ROOT/f['path']).write_bytes((work/'filter-after.cs').read_bytes());destination.write_bytes(encode(proof))
    print('Installed current map shaders:',len(proof['outputs']),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True);parser.add_argument('--install',action='store_true')
    args=parser.parse_args();work=args.work.resolve()
    if not work.is_relative_to((ROOT/'output/validation').resolve()):raise ValueError('Use an isolated validation directory')
    install(work)if args.install else stage(work)
