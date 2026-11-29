"""Install validated current leaf prefabs and refresh their shared view fields."""
import argparse
import json
from pathlib import Path
import uuid
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity,work_directory
from conversion_provenance import verify_recorded_source

RECEIPT=ROOT/'assets/reference/dungeon-ui/current-fragments-source-manifest.json'


def install(work,refresh=False):
    work=work_directory(work);folder=work/'current-dungeon-fragments';source=OfficialSource()
    proof_path=folder/'source-manifest.json';proof=json.loads(proof_path.read_bytes())
    validation_path=folder/'validation-inputs.json';validation=json.loads(validation_path.read_bytes())
    binding_path=folder/'bindings-source-manifest.json';bindings=json.loads(binding_path.read_bytes())
    result=work/'dungeon-fragments-result.json'
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Current fragment source differs')
    if validation['source']!=identity(proof_path) or validation['bindings']!=identity(binding_path):raise ValueError('Validate these exact native fragments first')
    if json.loads(result.read_bytes()).get('passed') is not True:raise ValueError('Current fragment runtime flow has not passed')
    for row in (proof['generator'],bindings['generator'],bindings['mapper'],validation['generator'],validation['editor'],validation['runner']):verify_recorded_source(row)
    for row in validation['outputs']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Compiled native fragment changed: '+row['path'])
    if not refresh:
        selected=proof['outputs']+[bindings['output']]
        for row in selected:
            target=ROOT/row['path']
            if identity(ROOT/row['staged']['path'])!=row['staged']:raise ValueError('Current staged fragment changed')
            if row['previous'] is None:
                if target.exists():raise ValueError('Preserve existing fragment dependency: '+row['path'])
            elif identity(target)!=row['previous']:raise ValueError('Preserve another session change: '+row['path'])
        retire=[identity(ROOT/('unity/Assets/Game/Resources/Dungeons/UI/884_156692/'+p['name']+'.prefab'+suffix)) for p in proof['prefabs'] for suffix in ('','.meta')]
        folders=set();base=ROOT/'unity/Assets/Official/Dungeons'
        for row in selected:
            parent=(ROOT/row['path']).parent
            while parent.is_relative_to(base) and parent!=base:
                if not Path(str(parent)+'.meta').is_file():folders.add(parent)
                parent=parent.parent
        for row in selected:
            target=ROOT/row['path'];target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/row['staged']['path']).read_bytes())
        metadata=[]
        for target in sorted(folders):
            meta=Path(str(target)+'.meta');token=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-folder:'+target.relative_to(ROOT).as_posix()).hex
            meta.write_bytes(('fileFormatVersion: 2\nguid: '+token+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode());metadata.append(identity(meta))
        installed=dict(proof,bindings=bindings,validation=identity(validation_path),validation_result=identity(result),
            installation_generator=identity(Path(__file__).resolve()),installed_outputs=[identity(ROOT/r['path']) for r in selected]+metadata,retire=retire,retired=False)
        RECEIPT.write_bytes((json.dumps(installed,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
        print('Installed five current native fragments and ordinary-room view fields. Retirement remains pending.',flush=True)
        return
    installed=json.loads(RECEIPT.read_bytes())
    for row in installed['installed_outputs']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Installed current native fragment changed')
    installed['retired']=not any((ROOT/r['path']).exists() for r in installed['retire'])
    installed['installation_generator']=identity(Path(__file__).resolve())
    installed['scope']='Five current native leaf prefabs and ordinary-room view fields installed at generic paths. Complete hierarchy/scripts, actual room selection and empty reset, current language/font and render verification passed. The transition renderer preserves its original unassigned sprite; transition playback is outside this leaf-asset verification.'
    RECEIPT.write_bytes((json.dumps(installed,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
    changed={r['path'] for r in installed['installed_outputs']}
    image_path=RECEIPT.parent/'current-images-source-manifest.json';images=json.loads(image_path.read_bytes());existing={r['path'] for r in images['outputs']}
    for row in images['outputs']:
        if row['path'] in changed:row.update(identity(ROOT/row['path']))
    for path in sorted(changed-existing):
        if path.endswith('.prefab'):images['outputs'].append(identity(ROOT/path))
    image_path.write_bytes((json.dumps(images,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
    for name in ('current-grade-source-manifest.json','current-room-source-manifest.json','current-window-source-manifest.json'):
        path=RECEIPT.parent/name;document=json.loads(path.read_bytes())
        for row in document['installed_outputs']:
            if row['path'] in changed:row.update(identity(ROOT/row['path']))
        document['shared_consumer_update']=RECEIPT.relative_to(ROOT).as_posix()
        path.write_bytes((json.dumps(document,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
    from prepare_current_dungeon_images import refresh_consumers
    refresh_consumers()
    print('Refreshed current native fragment consumers; retired:',installed['retired'],flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    parser.add_argument('--refresh-consumers',action='store_true');args=parser.parse_args();install(args.work.resolve(),args.refresh_consumers)
