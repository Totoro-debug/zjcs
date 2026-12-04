"""Refresh an already installed Map12 invitation or team-panel animation closure."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from bind_current_map_entity_materials import matching_hash
from bind_current_materials import sha,pointers
from current_native_apk import CurrentNativeApk
from install_current_animation_assets import package_scripts
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents
from UnityPy.classes.PPtr import PPtr


def replace(work, group='invite'):
    work=work.resolve()
    if not work.is_relative_to((ROOT/'output/validation').resolve()):raise ValueError('Use an isolated validation directory')
    selections={
        'invite': ('map12-team-invite-animation-source-manifest.json', 'current-map12-invite-animation-source-manifest.json'),
        'panel': ('map12-team-panel-prefabs-source-manifest.json', 'current-map12-team-panel-animation-source-manifest.json'),
    }
    historical_name,target_name=selections[group]
    target=ROOT/'assets/reference/official-map'/target_name
    if target.exists():raise FileExistsError(target)
    historical=ROOT/'assets/reference/official-map'/historical_name
    previous_raw=historical.read_bytes();previous=json.loads(previous_raw)
    lookup_path=work/'current-used-animation-index.json';lookup_raw=lookup_path.read_bytes();lookup=json.loads(lookup_raw)
    conversion_path=ROOT/'assets/reference/current-native-animation-assets-source-manifest.json'
    conversion_raw=conversion_path.read_bytes();conversion=json.loads(conversion_raw)
    source=OfficialSource()
    for proof in (lookup,conversion):
        if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Wrong animation input source')
    if lookup['errors']or lookup['missing']:raise ValueError('Complete current animation search required')
    if lookup['generator_sha256']!=sha((ROOT/'scripts/index_current_used_animations.py').read_bytes()):raise ValueError('Animation search generator changed')
    inputs={historical.relative_to(ROOT).as_posix():sha(previous_raw),conversion_path.relative_to(ROOT).as_posix():sha(conversion_raw)}
    for r in lookup['inputs']:
        if sha((ROOT/r['path']).read_bytes())!=r['sha256']:raise ValueError('Animation search input changed')
    installed={r['path']:r for r in previous['outputs']}
    dependencies=[r for r in previous['dependencies']if Path(r['path']).suffix.lower()in ('.anim','.controller','.overridecontroller')]
    if not dependencies:raise ValueError('No installed animation closure selected')
    dirty=set(subprocess.check_output(['git','diff','--name-only','-z','HEAD'],cwd=ROOT).decode().split('\0'))
    rows=[];objects={};plans=[]
    wanted={g.decode()for r in dependencies for g in re.findall(rb'guid: ([a-f0-9]{32})',(ROOT/r['path']).read_bytes())}
    standards=package_scripts(wanted)
    with CurrentNativeApk(source.prepared_path/'native-conversion',source.version)as apk:
        union=json.loads((ROOT/apk.native_union_identity['path']).read_bytes())
        expected={r['name']for r in union['inputs']if r.get('package')=='DefaultPackage'and r.get('format')=='UnityFS'}
        if set(lookup['scanned_bundles'])!=expected:raise ValueError('Animation search did not cover the complete current input union')
        for old in dependencies:
            path=old['path'];raw=(ROOT/path).read_bytes();meta=(ROOT/(path+'.meta')).read_bytes()
            if path in dirty or path+'.meta'in dirty:raise ValueError('Concurrent animation edits: '+path)
            if not matching_hash(raw,old['sha256'])or not matching_hash(raw,installed[path]['sha256']):raise ValueError('Installed animation changed')
            if not matching_hash(meta,installed[path+'.meta']['sha256']):raise ValueError('Installed animation metadata changed')
            guid=re.search(rb'^guid: ([a-f0-9]{32})',meta,re.M)[1].decode()
            if guid!=old['nativeGuid']:raise ValueError('Native animation GUID changed')
            kind={'.anim':'AnimationClip','.controller':'AnimatorController','.overridecontroller':'AnimatorOverrideController'}[Path(path).suffix.lower()]
            found=lookup['found'][kind+':'+str(old['original']['path_id'])]
            online=[r for r in found if r['bundle']not in apk.retained]
            choices=[r for r in online if r['bundle']==old['original']['bundle']]or online
            if not choices:choices=[r for r in found if r['bundle']==old['original']['bundle']]or found
            if len({r['original_sha256']for r in choices})!=1:raise ValueError('Ambiguous current invitation object')
            selected=choices[0]
            obj,=[o for o in apk.objects(selected['bundle'])if o.assets_file.name==selected['cab']and str(o.path_id)==selected['path_id']and o.type.name==kind]
            original_sha=sha(obj.get_raw_data())
            if original_sha!=selected['original_sha256']:raise ValueError('Located animation changed')
            fields=obj.read_typetree(check_read=True);payload=raw
            record=dict(path=path,type=kind,guid=guid,source=apk.provenance(obj),cab=obj.assets_file.name,
                name=fields['m_Name'],original_sha256=original_sha,historical_original_sha256=old['object_sha256'],
                previous_sha256=sha(raw),meta_sha256=sha(meta),reference_bindings=[])
            if original_sha!=old['object_sha256']:
                # Reuse the already migrated complete current clip, including
                # recovered real hierarchy paths; do not convert another asset.
                converted=[r for r in conversion['outputs']if r['type']==kind and r['original_sha256']==original_sha and r.get('name')==fields['m_Name']]
                if not converted or len({r['sha256']for r in converted})!=1:raise ValueError('Changed invitation animation needs its own conversion')
                evidence=converted[0];payload=(ROOT/evidence['path']).read_bytes()
                if sha(payload)!=evidence['sha256']:raise ValueError('Current converted animation changed')
                before_docs=documents(raw.decode().replace('\r\n','\n'));after_docs=documents(payload.decode().replace('\r\n','\n'))
                if set(before_docs)!=set(after_docs):raise ValueError('Animation root file IDs changed')
                before,=[v[kind]for v in before_docs.values()if kind in v]
                after,=[v[kind]for v in after_docs.values()if kind in v]
                identity=('serializedVersion','m_Name','m_Legacy')if kind=='AnimationClip'else('serializedVersion','m_Name')
                if any(before[k]!=after[k]for k in identity):raise ValueError('Animation format/load identity requires separate validation')
                record['conversion']=dict(path=evidence['path'],sha256=sha(payload),source_receipt=conversion_path.relative_to(ROOT).as_posix())
                inputs[evidence['path']]=sha(payload)
            key=(obj.assets_file.name,str(obj.path_id))
            if key in objects:raise ValueError('Duplicate installed animation object identity')
            objects[key]=(guid,record,obj)
            plans.append((path,raw,meta,payload));rows.append(record)
        for path,raw,meta,payload in plans:
            record=next(r for r in rows if r['path']==path);obj=objects[(record['cab'],record['source']['path_id'])][2]
            actual={g.decode()for g in re.findall(rb'guid: ([a-f0-9]{32})',payload)};bound=set()
            for value in pointers(obj.read_typetree(check_read=True)):
                dep=PPtr(**value,assetsfile=obj.assets_file).deref();key=(dep.assets_file.name,str(dep.path_id))
                if key in objects:
                    guid,other,_=objects[key]
                    if sha(dep.get_raw_data())!=other['original_sha256']:raise ValueError('Current animation closure mismatch')
                    detail=dict(kind='Current installed animation closure',path=other['path'])
                elif dep.type.name=='MonoScript':
                    typ=dep.read();full='.'.join(filter(None,(typ.m_Namespace,typ.m_ClassName)))
                    options=[r for g,r in standards.items()if g in actual and r['full_name']==full and r['assembly']==typ.m_AssemblyName.removesuffix('.dll')]
                    if len(options)!=1:raise ValueError('Unbound current invitation animation script')
                    sdk,=options;guid=sdk['guid'];detail=dict(kind='Current SDK script identity',full_name=full,assembly=sdk['assembly'])
                    for r in sdk['inputs']:inputs[r['path']]=r['sha256']
                else:raise ValueError('Unbound invitation animation dependency: '+dep.type.name)
                bound.add(guid);record['reference_bindings'].append(dict(guid=guid,source=apk.provenance(dep),cab=dep.assets_file.name,
                    original_sha256=sha(dep.get_raw_data()),binding=detail))
            if bound!=actual:raise ValueError('Installed GUID references differ from current native dependencies')
            record.update(sha256=sha(payload),operation='Replace existing clip from verified current native conversion'if payload!=raw else'Retain identical current object and verified GUID reference closure')
        inputs[apk.native_union_identity['path']]=apk.native_union_identity['sha256']
    for file,digest in inputs.items():
        if sha((ROOT/file).read_bytes())!=digest:raise ValueError('Animation input changed before install')
    for path,raw,meta,payload in plans:
        if (ROOT/path).read_bytes()!=raw or(ROOT/(path+'.meta')).read_bytes()!=meta:raise ValueError('Concurrent animation modification')
    proof=dict(format=1,manifest=source.version,apk_manifest=source.apk_version,apk_sha256=source.apk_sha256,mapClassId=12,
        inputs=[dict(path=p,sha256=s)for p,s in inputs.items()],
        generators=[dict(path=p,sha256=sha((ROOT/p).read_bytes()))for p in ('scripts/replace_current_map12_invite_animations.py','scripts/index_current_used_animations.py')],
        locator_sha256=sha(lookup_raw),lookup_coverage=dict(current_default_package_bundles=len(expected),selected_objects=len(rows),missing=0,errors=0),outputs=rows,
        selection=group,
        operation='Refresh only the previously installed '+group+' animation/controller closure, preserving serialized formats, paths, GUIDs and metadata. Prefer current online objects to retained APK counterparts. Other prefab resources keep their own receipts.')
    for path,raw,meta,payload in plans:
        if payload!=raw:(ROOT/path).write_bytes(payload)
    target.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    print('Current invitation animation resources:',len(rows),'changed:',sum(raw!=payload for _,raw,_,payload in plans),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--group',choices=('invite','panel'),default='invite')
    args=parser.parse_args()
    replace(args.work,args.group)
