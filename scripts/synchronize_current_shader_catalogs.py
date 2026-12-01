"""Stage shader hash updates in the existing catalogs used by a shader plan."""
import argparse
import json
from pathlib import Path
import subprocess

from bind_current_materials import sha
from official_apk import ROOT
from replace_current_shader_supplements import encode


def catalog_bytes(previous,data,changes):
    payload=previous
    for change in changes:
        old=change['previous_sha256'].encode();new=change['sha256'].encode()
        if payload.count(old)!=1:raise ValueError('Shader hash must identify one catalog field')
        payload=payload.replace(old,new,1)
    if json.loads(payload)!=data:raise ValueError('Catalog contains changes beyond the selected shader hash fields')
    return payload


def stage(work):
    work=work.resolve()
    if not work.is_relative_to((ROOT/'output/validation').resolve()):
        raise ValueError('Use an isolated validation directory')
    plan_path=work/'plan.json';proof=json.loads(plan_path.read_bytes())
    if proof.get('catalog_updates'):raise ValueError('Catalogs already staged')
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    catalogs={};changes=[]
    for output in proof['outputs']:
        binding=output.get('catalog_binding',{})
        if binding.get('kind') not in ('hud','gray'):continue
        name=binding['path']
        if name not in catalogs:
            raw=(ROOT/name).read_bytes()
            if sha(raw)!=binding['sha256']or name in dirty:raise ValueError('Concurrent catalog change: '+name)
            catalogs[name]=(raw,json.loads(raw))
        raw,data=catalogs[name];row=data
        for key in binding['record_keys']:row=row[key]
        field='sha256'if binding['kind']=='hud'else'shaderSha256'
        if row[field]!=output['previous_sha256']:raise ValueError('Catalog does not identify the existing installed shader')
        changes.append(dict(path=name,record_keys=binding['record_keys'],field=field,
            shader=output['path'],previous_sha256=row[field],sha256=output['sha256']))
        row[field]=output['sha256']
        if binding['kind']=='gray':
            duplicate='unity/Assets/Game/Resources/Map14/UI/HandIn/catalog.json'
            duplicate_raw=(ROOT/duplicate).read_bytes()
            if duplicate_raw!=raw or duplicate in dirty:raise ValueError('Hand-in runtime catalog differs from its source catalog')
            catalogs[duplicate]=(duplicate_raw,data)
    for name,(previous,data)in catalogs.items():
        related=[r for r in changes if catalogs[r['path']][1]is data]
        payload=catalog_bytes(previous,data,related)
        target=work/'staged'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(payload)
        proof['outputs'].append(dict(path=name,type='TextAsset',previous_sha256=sha(previous),
            sha256=sha(payload),meta_sha256=sha((ROOT/(name+'.meta')).read_bytes()),
            operation='Update only the existing shader content-hash fields; retain catalog structure, legacy loading identities and unrelated module provenance'))
    proof['catalog_updates']=changes
    proof['generators'].append(dict(path=Path(__file__).relative_to(ROOT).as_posix(),sha256=sha(Path(__file__).read_bytes())))
    plan_path.write_bytes(encode(proof))
    print('Staged shader catalogs:',len(catalogs),'shader hash fields:',len(changes),flush=True)


def preserve_installed_format(receipt,baseline_ref):
    receipt=receipt.resolve()
    if receipt.parent!=(ROOT/'assets/reference').resolve():raise ValueError('Use an installed source receipt')
    receipt_raw=receipt.read_bytes();proof=json.loads(receipt_raw)
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    changes=proof['catalog_updates'];prepared=[]
    for row in proof['outputs']:
        if row['type']!='TextAsset':continue
        name=row['path'];path=ROOT/name;raw=path.read_bytes()
        if name in dirty or sha(raw)!=row['sha256']:raise ValueError('Concurrent installed catalog change')
        original=subprocess.check_output(['git','show',baseline_ref+':'+name],cwd=ROOT)
        if sha(original)!=row['previous_sha256']:raise ValueError('Catalog baseline does not match the recorded prior bytes')
        related=[r for r in changes if r['path']==name]
        if not related:
            related=[r for r in changes if r['field']=='shaderSha256']
        payload=catalog_bytes(original,json.loads(raw),related)
        row.setdefault('intermediate_outputs',[]).append(dict(sha256=row['sha256']))
        row['sha256']=sha(payload);prepared.append((path,payload))
    proof['catalog_serialization']=dict(generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(),
        sha256=sha(Path(__file__).read_bytes())),previous_receipt_sha256=sha(receipt_raw),baseline_ref=baseline_ref,
        operation='Preserve the exact original JSON formatting and replace only the selected shader hash strings; parsed catalog content equals the installed shader update')
    for path,payload in prepared:path.write_bytes(payload)
    receipt.write_bytes(encode(proof))
    print('Preserved existing catalog byte layout:',len(prepared),flush=True)


