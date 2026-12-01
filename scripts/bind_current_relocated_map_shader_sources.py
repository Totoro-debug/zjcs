"""Resolve stored GLSL programs moved between passes by exact complete content."""
import argparse
import json
from pathlib import Path
import subprocess

from bind_current_map_entity_materials import matching_hash
from bind_current_materials import sha
from official_apk import Apk,ROOT
from official_source import OfficialSource


def bind(work):
    work=work.resolve()
    if not work.is_relative_to((ROOT/'output/validation').resolve()):raise ValueError('Use an isolated validation directory')
    work.mkdir(parents=True,exist_ok=True)
    path=ROOT/'assets/reference/official-map/current-map-shader-source-texts-source-manifest.json'
    before=path.read_bytes();proof=json.loads(before)
    if not proof['unresolved']:raise ValueError('No unresolved GLSL source mappings')
    source=OfficialSource()
    cache=source.prepared_path/'native-conversion/all-assets/windows-shaders'
    cache_path=cache/'source-manifest.json';cache_raw=cache_path.read_bytes();converted=json.loads(cache_raw)
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256 or converted['manifest']!=source.version or not converted['completed']or converted['unresolved']:
        raise ValueError('Current GLSL inputs differ from the selected source')
    input_record,=[r for r in proof['inputs']if r['path']==cache_path.relative_to(ROOT).as_posix()]
    if input_record['sha256']!=sha(cache_raw):raise ValueError('Complete source cache changed')
    dirty=set(subprocess.check_output(['git','diff','--name-only','-z','HEAD'],cwd=ROOT).decode().split('\0'))
    if path.relative_to(ROOT).as_posix()in dirty:raise ValueError('Concurrent GLSL receipt changes')
    current={r['source']['path_id']:r for r in converted['shaders']if r['source']['input']=='inputs/DefaultPackage/defaultpackage_unityshaders.bundle'}
    resolved=[]
    with Apk.current() as apk:
        objects={str(o.path_id):o for o in apk.objects('defaultpackage_unityshaders.bundle')if o.type.name=='Shader'}
        shaders={r['source']['path_id']:r for r in proof['shaders']}
        for pending in proof['unresolved']:
            previous=pending['previous'];pid=pending['shader_path_id'];shader=current[pid];obj=objects[pid]
            if sha(obj.get_raw_data())!=shader['source']['object_sha256']:raise ValueError('Current full shader source changed')
            matches=[r for r in shader['programs']if r['sha256']==previous['sha256']and sorted(r['keywords'])==sorted(previous['keywords'])]
            if len(matches)!=1:raise ValueError('Current program content/keyword identity is not unique: '+pending['path'])
            program,=matches;raw=(ROOT/pending['path']).read_bytes();meta=(ROOT/(pending['path']+'.meta')).read_bytes()
            if pending['path']in dirty or pending['path']+'.meta'in dirty:raise ValueError('Concurrent GLSL source edits')
            if sha((cache/program['path']).read_bytes())!=program['sha256']or not matching_hash(raw,program['sha256']):
                raise ValueError('Complete GLSL program bytes differ')
            historical=[]
            for input_record in proof['inputs']:
                if not input_record['path'].startswith('assets/reference/official-map/'):continue
                historical_raw=(ROOT/input_record['path']).read_bytes()
                if sha(historical_raw)!=input_record['sha256']:raise ValueError('Historical shader selection changed')
                receipt=json.loads(historical_raw)
                if any(previous in row.get('programs',[])for row in receipt.get('shaders',receipt.get('inputs',[]))):
                    historical.append(input_record['path'])
            if not historical:raise ValueError('Existing GLSL program has no exact historical source declaration')
            resolved.append(dict(path=pending['path'],sha256=sha(raw),meta_sha256=sha(meta),previous_sha256=sha(raw),
                shader_path_id=pid,subshader=program.get('subshader',0),pass_index=program['pass_index'],
                previous_pass_index=previous['pass_index'],keywords=program['keywords'],
                previous_program_index=previous['index'],current_program_index=program['index'],current_gpu_type=program['gpu_type'],
                current_source=dict(path=(cache/program['path']).relative_to(ROOT).as_posix(),sha256=program['sha256']),
                historical_receipts=historical,
                format='Identical complete GLSL UTF-8 text; unique current keyword/content identity across changed pass positions'))
            shaders[pid]=dict(source=apk.provenance(obj),cab=obj.assets_file.name,name=shader['source']['name'],object_sha256=shader['source']['object_sha256'])
        proof['shaders']=list(shaders.values())
    old_paths={r['path']for r in proof['outputs']}
    if old_paths&{r['path']for r in resolved}:raise ValueError('Duplicate current GLSL output coverage')
    proof['outputs'].extend(resolved);proof['unresolved']=[]
    proof['supplemental_generators']=[dict(path=Path(__file__).relative_to(ROOT).as_posix(),sha256=sha(Path(__file__).read_bytes()))]
    proof['previous_receipt_sha256']=sha(before)
    proof['previous_receipt_git_commit']=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT).decode().strip()
    proof['operation']+=' Programs moved between passes are bound only when complete source bytes and keywords identify exactly one current program; preserve the local filename and record the actual current pass.'
    if path.read_bytes()!=before:raise ValueError('Concurrent GLSL receipt edit before installation')
    path.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    own=[path.relative_to(ROOT).as_posix(),Path(__file__).relative_to(ROOT).as_posix()]
    (work/'own-paths.nul').write_bytes(('\0'.join(own)+'\0').encode())
    print('Resolved',len(resolved),'identical stored GLSL programs; total current source texts',len(proof['outputs']))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True)
    bind(parser.parse_args().work)
