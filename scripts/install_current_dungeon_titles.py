"""Install validated current titles/shared localization and remove superseded rawfiles."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from official_apk import ROOT
from official_source import OfficialSource
from conversion_provenance import verify_recorded_source
from prepare_current_battle_hud import identity,work_directory


def refresh_language_receipt(proof,receipt):
    updates={r['path']:r for r in proof['outputs']}
    retired={r['path']for r in proof['retired_language_files']}
    previous=ROOT/'assets/reference/official-map/map13-language-code-source-manifest.json';data=json.loads(previous.read_bytes())
    data['rawfiles']=json.loads((ROOT/'unity/Assets/Official/World/Map/13/Source/native-label-language.json').read_bytes())['files']
    def refresh(value):
        if isinstance(value,dict):
            if value.get('path')in updates and 'sha256'in value:value['sha256']=updates[value['path']]['sha256']
            for child in value.values():refresh(child)
        elif isinstance(value,list):
            for child in value:refresh(child)
    refresh(data);data['outputs']=[row for row in data['outputs']if row['path']not in retired]
    data['current_shared_localization']=receipt.relative_to(ROOT).as_posix()
    previous.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def install(work):
    work=work_directory(work);folder=work/'current-dungeon-titles';source=OfficialSource()
    proof=json.loads((folder/'source-manifest.json').read_bytes());validation=json.loads((folder/'validation-inputs.json').read_bytes())
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Current title source differs')
    if validation['configuration']!=identity(folder/'source-manifest.json'):raise ValueError('Validated title configuration changed')
    for row in [proof['generator'],validation['generator'],validation['fixture'],validation['wrapper']]:verify_recorded_source(row)
    for row in [proof['catalog'],proof['enum']]:
        if identity(ROOT/row['path'])!=row:raise ValueError('Current title input changed')
    source.verify_code_files([ROOT/proof['enum']['path']])
    if not json.loads((work/'dungeon-titles-result.json').read_bytes())['passed']:raise ValueError('Complete actual current title validation')
    if 'shared region/culture texts, hash vectors and long UTF8 buffer reads.'not in(work/'current-dungeon-titles-2.log').read_text('utf-8-sig'):
        raise ValueError('Complete original shared language reader validation')
    mapping={r['path']:r['validation']for r in validation['outputs']}
    for row in proof['outputs']:
        target=ROOT/row['path'];staged=ROOT/row['staged']['path']
        if not target.resolve().is_relative_to((ROOT/'unity/Assets').resolve()):raise ValueError('Invalid title/localization target')
        if identity(staged)!=row['staged']:raise ValueError('Staged title bytes changed')
        if row['previous']is None:
            if target.exists():raise ValueError('Preserve independently created localization target')
        elif identity(target)!=row['previous']:raise ValueError('Preserve independently changed title target')
        actual=ROOT/mapping[row['path']]['path']
        if identity(actual)!=mapping[row['path']]or actual.read_bytes()!=staged.read_bytes():raise ValueError('Actual title validation bytes differ')
    retired=proof['retired_language_files'];old_folder=ROOT/'unity/Assets/StreamingAssets/Map13/NativeText'
    for row in retired:
        target=ROOT/row['path']
        if not target.resolve().is_relative_to(old_folder.resolve())or identity(target)!=row:raise ValueError('Superseded language bytes changed')
    if subprocess.check_output(['git','diff','--cached','--name-only'],cwd=ROOT).strip():raise ValueError('Preserve other staged work')
    for row in proof['outputs']:
        target=ROOT/row['path'];target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/row['staged']['path'],target)
    if retired:subprocess.run(['git','rm','--',*[r['path']for r in retired]],cwd=ROOT,check=True)
    proof['outputs']=[identity(ROOT/r['path'])for r in proof['outputs']];proof['installer']=identity(Path(__file__).resolve())
    proof['validation']=dict(fixture=validation['fixture'],preparer=validation['generator'],scope='Actual result lookup and original shared binary language reads; current region/culture reference text, hash vectors and long UTF8 buffers.')
    receipt=ROOT/'assets/reference/dungeon-ui/current-titles-source-manifest.json'
    receipt.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    updates={r['path']:r for r in proof['outputs']}
    image_path=ROOT/'assets/reference/dungeon-ui/current-images-source-manifest.json';images=json.loads(image_path.read_bytes())
    for i,row in enumerate(images['outputs']):
        if row['path']in updates:images['outputs'][i]=updates[row['path']]
    images['current_title_bindings']=receipt.relative_to(ROOT).as_posix()
    image_path.write_text(json.dumps(images,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    refresh_language_receipt(proof,receipt)
    print('Installed current titles/shared localization; superseded language rawfiles removed without copies.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    parser.add_argument('--refresh-language-receipt',action='store_true');args=parser.parse_args()
    if args.refresh_language_receipt:
        receipt=ROOT/'assets/reference/dungeon-ui/current-titles-source-manifest.json';proof=json.loads(receipt.read_bytes())
        for row in proof['outputs']:
            if identity(ROOT/row['path'])!=row:raise ValueError('Preserve independently changed current title/localization outputs')
        refresh_language_receipt(proof,receipt)
        proof['metadata_refresh']=dict(generator=identity(Path(__file__).resolve()),operation='Current rawfile/evidence provenance refresh; installed runtime payloads are unchanged.')
        receipt.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    else:install(args.work.resolve())
