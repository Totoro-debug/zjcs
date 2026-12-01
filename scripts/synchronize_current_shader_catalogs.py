"""Stage shader hash updates in the existing catalogs used by a shader plan."""
import argparse
import json
from pathlib import Path
import subprocess

from bind_current_materials import sha
from official_apk import ROOT
from replace_current_shader_supplements import encode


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
        payload=encode(data)
        if b'\r\n'in previous:payload=payload.replace(b'\n',b'\r\n')
        target=work/'staged'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(payload)
        proof['outputs'].append(dict(path=name,type='TextAsset',previous_sha256=sha(previous),
            sha256=sha(payload),meta_sha256=sha((ROOT/(name+'.meta')).read_bytes()),
            operation='Update only the existing shader content-hash fields; retain catalog structure, legacy loading identities and unrelated module provenance'))
    proof['catalog_updates']=changes
    proof['generators'].append(dict(path=Path(__file__).relative_to(ROOT).as_posix(),sha256=sha(Path(__file__).read_bytes())))
    plan_path.write_bytes(encode(proof))
    print('Staged shader catalogs:',len(catalogs),'shader hash fields:',len(changes),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    stage(parser.parse_args().work)
