"""Bind unchanged animation contents through declared script and native GUID maps."""
import argparse
import copy
import json
from pathlib import Path
import re
import subprocess
import struct

from bind_current_materials import sha,pointers,guid_owners
from bind_current_map_entity_materials import matching_hash
from current_native_apk import CurrentNativeApk
from install_current_animation_assets import package_scripts
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents
from UnityPy.classes.PPtr import PPtr
from UnityPy.helpers import TypeTreeHelper
from UnityPy.streams import EndianBinaryReader


def scene_clip(apk, old):
    """Resolve a scene-local ID only when the entire historical object is proven."""
    objects=apk.objects(old['source']['bundle'])
    matches=[o for o in objects if o.type.name=='AnimationClip'and o.read().m_Name==Path(old['path']).stem]
    if len(matches)!=1:raise ValueError('Scene animation name is absent/ambiguous')
    obj,=matches;raw=obj.get_raw_data();fields=obj.read_typetree(check_read=True)
    print('Resolve scene animation:',fields['m_Name'],'current ID:',obj.path_id,flush=True)
    delta=int(old['source']['path_id'])-obj.path_id
    expected=copy.deepcopy(fields);references=[]
    def reindex(value):
        if isinstance(value,dict):
            if set(value)=={'m_FileID','m_PathID'}and value['m_PathID']:
                if value['m_FileID']!=0:raise ValueError('Unproven scene external reference reindex')
                references.append(dict(value));value['m_PathID']+=delta
            else:
                for item in value.values():reindex(item)
        elif isinstance(value,list):
            for item in value:reindex(item)
    reindex(expected)
    restored=raw
    for file_id,path_id in sorted({(p['m_FileID'],p['m_PathID'])for p in references}):
        restored=restored.replace(struct.pack('<iq',file_id,path_id),struct.pack('<iq',file_id,path_id+delta))
    if sha(restored)!=old['original_sha256']:raise ValueError('Scene clip differs beyond local reference IDs')
    print('Scene complete raw hash matched; verify typed reference changes',flush=True)
    parsed=TypeTreeHelper.read_typetree(obj._get_typetree_node(),EndianBinaryReader(restored,endian=obj.reader.endian),
        as_dict=True,assetsfile=obj.assets_file,byte_size=len(restored),check_read=True)
    if parsed!=expected:raise ValueError('Scene reindex changed non-reference data')
    return obj,dict(kind='Complete historical raw hash reconstructed using typed scene-local reference IDs only',
        historical_path_id=str(old['source']['path_id']),current_path_id=str(obj.path_id),
        local_id_delta=delta,historical_raw_sha256=sha(restored),references=references)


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
            identity=None
            if 'scene-local'in row['reason']:
                obj,identity=scene_clip(apk,old)
            else:
                if 'source'not in row:pending.append(row);continue
                src=row['source'];objects=apk.objects(src['bundle'])
                obj=next(o for o in objects if o.type.name==old['type']and str(o.path_id)==src['path_id'])
                if sha(obj.get_raw_data())!=old['original_sha256']:pending.append(row);continue
            raw=(ROOT/row['path']).read_bytes();meta=(ROOT/(row['path']+'.meta')).read_bytes()
            if row['path']in dirty or row['path']+'.meta'in dirty:raise ValueError('Concurrent referenced animation edits')
            if not matching_hash(raw,old['output_sha256'])or not matching_hash(meta,old['meta_sha256']):raise ValueError('Existing animation changed')
            receipt_raw=(ROOT/old['receipt']).read_bytes();receipt=json.loads(receipt_raw)
            inputs[old['receipt']]=sha(receipt_raw)
            owners=guid_owners(receipt);script_rows=receipt.get('script_bindings',receipt.get('native_scripts',receipt.get('scripts',{})))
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
                            if r.get('meta_sha256')!=sha(metadata):continue
                            if not re.search(rb'^guid: '+guid.encode()+rb'\r?$',metadata,re.M):continue
                            detail=dict(kind='Explicit existing native script binding',original_type=full,declared_type=name)
                            if r.get('sha256')!=sha(current):
                                # Enabling a Behaviour uses Unity's inherited
                                # property. It does not bind any adapter field.
                                clip,=[v['AnimationClip']for v in documents(raw.decode().replace('\r\n','\n')).values()if 'AnimationClip'in v]
                                attributes={c['attribute']for field in ('m_FloatCurves','m_EditorCurves','m_PPtrCurves')for c in clip.get(field,[])if c.get('script',{}).get('guid')==guid}
                                if not attributes or not attributes<={'m_Enabled'}or not re.search(rb'\bclass\s+\w+\s*:\s*MonoBehaviour\b',current):continue
                                detail.update(kind='Declared native script GUID with Unity Behaviour enabled binding',inherited_properties=sorted(attributes),historical_script_sha256=r.get('sha256'))
                            targets.append((guid,[dict(path=file,sha256=sha(current)),dict(path=file+'.meta',sha256=sha(metadata))],detail))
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
                reference_bindings=list(bindings.values()),operation='Retain identical animation content with verified current native GUID/script reference identities'))
            if identity is not None:resolved[-1]['scene_local_identity']=identity
    for file,digest in inputs.items():
        if sha((ROOT/file).read_bytes())!=digest:raise ValueError('Animation reference input changed')
    if path.read_bytes()!=before:raise ValueError('Concurrent animation proof edit')
    proof['outputs'].extend(resolved);proof['pending']=pending
    proof['inputs']=[dict(path=p,sha256=s)for p,s in inputs.items()]
    generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(),sha256=sha(Path(__file__).read_bytes()))
    proof['generators']=[r for r in proof['generators']if r['path']!=generator['path']]+[generator]
    path.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    own=[path.relative_to(ROOT).as_posix(),Path(__file__).relative_to(ROOT).as_posix()]
    (work/'reference-refresh-own-paths.nul').write_bytes(('\0'.join(own)+'\0').encode())
    print('Bound current referenced animations:',len(resolved),'total:',len(proof['outputs']),'pending:',len(pending),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    bind(parser.parse_args().work)
