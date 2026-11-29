"""Install verified current result-grade assets and retire their old PNG catalog."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid

from conversion_provenance import verify_recorded_source
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity,work_directory

RECEIPT=ROOT/'assets/reference/dungeon-ui/current-result-grades-source-manifest.json'


def write_json(path,data):
    path.write_bytes((json.dumps(data,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())


def install(work,refresh=False):
    work=work_directory(work);folder=work/'current-dungeon-result-grades';source=OfficialSource()
    proof_path=folder/'source-manifest.json';proof=json.loads(proof_path.read_bytes());validation_path=folder/'validation-inputs.json';validation=json.loads(validation_path.read_bytes())
    result=work/'dungeon-result-grades-result.json'
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Current result-grade source differs')
    if validation['source']!=identity(proof_path) or json.loads(result.read_bytes()).get('passed') is not True:raise ValueError('Validate these exact current result grades first')
    for row in [proof['generator'],*proof['converters'],validation['generator'],validation['template'],validation['runner']]:verify_recorded_source(row)
    for row in [validation['editor'],validation['compiled_runner'],validation['wrapper'],validation['fixture'],*validation['outputs'],*validation['consumers'],*proof['runtime']]:
        if identity(ROOT/row['path'])!=row:raise ValueError('Validated current result-grade input changed: '+row['path'])
    for row in validation['runtime']:
        if identity(ROOT/row['source']['path'])!=row['source'] or identity(ROOT/row['compiled']['path'])!=row['compiled'] or row['source']['sha256']!=row['compiled']['sha256']:
            raise ValueError('Compile the actual current result-grade catalog')
    if not refresh:
        for row in proof['outputs']:
            if identity(ROOT/row['staged']['path'])!=row['staged']:raise ValueError('Staged current result grade changed')
            target=ROOT/row['path']
            if row['previous'] is None:
                if target.exists():raise ValueError('Preserve an existing result grade: '+row['path'])
            elif identity(target)!=row['previous']:raise ValueError('Preserve another session change: '+row['path'])
        for row in proof['retire']:
            if identity(ROOT/row['path'])!=row:raise ValueError('Retired result-grade input changed')
        folders=set();bases=[ROOT/'unity/Assets/Game/Resources/Dungeons',ROOT/'unity/Assets/Official/Dungeons']
        for row in proof['outputs']:
            parent=(ROOT/row['path']).parent;base,=[base for base in bases if parent.is_relative_to(base)]
            while parent!=base:
                if not Path(str(parent)+'.meta').exists():folders.add(parent)
                parent=parent.parent
        for row in proof['outputs']:
            target=ROOT/row['path'];target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/row['staged']['path']).read_bytes())
        metadata=[]
        for path in sorted(folders):
            meta=Path(str(path)+'.meta');token=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-folder:'+path.relative_to(ROOT).as_posix()).hex
            meta.write_bytes(('fileFormatVersion: 2\nguid: '+token+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode());metadata.append(identity(meta))
        installed=dict(proof,validation=identity(validation_path),validation_result=identity(result),installation_generator=identity(Path(__file__).resolve()),
                       installed_outputs=[identity(ROOT/row['path']) for row in proof['outputs']]+metadata+proof['runtime'],retired=False)
        write_json(RECEIPT,installed);print('Installed current result-grade assets. Delete the verified old PNGs and catalog before main import.',flush=True);return
    installed=json.loads(RECEIPT.read_bytes())
    if any((ROOT/row['path']).exists() for row in installed['retire']):raise ValueError('Delete the replaced result-grade files first')
    for row in installed['installed_outputs']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Installed current result grade changed: '+row['path'])
    installed.update(retired=True,installation_generator=identity(Path(__file__).resolve()),validation=identity(validation_path),validation_result=identity(result),
                     scope='Current official result-grade mapping, seven native Sprites and complete decoded textures installed at generic paths. Exact imported geometry, UV, physics shapes, sampler settings and GPU mip bytes passed; actual typed catalog selection/shared lifetime/unknown-grade behavior and UGUI render passed. The settlement consumer uses this catalog. Complete result-window migration remains separate.')
    write_json(RECEIPT,installed)
    image_path=RECEIPT.parent/'current-images-source-manifest.json';images=json.loads(image_path.read_bytes());changed={row['path']:row for row in installed['installed_outputs']}
    for row in images['outputs']:
        if row['path'] in changed:row.update(changed[row['path']])
    write_json(image_path,images)
    path=RECEIPT.parent/'daily-dungeon-result-ui-source-manifest.json';document=json.loads(path.read_bytes());document.setdefault('current_resource_replacements',{})['ResultGradeSprites']=RECEIPT.relative_to(ROOT).as_posix();write_json(path,document)
    from prepare_current_dungeon_images import refresh_consumers
    refresh_consumers();print('Finalized current result grades and consumers.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);parser.add_argument('--refresh-consumers',action='store_true')
    args=parser.parse_args();install(args.work.resolve(),args.refresh_consumers)
