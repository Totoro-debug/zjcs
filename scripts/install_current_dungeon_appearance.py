"""Install the validated current dungeon artwork/style bindings."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from official_source import OfficialSource
from conversion_provenance import verify_recorded_source
from prepare_current_battle_hud import identity,work_directory


def install(work):
    work=work_directory(work);folder=work/'current-dungeon-route'
    proof=json.loads((folder/'appearance-source-manifest.json').read_bytes());source=OfficialSource()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Current appearance source differs')
    prepared=proof['preparation'];validation=json.loads((folder/'appearance-validation-inputs.json').read_bytes())
    if validation['configuration']!=identity(folder/'appearance-source-manifest.json'):raise ValueError('Validated appearance changed')
    for row in [proof['generator'],prepared['generator'],prepared['mapper'],validation['generator'],validation['fixture'],validation['wrapper']]:
        verify_recorded_source(row)
    for row in prepared['official_code']+[prepared['image_catalog'],prepared['output']]+validation['sources']+[r['payload']for r in prepared['image_inputs']]:
        if identity(ROOT/row['path'])!=row:raise ValueError('Current appearance input changed: '+row['path'])
    source.verify_code_files([ROOT/row['path']for row in prepared['official_code']])
    for row in prepared['components']:
        raw=(source.prepared_path/'native-conversion/component-fields-all'/row['fields']).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=row['sha256']:raise ValueError('Current appearance component changed')
    result=json.loads((work/'dungeon-appearance-result.json').read_bytes())
    if not result['passed']or'Current dungeon appearance flow passed: 45 original dungeon definitions,'not in(work/'current-dungeon-appearance.log').read_text('utf-8-sig'):
        raise ValueError('Complete actual current dungeon appearance validation')
    mapping={row['path']:row['validation']for row in validation['outputs']}
    for row in proof['outputs']:
        target=ROOT/row['path'];staged=ROOT/row['staged']['path']
        if not target.resolve().is_relative_to((ROOT/'unity/Assets').resolve()):raise ValueError('Invalid appearance target')
        if identity(target)!=row['previous']or identity(staged)!=row['staged']:raise ValueError('Preserve independently changed appearance file: '+row['path'])
        validated=ROOT/mapping[row['path']]['path']
        if identity(validated)!=mapping[row['path']]or validated.read_bytes()!=staged.read_bytes():raise ValueError('Actual appearance validation bytes differ')
    for row in proof['outputs']:shutil.copyfile(ROOT/row['staged']['path'],ROOT/row['path'])
    outputs=[identity(ROOT/row['path'])for row in proof['outputs']]
    receipt=ROOT/'assets/reference/dungeon-ui/current-appearance-source-manifest.json'
    proof['outputs']=outputs;proof['installer']=identity(Path(__file__).resolve())
    proof['validation']=dict(fixture=validation['fixture'],preparer=validation['generator'],
        scope='Actual production list/detail image assignment for every current appearance definition, with rendered new map artwork; native prefab layout migration remains separate.')
    receipt.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    image_path=ROOT/'assets/reference/dungeon-ui/current-images-source-manifest.json';images=json.loads(image_path.read_bytes())
    updates={r['path']:r for r in outputs}
    for i,row in enumerate(images['outputs']):
        if row['path']in updates:images['outputs'][i]=updates[row['path']]
    images['current_appearance_bindings']=receipt.relative_to(ROOT).as_posix()
    image_path.write_text(json.dumps(images,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Installed current dungeon artwork/styles and exact source guards without old copies.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    install(parser.parse_args().work.resolve())
