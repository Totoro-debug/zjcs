"""Install the staged current clips and bind identical native animation assets."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import zlib

from bind_current_map_entity_materials import matching_hash
from bind_current_materials import sha,pointers
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents
from UnityPy.classes.PPtr import PPtr


def package_scripts(wanted):
    found={}
    for root in (ROOT/'unity/Library/PackageCache',ROOT/'unity/Packages'):
        for meta in root.rglob('*.cs.meta'):
            match=re.search(rb'^guid: ([a-f0-9]{32})',meta.read_bytes(),re.M)
            if not match or match[1].decode()not in wanted:continue
            guid=match[1].decode();source=Path(str(meta)[:-5]);text=source.read_text(encoding='utf-8-sig')
            namespace=re.search(r'\bnamespace\s+([\w.]+)\s*[;{]',text)
            if not namespace or not re.search(r'\bclass\s+'+re.escape(source.stem)+r'\b',text):continue
            assemblies=[]
            for parent in source.parents:
                assemblies=list(parent.glob('*.asmdef'))
                if assemblies:break
                if parent==root:break
            if len(assemblies)!=1:continue
            assembly=assemblies[0];record=dict(full_name=namespace[1]+'.'+source.stem,
                assembly=json.loads(assembly.read_bytes())['name'],guid=guid,
                inputs=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p.read_bytes()))for p in (source,meta,assembly)])
            if guid in found and found[guid]!=record:raise ValueError('Ambiguous installed package script GUID')
            found[guid]=record
    return found


def install(work):
    work=work.resolve()
    if not work.is_relative_to((ROOT/'output/validation').resolve()):raise ValueError('Use an isolated validation directory')
    destination=ROOT/'assets/reference/current-native-animation-assets-source-manifest.json'
    if destination.exists():raise FileExistsError(destination)
    plan_raw=(work/'current-animation-plan.json').read_bytes();plan=json.loads(plan_raw)
    source=OfficialSource()
    if plan['manifest']!=source.version or plan['apk_sha256']!=source.apk_sha256:raise ValueError('Wrong current animation stage')
    if sha((ROOT/'scripts/prepare_current_animation_assets.py').read_bytes())!=plan['generator_sha256']:raise ValueError('Animation stage generator changed')
    inputs={r['path']:r['sha256']for r in plan['inputs']}
    candidates={r['path']:r for r in json.loads((work/'candidates.json').read_bytes())}
    dirty=set(subprocess.check_output(['git','diff','--name-only','-z','HEAD'],cwd=ROOT).decode().split('\0'))
    outputs=list(plan['identical']);pending=[];reference_sources=[];package_inputs={}
    wanted_guids=set()
    for row in plan['pending']:
        if 'non-null' in row['reason']and row['path'].endswith('.anim'):
            wanted_guids.update(re.findall(r'guid: ([a-f0-9]{32})',(ROOT/row['path']).read_text(encoding='utf8')))
    scripts=package_scripts(wanted_guids)
    with CurrentNativeApk(source.prepared_path/'native-conversion',source.version)as apk:
        for row in plan['pending']:
            if 'non-null'not in row['reason']or not row['path'].endswith('.anim'):
                pending.append(row);continue
            old=candidates[row['path']];src=row['source']
            obj=next(o for o in apk.objects(src['bundle'])if str(o.path_id)==src['path_id']and o.type.name=='AnimationClip')
            if sha(obj.get_raw_data())!=old['original_sha256']:
                pending.append(row);continue
            fields=obj.read_typetree(check_read=True);required={};references=[];supported=True
            for value in pointers(fields):
                linked=PPtr(**value,assetsfile=obj.assets_file).deref()
                if linked.type.name!='MonoScript':supported=False;break
                typ=linked.read();fullname='.'.join(filter(None,(typ.m_Namespace,typ.m_ClassName)))
                if typ.m_Namespace not in ('UnityEngine.UI','TMPro'):supported=False;break
                options=[r for r in scripts.values()if r['full_name']==fullname and r['assembly']==typ.m_AssemblyName.removesuffix('.dll')]
                if len(options)!=1:supported=False;break
                target,=options;required[target['guid']]=target
                references.append(dict(source=apk.provenance(linked),cab=linked.assets_file.name,
                    original_sha256=sha(linked.get_raw_data()),full_name=fullname,installed_script=target))
            if not supported:
                pending.append(row);continue
            raw=(ROOT/row['path']).read_bytes();meta=(ROOT/(row['path']+'.meta')).read_bytes()
            native_refs=set(re.findall(r'guid: ([a-f0-9]{32})',raw.decode()))
            if native_refs!=set(required):pending.append(row);continue
            if not matching_hash(raw,old['output_sha256'])or not matching_hash(meta,old['meta_sha256']):raise ValueError('Identical animation changed')
            record=dict(path=row['path'],previous_sha256=sha(raw),sha256=sha(raw),meta_sha256=sha(meta),type='AnimationClip',
                source=apk.provenance(obj),cab=obj.assets_file.name,name=fields['m_Name'],original_sha256=sha(obj.get_raw_data()),
                historical_original_sha256=old['original_sha256'],historical_receipt=old['receipt'],
                reference_bindings=references,operation='Retain identical full animation bytes and verified current SDK script type/GUID bindings')
            outputs.append(record)
            for target in required.values():
                for item in target['inputs']:package_inputs[item['path']]=item['sha256']
    plans=[];path_recovery=json.loads((work/'current-animation-path-recovery.json').read_bytes())
    if path_recovery['manifest']!=source.version or path_recovery['apk_sha256']!=source.apk_sha256:raise ValueError('Wrong current path recovery')
    for item in path_recovery['inputs']:inputs[item['path']]=item['sha256']
    for changed in plan['changed']:
        matches=list((work/'export/ExportedProject/Assets').rglob(changed['temporary_name']+'.anim'))
        if len(matches)!=1:raise ValueError('Independent native clip export is absent/ambiguous')
        exported=matches[0].read_bytes();text=exported.decode('utf8').replace('\r\n','\n')
        text,count=re.subn(r'(?m)^  m_Name: '+re.escape(changed['temporary_name'])+'$',lambda m:'  m_Name: '+changed['name'],text)
        if count!=1:raise ValueError('Native clip name was not preserved')
        recovered=[r for r in path_recovery['recovered']if r['clip_sha256']==changed['original_sha256']]
        for item in recovered:
            fallback=re.findall(r'(?m)^(\s*path: )(path_0x'+format(item['crc32'],'08X')+r'_\w+)\s*$',text)
            if not fallback:raise ValueError('Expected compiled path fallback was not found')
            for _,name in fallback:
                if zlib.crc32(name.encode())!=item['crc32']:raise ValueError('Native converter changed compiled path CRC')
                text=text.replace(name,item['path'])
        if re.search(r'\b(?:missed_0x|path_0x)',text)or re.search(r'guid: [a-f0-9]{32}',text):raise ValueError('Unresolved native animation binding')
        parsed=documents(text);root,=[v['AnimationClip']for v in parsed.values()if 'AnimationClip'in v]
        if set(parsed)!={7400000}or root['m_Name']!=changed['name']:raise ValueError('Native clip root identity changed')
        for target in changed['targets']:
            if root['serializedVersion']!=target['serialized_version']:raise ValueError('Animation format changed; validation required')
            before=(ROOT/target['path']).read_bytes();meta=(ROOT/(target['path']+'.meta')).read_bytes()
            if sha(before)!=target['previous_sha256']or sha(meta)!=target['meta_sha256']:raise ValueError('Installed animation changed before replacement')
            payload=text.encode()
            if b'\r\n'in before:payload=payload.replace(b'\n',b'\r\n')
            record=dict(target,sha256=sha(payload),operation='Replace existing version-7 clip by complete current independent native export',
                path_bindings=recovered,native_export_sha256=sha(exported))
            outputs.append(record);plans.append((target['path'],before,meta,payload))
    for record in outputs:
        if record['path']in dirty or record['path']+'.meta'in dirty:raise ValueError('Concurrent animation edit: '+record['path'])
        expected=record.get('previous_sha256',record['sha256'])
        if sha((ROOT/record['path']).read_bytes())!=expected or sha((ROOT/(record['path']+'.meta')).read_bytes())!=record['meta_sha256']:
            raise ValueError('Animation changed while preparing installation')
    for name,digest in {**inputs,**package_inputs}.items():
        if sha((ROOT/name).read_bytes())!=digest:raise ValueError('Animation source input changed: '+name)
    for name,before,meta,payload in plans:(ROOT/name).write_bytes(payload)
    proof=dict(format=1,manifest=source.version,apk_manifest=source.apk_version,apk_sha256=source.apk_sha256,
        inputs=[dict(path=p,sha256=s)for p,s in {**inputs,**package_inputs}.items()],
        generators=[dict(path=p,sha256=sha((ROOT/p).read_bytes()))for p in
            ('scripts/index_current_used_animations.py','scripts/prepare_current_animation_assets.py',
             'scripts/recover_current_animation_paths.py','scripts/install_current_animation_assets.py')],
        selection_sha256=plan['selection_sha256'],locator_sha256=plan['locator_sha256'],
        native_conversion=dict(tool='AssetRipper 1.3.14',tool_sha256=sha((ROOT/'.tools/assetripper-1.3.14/AssetRipper.GUI.Free.exe').read_bytes()),
            original_objects=[dict(key=r['key'],original_sha256=r['original_sha256'],converter_payload_sha256=r['converter_payload_sha256'])for r in plan['changed']],
            path_recovery_generator_sha256=path_recovery['generator_sha256'],completed=True),
        outputs=outputs,pending=pending,
        operation='Existing native animation assets only. Preserve GUIDs, local paths, clip names and serialized versions. Retain exact current contents with verified references; replace changed clips from independent complete exports and real current animator-owned path CRCs. Other assets, scripts and controller dependencies retain separate source provenance.')
    destination.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    own=[p[0]for p in plans]+[destination.relative_to(ROOT).as_posix()]+[r['path']for r in proof['generators']]
    (work/'own-paths.nul').write_bytes(('\0'.join(own)+'\0').encode())
    print('Current installed animations:',len(outputs),'changed:',len(plans),'pending:',len(pending),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    install(parser.parse_args().work)
