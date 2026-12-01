"""Stage/install current shader supplements through explicit recorded bindings."""
import argparse
import difflib
import json
from pathlib import Path
import re
import subprocess

from bind_current_materials import sha
from bind_current_map_entity_materials import matching_hash
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from replace_current_map_native_shaders import containers,selectors,configure,encode
from replace_current_native_shader_domains import FILTER
from replace_current_native_shaders import program_domains


def stage(work, destination=None):
    source=OfficialSource();cache=source.prepared_path/'native-conversion/all-assets/windows-shaders'
    cache_path=cache/'source-manifest.json';cache_raw=cache_path.read_bytes();converted=json.loads(cache_raw)
    inventory=cache.parent/'inventory.json';inventory_raw=inventory.read_bytes()
    if converted['manifest']!=source.version or not converted['completed']or converted['unresolved']or sha(inventory_raw)!=converted['inventory_sha256']:raise ValueError('Current Windows shader conversion is incomplete')
    inputs={cache_path.relative_to(ROOT).as_posix():sha(cache_raw),inventory.relative_to(ROOT).as_posix():sha(inventory_raw)}
    for digest in [converted['generator_sha256']]+[r['sha256']for r in converted['conversion_dependencies']]:
        file=cache/'Converters'/(digest+'.py')
        if sha(file.read_bytes())!=digest:raise ValueError('Shader converter snapshot changed')
        inputs[file.relative_to(ROOT).as_posix()]=digest
    selection_raw=(work/'selection.json').read_bytes();selection=json.loads(selection_raw)
    current_by_path={r['path']:r for r in converted['shaders']}
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    filter_before=(ROOT/FILTER).read_bytes();index_before=subprocess.check_output(['git','show',':'+FILTER],cwd=ROOT)
    plans=[];filter_plans=[];additions=[];pending=list(selection['pending'])
    with CurrentNativeApk(source.prepared_path/'native-conversion',source.version)as apk:
        for old in selection['selected']:
            path=old['path'];raw=(ROOT/path).read_bytes();meta=(ROOT/(path+'.meta')).read_bytes()
            if path in dirty or path+'.meta'in dirty:raise ValueError('Concurrent shader edit: '+path)
            if sha(raw)!=old['previous_sha256']or sha(meta)!=old['meta_sha256']:raise ValueError('Selected existing shader/metadata changed')
            receipt_raw=None;receipt=None
            if old['receipt'] is not None:
                receipt_raw=(ROOT/old['receipt']).read_bytes();receipt=json.loads(receipt_raw)
                recorded=receipt
                for key in old['record_keys']:recorded=recorded[key]
                if recorded!=old['original']:raise ValueError('Historical shader record changed')
            current=current_by_path[old['converted_path']]
            if current['source']!=old['current']:raise ValueError('Recover current shader input identity')
            payload=(cache/current['path']).read_bytes()
            if sha(payload)!=current['sha256']or current['generator_sha256']!=converted['generator_sha256']:raise ValueError('Converted current shader changed')
            if old['receipt'] is None:
                normalized=re.sub(rb'\bShader\s+"[^"\r\n]+"',b'Shader "__SOURCE_NAME__"',raw.replace(b'\r\n',b'\n'),count=1)
                expected=re.sub(rb'\bShader\s+"[^"\r\n]+"',b'Shader "__SOURCE_NAME__"',payload.replace(b'\r\n',b'\n'),count=1)
                if normalized!=expected:raise ValueError('Complete current converted shader identity changed')
            elif old['method'].startswith('Full historical'):
                normalized=re.sub(rb'\bShader\s+"[^"\r\n]+"',lambda _:b'Shader "'+current['source']['name'].encode()+b'"',raw,count=1)
                digests=[r.get('sha256')for key in ('converted','cache')for r in [recorded.get(key)]if isinstance(r,dict)and str(r.get('path','')).endswith('.shader')]
                if not any(d and matching_hash(normalized,d)for d in digests):raise ValueError('Historical complete conversion mapping changed')
            elif old['method'].startswith('Recorded native shader name'):
                installed=receipt.get('installed_output_sha256',receipt.get('installed',receipt.get('outputs',{})))
                if isinstance(installed,list):installed={r['path']:r['sha256']for r in installed if isinstance(r,dict)and 'path'in r and 'sha256'in r}
                if not matching_hash(raw,installed[path])or recorded['name']!=current['source']['name']:raise ValueError('Recorded native name/output mapping changed')
            elif old['method'].startswith('Explicit native source/output'):
                installed=receipt.get('installed_output_sha256',receipt.get('outputs'))
                if installed is None:installed=[receipt['output']]
                if isinstance(installed,list):installed={r['path']:r['sha256']for r in installed}
                if not matching_hash(raw,installed[path]):raise ValueError('Historical installed shader changed')
                if str(recorded.get('source',recorded)['path_id'])!=current['source']['path_id']:raise ValueError('Explicit native object binding changed')
                rule=old['binding_rule']
                if rule=='recorded output':
                    if recorded.get('output',recorded.get('path'))!=path:raise ValueError('Native record names a different installed shader')
                elif rule=='single shader':
                    if old['record_keys']!=['shader']:raise ValueError('Expected the single recorded shader')
                elif rule=='sole installed shader':
                    if [p for p in installed if p.endswith('.shader')]!=[path]:raise ValueError('Expected a single installed shader in the source catalog')
                elif rule=='screen blur':
                    if Path(path).name!=recorded['windows_shader']or not matching_hash(raw,recorded['windows_sha256']):raise ValueError('Blur conversion names a different installed shader')
                elif rule=='single shader input':
                    if old['record_keys']!=['input']or receipt['output']['path']!=path:raise ValueError('Expected the single recorded shader input/output')
                elif rule=='map14 root fog':
                    expected='Zjcs/Official/World/Map14/RootFog/'+recorded['name'].rsplit('/',1)[-1]
                    if re.search(rb'\bShader\s+"([^"\r\n]+)"',raw)[1].decode()!=expected:raise ValueError('Root fog generator load-name binding changed')
                else:raise ValueError('Unsupported explicit native binding rule')
            elif old['method']=='Declared native shader/output record':
                if not matching_hash(raw,recorded)or re.search(rb'\bShader\s+"([^"\r\n]+)"',raw)[1].decode()!=current['source']['name']:raise ValueError('Declared native shader/output identity changed')
            elif old['method']=='Catalog native shader':
                digest=recorded if isinstance(recorded,str)else recorded['sha256']
                if not matching_hash(raw,digest):raise ValueError('Historical catalog shader output changed')
                catalog=old['catalog'];data_raw=(ROOT/catalog['path']).read_bytes()
                installed=receipt.get('outputs',{receipt.get('output'):receipt.get('output_sha256')})
                if isinstance(installed,list):installed={r['path']:r['sha256']for r in installed}
                if sha(data_raw)!=catalog['sha256']:raise ValueError('Selected shader catalog changed')
                if not matching_hash(data_raw,installed[catalog['path']]):
                    from current_conversion_state import records
                    transition=catalog['transition_receipt'];transition_raw=(ROOT/transition).read_bytes();document=json.loads(transition_raw)
                    if document['manifest']!=source.version or not any(r['path']==catalog['path']and r.get('previous_sha256')==installed[catalog['path']]and r['sha256']==sha(data_raw)for r in records(document)):raise ValueError('Historical catalog has no explicit current conversion')
                    inputs[transition]=sha(transition_raw)
                record=json.loads(data_raw)
                for key in catalog['record_keys']:record=record[key]
                if record!=catalog['record']:raise ValueError('Shader catalog row changed')
                if catalog['kind']=='gray':
                    pid=record['shaderSource']['path_id'];installed_path=record['shaderPath']
                    if current['source']['name']!='UI/Gray':raise ValueError('Gray catalog native shader changed')
                elif catalog['kind']=='hud':
                    pid=record['key'];installed_path=record['path']
                    if current['source']['name']!=record['name']:raise ValueError('HUD catalog native shader changed')
                elif catalog['kind']=='timeline':
                    pid=record['key'].rsplit(':',1)[-1]
                    aliases={'Sprites/DefaultZWrite':'TimelineSpriteZWrite','Universal Render Pipeline/2D/Sprite-Unlit-Default':'TimelineSprite','UI/EffectDistort':'TimelineEffectDistort'}
                    installed_path='Assets/Game/Runtime/Presentation/Combat/Shaders/'+aliases[record['name']]+'.shader'
                    if current['source']['name']!=record['name']:raise ValueError('Timeline catalog native shader changed')
                else:raise ValueError('Unsupported shader catalog')
                if str(pid)!=current['source']['path_id']or installed_path!=path.removeprefix('unity/'):raise ValueError('Catalog points to a different installed shader')
                inputs[catalog['path']]=sha(data_raw)
            for p in current['programs']:
                if sha((cache/p['path']).read_bytes())!=p['sha256']:raise ValueError('Current native GPU source changed')
            src=current['source']
            if src['input'].startswith('inputs/DefaultPackage/'):
                objects=apk.objects(src['input'].removeprefix('inputs/DefaultPackage/'))
            elif src['input']=='inputs/data.unity3d':
                apk.load_builtin('assets/bin/Data/data.unity3d')
                objects=apk.env.get_cab(src['cab']).objects.values()
            else:raise ValueError('Recover current shader input package')
            obj,=[o for o in objects if o.type.name=='Shader'and str(o.path_id)==src['path_id']and o.assets_file.name==src['cab']]
            if sha(obj.get_raw_data())!=src['object_sha256']:raise ValueError('Current native shader differs from conversion')
            if not containers(raw)or containers(raw)!=containers(payload):
                pending.append(dict(path=path,receipt=old['receipt'],reason='Program container format changed; separate validation required'));continue
            name=re.search(rb'\bShader\s+"([^"\r\n]+)"',raw)[1]
            payload,n=re.subn(rb'\bShader\s+"[^"\r\n]+"',lambda _:b'Shader "'+name+b'"',payload,count=1)
            if n!=1:raise ValueError('Shader load name adaptation failed')
            fallbacks=re.findall(rb'(?mi)^\s*Fallback\s+([^\r\n]+)',raw)
            if len(fallbacks)>1:raise ValueError('Recover local native fallback binding: '+path)
            if fallbacks:
                payload,n=re.subn(rb'(?mi)^(\s*)Fallback\s+[^\r\n]+',lambda m:m[1]+b'Fallback '+fallbacks[0].strip(),payload)
            else:
                payload,n=re.subn(rb'(?mi)^\s*Fallback\s+Off\s*$',b'',payload)
            if n!=1:raise ValueError('Current conversion lacks an explicit fallback declaration: '+path)
            try:after=program_domains(payload)
            except ValueError:
                if selectors(raw)!=selectors(payload):raise ValueError('Fixed/mutually exclusive shader selectors changed')
                after=None
            registered=re.findall(rb'\["'+re.escape(path.removeprefix('unity/').encode())+rb'"\] = (\d+),',index_before)
            sparse=after is not None and any(p[1]and len(p[2])<(1<<len(p[1]))for p in after)
            if after is not None and(registered or sparse):
                counts={len(p[2])for p in after}
                if len(counts)!=1:raise ValueError('Sparse shader passes need separate program domains')
                new_count=next(iter(counts));old_count=int(registered[0])if registered else 0
                if not registered:additions.append(path.removeprefix('unity/'))
                if new_count!=old_count:filter_plans.append(dict(path=path,previous_programs_per_pass=old_count,programs_per_pass=new_count,pass_count=len(after)))
            if b'\r\n'in raw:payload=payload.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
            target=work/'staged'/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(payload)
            plans.append(dict(path=path,type='Shader',previous_sha256=sha(raw),sha256=sha(payload),meta_sha256=sha(meta),source=apk.provenance(obj),cab=obj.assets_file.name,
                original_sha256=src['object_sha256'],name=src['name'],native_name=name.decode(),native_fallback=fallbacks[0].strip().decode()if fallbacks else'',
                historical_receipt=old['receipt'],historical_record_keys=old['record_keys'],identity_binding=old['method'],
                catalog_binding={k:v for k,v in old.get('catalog',{}).items()if k!='record'},
                converted_path=(cache/current['path']).relative_to(ROOT).as_posix(),converted_sha256=current['sha256'],
                pass_count=len(containers(payload)),dialects=[p.decode()for p in containers(payload)]))
            if receipt_raw is not None:inputs[old['receipt']]=sha(receipt_raw)
        inputs[apk.native_union_identity['path']]=apk.native_union_identity['sha256']
    after=configure(filter_before,filter_plans,additions);index_after=configure(index_before,filter_plans,additions)
    for path,digest in inputs.items():
        if sha((ROOT/path).read_bytes())!=digest:raise ValueError('Shader source input changed while staging')
    for filename,raw in (('filter-before.cs',filter_before),('filter-after.cs',after),('filter-index-before.cs',index_before),('filter-index-after.cs',index_after)):(work/filename).write_bytes(raw)
    patch=''.join(difflib.unified_diff(index_before.decode().splitlines(True),index_after.decode().splitlines(True),fromfile='a/'+FILTER,tofile='b/'+FILTER));(work/'filter-index.patch').write_bytes(patch.encode())
    proof=dict(format=1,manifest=source.version,apk_manifest=source.apk_version,apk_sha256=source.apk_sha256,selection_sha256=sha(selection_raw),
        inputs=[dict(path=p,sha256=s)for p,s in inputs.items()],generators=[dict(path=p,sha256=sha((ROOT/p).read_bytes()))for p in ('scripts/replace_current_shader_supplements.py','scripts/replace_current_map_native_shaders.py','scripts/replace_current_native_shader_domains.py','scripts/replace_current_native_shaders.py')],
        outputs=plans,pending=pending,program_filter=dict(path=FILTER,changes=filter_plans,additions=additions,index_before_sha256=sha(index_before),index_after_sha256=sha(index_after),working_before_sha256=sha(filter_before),working_after_sha256=sha(after)),
        destination=destination or 'assets/reference/current-shader-supplements-source-manifest.json',
        operation='Refresh only selected existing shader files from the complete current Windows conversion. Preserve program container formats, load names, fallback declarations, paths and metadata GUIDs; update exact build program domains. Same-format direct replacement requires no runtime validation. Unresolved priority hints are outside the completed output scope.')
    (work/'plan.json').write_bytes(encode(proof));print('Staged current shader files:',len(plans),'filter updates:',len(filter_plans),'additions:',len(additions),'pending hints:',len(pending),flush=True)


