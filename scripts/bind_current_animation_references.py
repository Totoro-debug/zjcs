"""Bind unchanged animation contents through declared script and native GUID maps."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from bind_current_materials import sha,pointers,guid_owners
from bind_current_map_entity_materials import matching_hash
from current_native_apk import CurrentNativeApk
from install_current_animation_assets import package_scripts
from official_apk import ROOT
from official_source import OfficialSource
from UnityPy.classes.PPtr import PPtr


def bind(work):
    work=work.resolve()
    if not work.is_relative_to((ROOT/'output/validation').resolve()):raise ValueError('Use an isolated validation directory')
    path=ROOT/'assets/reference/current-native-animation-assets-source-manifest.json'
    before=path.read_bytes();proof=json.loads(before)
    candidates={r['path']:r for r in json.loads((work/'candidates.json').read_bytes())}
    wanted=set()
    for row in proof['pending']:wanted.update(re.findall(rb'guid: ([a-f0-9]{32})',(ROOT/row['path']).read_bytes()))
    standards=package_scripts({r.decode()for r in wanted})
    source=OfficialSource();resolved=[];pending=[];inputs={r['path']:r['sha256']for r in proof['inputs']}
    dirty=set(subprocess.check_output(['git','diff','--name-only','-z','HEAD'],cwd=ROOT).decode().split('\0'))
    with CurrentNativeApk(source.prepared_path/'native-conversion',source.version)as apk:
        for row in proof['pending']:
            old=candidates[row['path']]
            if 'source'not in row or 'scene-local'in row['reason']:pending.append(row);continue
            src=row['source'];objects=apk.objects(src['bundle'])
            obj=next(o for o in objects if o.type.name==old['type']and str(o.path_id)==src['path_id'])
            if sha(obj.get_raw_data())!=old['original_sha256']:pending.append(row);continue
            raw=(ROOT/row['path']).read_bytes();meta=(ROOT/(row['path']+'.meta')).read_bytes()
            if row['path']in dirty or row['path']+'.meta'in dirty:raise ValueError('Concurrent referenced animation edits')
            if not matching_hash(raw,old['output_sha256'])or not matching_hash(meta,old['meta_sha256']):raise ValueError('Existing animation changed')
            receipt_raw=(ROOT/old['receipt']).read_bytes();receipt=json.loads(receipt_raw)
            inputs[old['receipt']]=sha(receipt_raw)
            owners=guid_owners(receipt);script_rows=receipt.get('script_bindings',receipt.get('native_scripts',{}))
            actual={r.decode()for r in re.findall(rb'guid: ([a-f0-9]{32})',raw)};bindings={};supported=True
            for value in pointers(obj.read_typetree(check_read=True)):
                dep=PPtr(**value,assetsfile=obj.assets_file).deref();source_record=apk.provenance(dep)
                targets=[]
                if dep.type.name=='MonoScript':
                    typ=dep.read();full='.'.join(filter(None,(typ.m_Namespace,typ.m_ClassName)))
                    for guid,r in standards.items():
                        if guid in actual and r['full_name']==full and r['assembly']==typ.m_AssemblyName.removesuffix('.dll'):
                            targets.append((guid,r['inputs'],dict(kind='Current SDK script type',full_name=full)))
                    if isinstance(script_rows,dict):
                        for name,r in script_rows.items():
                            if name not in (full,typ.m_ClassName)or not isinstance(r,dict):continue
                            ptr=r.get('pointer',{});guid=ptr.get('guid');file=r.get('path')
                            if guid not in actual or not file or not(ROOT/file).is_file():continue
                            current=(ROOT/file).read_bytes();metadata=(ROOT/(file+'.meta')).read_bytes()
                            if r.get('sha256')!=sha(current)or r.get('meta_sha256')!=sha(metadata):continue
                            if not re.search(rb'^guid: '+guid.encode()+rb'\r?$',metadata,re.M):continue
                            targets.append((guid,[dict(path=file,sha256=sha(current)),dict(path=file+'.meta',sha256=sha(metadata))],dict(kind='Explicit existing native script binding',original_type=full,declared_type=name)))
                else:
                    for guid,r in owners.items():
                        if guid not in actual or r.get('type')!=dep.type.name:continue
                        original=r.get('original_sha256',r.get('raw_sha256',r.get('payload_sha256')))
                        if str(r['source']['path_id'])!=str(dep.path_id)or original!=sha(dep.get_raw_data()):continue
                        targets.append((guid,[],dict(kind='Native GUID ownership and identical current dependency object',type=dep.type.name)))
                unique={t[0]:t for t in targets}
                if len(unique)!=1:supported=False;break
                guid,source_inputs,detail=next(iter(unique.values()))
                bindings[guid]=dict(guid=guid,source=source_record,cab=dep.assets_file.name,original_sha256=sha(dep.get_raw_data()),binding=detail)
                for item in source_inputs:inputs[item['path']]=item['sha256']
            if not supported or set(bindings)!=actual:pending.append(row);continue
            resolved.append(dict(path=row['path'],previous_sha256=sha(raw),sha256=sha(raw),meta_sha256=sha(meta),type=old['type'],
                source=apk.provenance(obj),cab=obj.assets_file.name,name=obj.read_typetree()['m_Name'],
                original_sha256=sha(obj.get_raw_data()),historical_original_sha256=old['original_sha256'],historical_receipt=old['receipt'],
                reference_bindings=list(bindings.values()),operation='Retain full current original bytes with verified declared native GUID/script reference identities'))
    for file,digest in inputs.items():
        if sha((ROOT/file).read_bytes())!=digest:raise ValueError('Animation reference input changed')
    if path.read_bytes()!=before:raise ValueError('Concurrent animation proof edit')
    proof['outputs'].extend(resolved);proof['pending']=pending
    proof['inputs']=[dict(path=p,sha256=s)for p,s in inputs.items()]
    proof['generators'].append(dict(path=Path(__file__).relative_to(ROOT).as_posix(),sha256=sha(Path(__file__).read_bytes())))
    path.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    own=[p for p in(work/'own-paths.nul').read_text().split('\0')if p]+[Path(__file__).relative_to(ROOT).as_posix()]
    (work/'own-paths.nul').write_bytes(('\0'.join(own)+'\0').encode())
    print('Bound current referenced animations:',len(resolved),'total:',len(proof['outputs']),'pending:',len(pending),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    bind(parser.parse_args().work)