def refresh_installed_hud():
    from official_source import OfficialSource
    source=OfficialSource()
    receipt_path='assets/reference/current-existing-shaders-coverage-source-manifest.json'
    receipt_raw=(ROOT/receipt_path).read_bytes();coverage=json.loads(receipt_raw)
    if coverage['manifest']!=source.version or coverage['apk_sha256']!=source.apk_sha256:raise ValueError('Current shader coverage source differs')
    by_path={r['path']:r for r in coverage['outputs']}
    path='unity/Assets/Official/Combat/HudMaterials/Resources/Combat/battle-hud-materials.json'
    destination=ROOT/'assets/reference/current-hud-shader-hashes-source-manifest.json'
    if destination.exists():raise FileExistsError(destination)
    raw=(ROOT/path).read_bytes();data=json.loads(raw);changes=[];inputs=[dict(path=receipt_path,sha256=sha(receipt_raw))]
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    if path in dirty:raise ValueError('Concurrent HUD catalog change')
    for i,row in enumerate(data['shaders']):
        name='unity/'+row['path'];current=by_path[name]
        if sha((ROOT/name).read_bytes())!=current['sha256']or sha((ROOT/(name+'.meta')).read_bytes())!=current['meta_sha256']:raise ValueError('Installed HUD shader differs from current coverage')
        if row['sha256']==current['sha256']:continue
        upstream_path=current['source_receipt'];upstream_raw=(ROOT/upstream_path).read_bytes();upstream=json.loads(upstream_raw)
        expected,=[r for r in coverage['inputs']if r['path']==upstream_path]
        bound,=[r for r in upstream['outputs']if r['path']==name]
        if sha(upstream_raw)!=expected['sha256']or bound['previous_sha256']!=row['sha256']or bound['sha256']!=current['sha256']:raise ValueError('Stale HUD hash does not match its recorded shader replacement')
        changes.append(dict(path=path,record_keys=['shaders',i],field='sha256',shader=name,previous_sha256=row['sha256'],sha256=current['sha256']))
        inputs.append(dict(path=upstream_path,sha256=sha(upstream_raw)));row['sha256']=current['sha256']
    if not changes:raise ValueError('All existing HUD shader hashes are already current')
    payload=catalog_bytes(raw,data,changes)
    if (ROOT/path).read_bytes()!=raw:raise ValueError('Concurrent HUD catalog change')
    (ROOT/path).write_bytes(payload)
    destination.write_bytes(encode(dict(format=1,manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(),sha256=sha(Path(__file__).read_bytes())),
        outputs=[dict(path=path,type='TextAsset',previous_sha256=sha(raw),sha256=sha(payload),meta_sha256=sha((ROOT/(path+'.meta')).read_bytes()))],
        shader_hash_updates=changes,operation='Synchronize stale active HUD shader hashes through the exact recorded current replacements. Preserve original JSON formatting and all unrelated fields; retain the broader module historical source identity.')))
    print('Synchronized active HUD shader hashes:',len(changes),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path)
    parser.add_argument('--preserve-installed-format',type=Path);parser.add_argument('--baseline-ref')
    parser.add_argument('--refresh-installed-hud',action='store_true')
    args=parser.parse_args()
    if args.refresh_installed_hud:refresh_installed_hud()
    elif args.preserve_installed_format:preserve_installed_format(args.preserve_installed_format,args.baseline_ref)
    elif args.work:stage(args.work)
    else:parser.error('Select a shader plan or an installed catalog receipt')
