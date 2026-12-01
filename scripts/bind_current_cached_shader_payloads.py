"""Bind installed shaders identical to complete current Windows conversions."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from bind_current_map_entity_materials import matching_hash
from bind_current_materials import sha,pointers
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from UnityPy.classes.PPtr import PPtr


def encode(value):
    return (json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode()


def bind(work,selection):
    work=work.resolve();selection=selection.resolve();validation=(ROOT/'output/validation').resolve()
    if not work.is_relative_to(validation)or not selection.is_relative_to(validation):raise ValueError('Use isolated validation directories')
    work.mkdir(parents=True,exist_ok=True)
    destination=ROOT/'assets/reference/current-cached-shader-payloads-source-manifest.json'
    coverage_path=ROOT/'assets/reference/current-inline-native-objects-coverage-source-manifest.json'
    if destination.exists()or coverage_path.exists():raise FileExistsError('Retain current shader/coverage receipts')
    previous_path=ROOT/'assets/reference/current-inline-native-objects-source-manifest.json'
    previous_raw=previous_path.read_bytes();previous=json.loads(previous_raw)
    selection_raw=(selection/'candidates.json').read_bytes();candidates={r['path']:r for r in json.loads(selection_raw)}
    selected=OfficialSource();cache=selected.prepared_path/'native-conversion/all-assets/windows-shaders'
    cache_path=cache/'source-manifest.json';cache_raw=cache_path.read_bytes();converted=json.loads(cache_raw)
    inventory=cache.parent/'inventory.json';inventory_raw=inventory.read_bytes()
    if converted['manifest']!=selected.version or not converted['completed']or converted['unresolved']or sha(inventory_raw)!=converted['inventory_sha256']:raise ValueError('Current Windows conversion is incomplete')
    inputs={previous_path.relative_to(ROOT).as_posix():sha(previous_raw),cache_path.relative_to(ROOT).as_posix():sha(cache_raw),inventory.relative_to(ROOT).as_posix():sha(inventory_raw)}
    for digest in [converted['generator_sha256']]+[r['sha256']for r in converted['conversion_dependencies']]:
        file=cache/'Converters'/(digest+'.py')
        if sha(file.read_bytes())!=digest:raise ValueError('Retained shader converter changed')
        inputs[file.relative_to(ROOT).as_posix()]=digest
    shaders={(r['source']['input'].removeprefix('inputs/DefaultPackage/'),r['source']['path_id']):r for r in converted['shaders']if r['source']['input'].startswith('inputs/DefaultPackage/')}
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    outputs=[]
    with CurrentNativeApk(selected.prepared_path/'native-conversion',selected.version)as apk:
        for pending in previous['pending']:
            if pending['reason']!='Current object has dependencies requiring separate binding':continue
            path=pending['path'];old=candidates[path]
            if old['type']!='Shader':raise ValueError('Recover non-shader dependencies separately')
            if path in dirty or path+'.meta'in dirty:raise ValueError('Concurrent shader edits')
            raw=(ROOT/path).read_bytes();meta=(ROOT/(path+'.meta')).read_bytes()
            if not matching_hash(raw,old['output_sha256'])or not matching_hash(meta,old['meta_sha256']):raise ValueError('Historical shader output changed')
            receipt_raw=(ROOT/old['receipt']).read_bytes();receipt=json.loads(receipt_raw)
            record=receipt.get('objects',receipt.get('resources',{}))[old['identity']]
            if record['source']!=old['source']or record['original_sha256']!=old['original_sha256']:raise ValueError('Historical shader identity changed')
            source=pending['source'];current=shaders[source['bundle'],source['path_id']]
            payload=(cache/current['path']).read_bytes()
            if sha(payload)!=current['sha256']or current['generator_sha256']!=converted['generator_sha256']:raise ValueError('Current Windows shader output changed')
            if raw.replace(b'\r\n',b'\n')!=payload.replace(b'\r\n',b'\n'):raise ValueError('Installed shader differs from complete current conversion')
            for program in current['programs']:
                if sha((cache/program['path']).read_bytes())!=program['sha256']:raise ValueError('Current original GPU program changed')
            obj,=[o for o in apk.objects(source['bundle'])if o.type.name=='Shader'and str(o.path_id)==source['path_id']]
            original_sha=sha(obj.get_raw_data())
            if original_sha!=current['source']['object_sha256']or original_sha!=old['original_sha256']:raise ValueError('Complete current original differs')
            references=[]
            for value in pointers(obj.read_typetree(check_read=True)):
                dep=PPtr(**value,assetsfile=obj.assets_file).deref();dependency_source=apk.provenance(dep)
                if dep.type.name!='Shader':raise ValueError('Unsupported shader source dependency')
                dependency=shaders[dependency_source['bundle'],dependency_source['path_id']]
                if sha(dep.get_raw_data())!=dependency['source']['object_sha256']:raise ValueError('Dependency differs from complete current conversion input')
                references.append(dict(source=dependency_source,cab=dep.assets_file.name,original_sha256=dependency['source']['object_sha256'],name=dependency['source']['name']))
            outputs.append(dict(path=path,type='Shader',sha256=sha(raw),meta_sha256=sha(meta),source=apk.provenance(obj),cab=obj.assets_file.name,
                name=current['source']['name'],original_sha256=original_sha,historical_receipt=old['receipt'],
                converted_path=(cache/current['path']).relative_to(ROOT).as_posix(),converted_sha256=current['sha256'],
                shader_name=re.search(rb'\bShader\s+"([^"\r\n]+)"',raw)[1].decode(),source_references=references,
                operation='Retain the complete installed Windows shader identical to the verified current full conversion, including program bodies and ShaderLab declarations; keep metadata/GUID/path'))
            inputs[old['receipt']]=sha(receipt_raw)
        inputs[apk.native_union_identity['path']]=apk.native_union_identity['sha256']
    if not outputs:raise ValueError('No identical complete current shader payloads found')
    for file,digest in inputs.items():
        if sha((ROOT/file).read_bytes())!=digest:raise ValueError('Shader binding input changed')
    for r in outputs:
        if sha((ROOT/r['path']).read_bytes())!=r['sha256']or sha((ROOT/(r['path']+'.meta')).read_bytes())!=r['meta_sha256']:raise ValueError('Concurrent shader modification')
    generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(),sha256=sha(Path(__file__).read_bytes()))
    proof=dict(format=1,manifest=selected.version,apk_manifest=selected.apk_version,apk_sha256=selected.apk_sha256,
        inputs=[dict(path=p,sha256=s)for p,s in inputs.items()],generators=[generator],outputs=outputs,
        operation='Bind the already installed complete Windows shader payloads to exact current full conversions. Source dependencies match current conversion inputs; each dependent resource retains its own installed-payload provenance. No file conversion or runtime validation is needed for identical outputs.')
    proof_raw=encode(proof)
    replacement_path=ROOT/'assets/reference/current-retained-shader-programs-source-manifest.json'
    replacement_raw=replacement_path.read_bytes();replacement=json.loads(replacement_raw)
    combined={};coverage_inputs=[]
    for file,raw,receipt in ((previous_path,previous_raw,previous),(replacement_path,replacement_raw,replacement),(destination,proof_raw,proof)):
        if receipt['manifest']!=selected.version or receipt['apk_sha256']!=selected.apk_sha256:raise ValueError('Coverage source mismatch')
        coverage_inputs.append(dict(path=file.relative_to(ROOT).as_posix(),sha256=sha(raw)))
        for r in receipt['outputs']:
            if r['path']in combined:raise ValueError('Duplicate inline-object coverage')
            combined[r['path']]=dict(path=r['path'],type=r.get('type','Shader'),sha256=r['sha256'],meta_sha256=r['meta_sha256'],source=r['source'],source_receipt=file.relative_to(ROOT).as_posix())
    if set(combined)!=set(candidates):raise ValueError('Retained inline-object scope is incomplete')
    for r in combined.values():
        if sha((ROOT/r['path']).read_bytes())!=r['sha256']or sha((ROOT/(r['path']+'.meta')).read_bytes())!=r['meta_sha256']:raise ValueError('Coverage output changed')
    coverage=dict(format=1,manifest=selected.version,apk_manifest=selected.apk_version,apk_sha256=selected.apk_sha256,
        inputs=coverage_inputs,generators=[generator],selection_sha256=sha(selection_raw),outputs=list(combined.values()),pending=[],
        scope='The exact previously installed Mesh/Shader selection; source receipts distinguish unchanged self-contained objects, identical complete current Windows conversions and replaced same-format shader programs. No unused resource is converted.')
    destination.write_bytes(proof_raw);coverage_path.write_bytes(encode(coverage))
    print('Current complete cached shader payloads:',len(outputs),'exact combined selected coverage:',len(combined),'pending: 0',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True);parser.add_argument('--selection',type=Path,required=True)
    args=parser.parse_args();bind(args.work,args.selection)