def install(work):
    proof=json.loads((work/'plan.json').read_bytes())
    destination=ROOT/proof.get('destination','assets/reference/current-shader-supplements-source-manifest.json')
    if destination.parent!=(ROOT/'assets/reference')or destination.exists():raise ValueError('Use a new source receipt in assets/reference')
    for r in proof['inputs']+proof['generators']:
        if sha((ROOT/r['path']).read_bytes())!=r['sha256']:raise ValueError('Shader staging input/generator changed')
    for r in proof['outputs']:
        if sha((ROOT/r['path']).read_bytes())!=r['previous_sha256']or sha((ROOT/(r['path']+'.meta')).read_bytes())!=r['meta_sha256']:raise ValueError('Concurrent shader edit before install')
        if sha((work/'staged'/r['path']).read_bytes())!=r['sha256']:raise ValueError('Staged shader payload changed')
    f=proof['program_filter']
    if sha((ROOT/f['path']).read_bytes())!=f['working_before_sha256']or sha(subprocess.check_output(['git','show',':'+f['path']],cwd=ROOT))!=f['index_before_sha256']:raise ValueError('Shared shader program filter changed')
    for r in proof['outputs']:
        path=ROOT/r['path'];temp=path.with_name(path.name+'.current.tmp');temp.write_bytes((work/'staged'/r['path']).read_bytes());temp.replace(path)
    (ROOT/f['path']).write_bytes((work/'filter-after.cs').read_bytes());destination.write_bytes(encode(proof))
    print('Installed current same-format shaders:',len(proof['outputs']),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True);parser.add_argument('--install',action='store_true');parser.add_argument('--receipt');args=parser.parse_args();work=args.work.resolve()
    if not work.is_relative_to((ROOT/'output/validation').resolve()):raise ValueError('Use an isolated validation directory')
    install(work)if args.install else stage(work,args.receipt)
