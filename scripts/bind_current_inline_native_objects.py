"""Retain existing native conversions only for identical self-contained objects."""
import argparse
import json
from pathlib import Path
import subprocess

from bind_current_map_entity_materials import matching_hash
from bind_current_materials import sha,pointers
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource


def bind(work):
    work=work.resolve()
    if not work.is_relative_to((ROOT/'output/validation').resolve()):raise ValueError('Use an isolated validation directory')
    destination=ROOT/'assets/reference/current-inline-native-objects-source-manifest.json'
    if destination.exists():raise FileExistsError(destination)
    candidates_raw=(work/'candidates.json').read_bytes();candidates=json.loads(candidates_raw)
    lookup_raw=(work/'current-used-animation-index.json').read_bytes();lookup=json.loads(lookup_raw)
    source=OfficialSource()
    if lookup['manifest']!=source.version or lookup['apk_sha256']!=source.apk_sha256 or lookup['errors']:raise ValueError('Incomplete current object lookup')
    if lookup['generator_sha256']!=sha((ROOT/'scripts/index_current_used_animations.py').read_bytes()):raise ValueError('Lookup generator changed')
    for r in lookup['inputs']:
        if sha((ROOT/r['path']).read_bytes())!=r['sha256']:raise ValueError('Object search input changed')
    dirty=set(subprocess.check_output(['git','diff','--name-only','-z','HEAD'],cwd=ROOT).decode().split('\0'))
    outputs=[];pending=[];inputs={}
    with CurrentNativeApk(source.prepared_path/'native-conversion',source.version)as apk:
        union=apk.native_union_identity;inventory=json.loads((ROOT/union['path']).read_bytes())
        expected={r['name']for r in inventory['inputs']if r.get('package')=='DefaultPackage'and r.get('format')=='UnityFS'}
        if set(lookup['scanned_bundles'])!=expected:raise ValueError('Current input lookup is incomplete')
        inputs[union['path']]=union['sha256']
        for old in candidates:
            path=old['path']
            if old['type']not in ('Mesh','Shader','TextAsset'):raise ValueError('Unsupported self-contained object type')
            receipt_raw=(ROOT/old['receipt']).read_bytes();receipt=json.loads(receipt_raw)
            resource=receipt.get('objects',receipt.get('resources',{}))[old['identity']]
            if resource['source']!=old['source']or resource.get('original_sha256',resource.get('raw_sha256',resource.get('payload_sha256')))!=old['original_sha256']:raise ValueError('Historical source selection changed')
            raw=(ROOT/path).read_bytes();meta=(ROOT/(path+'.meta')).read_bytes()
            if path in dirty or path+'.meta'in dirty:raise ValueError('Concurrent native object edit: '+path)
            if not matching_hash(raw,old['output_sha256'])or not matching_hash(meta,old['meta_sha256']):raise ValueError('Installed native object/metadata changed')
            found=lookup['found'].get(old['type']+':'+str(old['source']['path_id']),[])
            online=[r for r in found if r['bundle']not in apk.retained]
            choices=[r for r in online if r['bundle']==old['source']['bundle']]or online
            if not choices:choices=[r for r in found if r['bundle']==old['source']['bundle']]or found
            if not choices:
                pending.append(dict(path=path,reason='Recover relocated current object identity'));continue
            if len({r['original_sha256']for r in choices})!=1:
                pending.append(dict(path=path,reason='Multiple current contents require consumer reference recovery'));continue
            selected=choices[0]
            obj,=[o for o in apk.objects(selected['bundle'])if o.assets_file.name==selected['cab']and str(o.path_id)==selected['path_id']and o.type.name==old['type']]
            original_sha=sha(obj.get_raw_data())
            if original_sha!=selected['original_sha256']:raise ValueError('Located current object changed')
            current=apk.provenance(obj)
            if original_sha!=old['original_sha256']:
                pending.append(dict(path=path,source=current,reason='Current original object contents changed'));continue
            fields=obj.read_typetree(check_read=True)
            if list(pointers(fields)):
                pending.append(dict(path=path,source=current,reason='Current object has dependencies requiring separate binding'));continue
            stream=fields.get('m_StreamData',{})
            if old['type']=='Mesh'and(stream.get('size',0)or stream.get('path','')):
                pending.append(dict(path=path,source=current,reason='External mesh stream payload requires separate comparison'));continue
            outputs.append(dict(path=path,type=old['type'],sha256=sha(raw),meta_sha256=sha(meta),
                source=current,cab=obj.assets_file.name,name=fields['m_Name'],original_sha256=original_sha,
                historical_receipt=old['receipt'],historical_identity=old['identity'],
                non_null_reference_count=0,external_stream_size=0,
                operation='Retain the identical complete self-contained current original and its existing verified conversion; preserve output bytes, metadata, GUID and path'))
            inputs[old['receipt']]=sha(receipt_raw)
    for p,s in inputs.items():
        if sha((ROOT/p).read_bytes())!=s:raise ValueError('Native object binding input changed')
    for r in outputs:
        if sha((ROOT/r['path']).read_bytes())!=r['sha256']or sha((ROOT/(r['path']+'.meta')).read_bytes())!=r['meta_sha256']:raise ValueError('Concurrent native payload/metadata edit')
    if not outputs:raise ValueError('No identical self-contained current objects found')
    proof=dict(format=1,manifest=source.version,apk_manifest=source.apk_version,apk_sha256=source.apk_sha256,
        inputs=[dict(path=p,sha256=s)for p,s in inputs.items()],
        generators=[dict(path=p,sha256=sha((ROOT/p).read_bytes()))for p in ('scripts/bind_current_inline_native_objects.py','scripts/index_current_used_animations.py')],
        selection_sha256=sha(candidates_raw),locator_sha256=sha(lookup_raw),lookup_bundle_count=len(expected),
        outputs=outputs,pending=pending,
        operation='Bind only already installed, unchanged, self-contained original objects. Mesh external streams and all non-null object references are excluded. Current online counterparts take precedence over retained latest-APK copies; changed or unresolved objects keep their prior provenance.')
    destination.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    print('Identical self-contained current objects:',len(outputs),'pending:',len(pending),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    bind(parser.parse_args().work)
