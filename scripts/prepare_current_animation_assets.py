"""Check current identities and stage pointer-free changes for installed animations."""
import argparse
from collections import Counter
import json
from pathlib import Path
import struct

from bind_current_map_entity_materials import matching_hash
from bind_current_materials import sha,pointers
from current_native_apk import CurrentNativeApk
from official_apk import ROOT,UnityPy
from official_source import OfficialSource
from prepare_current_partner_native import documents
from UnityPy.helpers.Tpk import get_typetree_node


def encode(value):
    return (json.dumps(value,ensure_ascii=False,indent=2,default=lambda b:dict(bytes_hex=bytes(b).hex()))+'\n').encode()


def prepare(work):
    work=work.resolve()
    if not work.is_relative_to((ROOT/'output/validation').resolve()):raise ValueError('Use an isolated validation directory')
    candidates_raw=(work/'candidates.json').read_bytes();candidates=json.loads(candidates_raw)
    lookup_raw=(work/'current-used-animation-index.json').read_bytes();lookup=json.loads(lookup_raw)
    selected=OfficialSource()
    if lookup['manifest']!=selected.version or lookup['apk_sha256']!=selected.apk_sha256 or lookup['errors']:
        raise ValueError('Current animation metadata search is incomplete')
    for row in lookup['inputs']:
        if sha((ROOT/row['path']).read_bytes())!=row['sha256']:raise ValueError('Animation lookup input changed')
    inputs={};outputs=[];pending=[];changed={};groups={}
    with CurrentNativeApk(selected.prepared_path/'native-conversion',selected.version)as apk:
        for old in candidates:
            name=old['path'];raw=(ROOT/name).read_bytes();meta=(ROOT/(name+'.meta')).read_bytes()
            if not matching_hash(raw,old['output_sha256'])or not old['meta_sha256']or not matching_hash(meta,old['meta_sha256']):
                pending.append(dict(path=name,reason='Installed animation/metadata differs from its recorded output'));continue
            receipt_raw=(ROOT/old['receipt']).read_bytes();receipt=json.loads(receipt_raw)
            resources=receipt.get('objects',receipt.get('resources',{}));r=resources[old['identity']]
            if r['source']!=old['source']or r.get('original_sha256',r.get('raw_sha256',r.get('payload_sha256')))!=old['original_sha256']:
                raise ValueError('Historical animation object changed')
            inputs[old['receipt']]=sha(receipt_raw)
            rows=lookup['found'].get(old['type']+':'+str(old['source']['path_id']),[])
            online=[r for r in rows if r['bundle']not in apk.retained]
            choices=[r for r in online if r['bundle']==old['source']['bundle']]or online
            if not choices:choices=[r for r in rows if r['bundle']==old['source']['bundle']]or rows
            if not choices:
                pending.append(dict(path=name,source=old['source'],reason='Recover current scene-local object identity'));continue
            if len({r['original_sha256']for r in choices})!=1:
                pending.append(dict(path=name,source=old['source'],reason='Multiple current contents require consumer reference recovery'));continue
            source=choices[0]
            obj=next(o for o in apk.objects(source['bundle'])if o.assets_file.name==source['cab']and str(o.path_id)==source['path_id'])
            if obj.type.name!=old['type']or sha(obj.get_raw_data())!=source['original_sha256']:
                raise ValueError('Current located animation object changed')
            fields=obj.read_typetree(check_read=True)
            if list(pointers(fields)):
                pending.append(dict(path=name,source=apk.provenance(obj),reason='Bind current non-null animation dependencies separately'));continue
            docs=documents(raw.decode().replace('\r\n','\n'));root,=[v[old['type']]for v in docs.values()if old['type']in v]
            if root['m_Name']!=fields['m_Name']:
                pending.append(dict(path=name,source=apk.provenance(obj),reason='Preserve the installed animation load-name mapping'));continue
            record=dict(path=name,previous_sha256=sha(raw),meta_sha256=sha(meta),type=old['type'],
                source=apk.provenance(obj),cab=obj.assets_file.name,name=fields['m_Name'],
                original_sha256=sha(obj.get_raw_data()),historical_original_sha256=old['original_sha256'],
                historical_receipt=old['receipt'],serialized_version=root['serializedVersion'],non_null_pointer_count=0,
                candidate_sources=[dict(bundle=r['bundle'],cab=r['cab'],path_id=r['path_id'],original_sha256=r['original_sha256'])for r in choices])
            if source['original_sha256']==old['original_sha256']:
                record['sha256']=sha(raw);record['operation']='Retain identical original pointer-free animation and unchanged installed payload/metadata'
                outputs.append(record)
            else:
                if old['type']!='AnimationClip':raise ValueError('Stage a changed controller separately')
                key=sha((source['bundle']+':'+source['cab']+':'+source['path_id']).encode())[:24]
                record['conversion_key']=key
                changed.setdefault(key,dict(object=obj,fields=fields,targets=[]))['targets'].append(record)
        staged=[]
        for key,entry in changed.items():
            obj=entry['object'];file=obj.assets_file;fields=entry['fields'];raw=obj.get_raw_data()
            length,=struct.unpack_from('<I',raw)
            if raw[4:4+length].decode()!=fields['m_Name']:raise ValueError('Unknown animation NamedObject layout')
            tag='CurrentAnimation_'+key
            prefix=struct.pack('<I',len(tag))+tag.encode();tagged=prefix+bytes((-len(prefix))%4)+raw[(4+length+3)&~3:]
            obj.set_raw_data(tagged)
            typ=obj.serialized_type;obj.type_id=0;file.objects={obj.path_id:obj};file.types=[typ];file.ref_types=[];file._enable_type_tree=True
            if typ.node is None:typ.node=get_typetree_node(typ.class_id,file.version)
            if typ.type_dependencies is None:typ.type_dependencies=()
            for i,node in enumerate(typ.node.traverse()):
                node.m_Index=i
                for name in ('m_TypeFlags','m_RefTypeHash','m_MetaFlag'):setattr(node,name,getattr(node,name)or 0)
                node.m_Version=node.m_Version or 1
            serialized=file.save();check=UnityPy.load(serialized);restored,=check.objects
            if restored.get_raw_data()!=tagged:raise ValueError('Native input serialization changed animation bytes')
            compared=restored.read_typetree(check_read=True);expected=dict(fields,m_Name=tag)
            if compared!=expected:raise ValueError('Temporary name changed original animation fields')
            target=work/'inputs'/('CAB-'+key);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(serialized)
            staged.append(dict(key=key,temporary_name=tag,name=fields['m_Name'],
                original_sha256=sha(raw),converter_payload_sha256=sha(tagged),
                input=dict(path=target.relative_to(ROOT).as_posix(),sha256=sha(serialized)),targets=entry['targets']))
        plan=dict(manifest=selected.version,apk_sha256=selected.apk_sha256,
            generator_sha256=sha(Path(__file__).read_bytes()),locator_generator_sha256=lookup['generator_sha256'],
            locator_sha256=sha(lookup_raw),selection_sha256=sha(candidates_raw),
            inputs=[dict(path=p,sha256=s)for p,s in inputs.items()]+[apk.native_union_identity],
            identical=outputs,changed=staged,pending=pending,
            operation='Verify current original object contents and complete pointer-free fields. Preserve identical existing assets; stage only changed installed clips in independent native inputs. Current online counterparts take precedence over retained latest-APK copies.')
        (work/'current-animation-plan.json').write_bytes(encode(plan))
        print('Current animation plan:',dict(identical=len(outputs),changed_assets=sum(len(r['targets'])for r in staged),changed_objects=len(staged),pending=len(pending)),flush=True)
        print('Pending reasons:',dict(Counter(r['reason']for r in pending)),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    prepare(parser.parse_args().work)
