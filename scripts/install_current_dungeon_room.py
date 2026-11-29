"""Install the validated current room graph and retire its old runtime copy."""
import argparse
import json
from pathlib import Path
import uuid

from official_apk import ROOT
from official_source import OfficialSource
from conversion_provenance import verify_recorded_source
from prepare_current_battle_hud import identity, work_directory

RECEIPT = ROOT / 'assets/reference/dungeon-ui/current-room-source-manifest.json'
OLD = 'unity/Assets/Game/Resources/Dungeons/UI/884_156692/DailyDungeonBigMapRoomItem.prefab'


def install(work, finalize=False):
    work = work_directory(work); folder = work / 'current-dungeon-route'
    source = OfficialSource(); proof_path = folder / 'room-source-manifest.json'; proof = json.loads(proof_path.read_bytes())
    if proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256:
        raise ValueError('Current room official source differs')
    verify_recorded_source(proof['generator'])
    validation_path = folder / 'room-validation-inputs.json'; validation = json.loads(validation_path.read_bytes())
    if validation['source'] != identity(proof_path):
        raise ValueError('Validate this exact current room package first')
    for key in ('generator','runner','editor','preview'):
        verify_recorded_source(validation[key])
    result_path = work / 'dungeon-room-flow-result.json'
    if json.loads(result_path.read_bytes()).get('passed') is not True:
        raise ValueError('Actual current room route flow has not passed')
    for row in validation['compiled_runtime']:
        if row['source']['sha256'] != row['compiled']['sha256'] or identity(ROOT / row['compiled']['path']) != row['compiled']:
            raise ValueError('Actual compiled room consumer differs')
    for row in proof['outputs']:
        if identity(ROOT / row['staged']['path']) != row['staged']:
            raise ValueError('Validated native room payload changed')
    if not finalize:
        for row in proof['outputs']:
            target = ROOT / row['path']
            if row['previous'] is None:
                if target.exists(): raise ValueError('Preserve an existing room dependency: '+row['path'])
            elif identity(target) != row['previous']:
                raise ValueError('Preserve another session change: '+row['path'])
        retired = [identity(ROOT / (OLD+suffix)) for suffix in ('','.meta')]
        folders = set(); base = ROOT / 'unity/Assets/Official/Dungeons'
        for row in proof['outputs']:
            parent = (ROOT / row['path']).parent
            while parent.is_relative_to(base) and parent != base:
                if not Path(str(parent)+'.meta').exists(): folders.add(parent)
                parent = parent.parent
        for row in proof['outputs']:
            target = ROOT / row['path']; target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes((ROOT / row['staged']['path']).read_bytes())
        folder_outputs = []
        for target in sorted(folders):
            meta = Path(str(target)+'.meta'); token = uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-room-folder:'+target.relative_to(ROOT).as_posix()).hex
            meta.write_bytes(('fileFormatVersion: 2\nguid: '+token+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').replace('\n','\r\n').encode())
            folder_outputs.append(identity(meta))
        installed = dict(proof, installation_generator=identity(Path(__file__).resolve()), validation=identity(validation_path),
            validation_result=identity(result_path), installed_outputs=[identity(ROOT / row['path']) for row in proof['outputs']]+folder_outputs,
            retire=retired, retired=False)
        RECEIPT.write_bytes((json.dumps(installed,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
        print('Installed current native room and dependency graph. Delete both verified old runtime files, then finalize.',flush=True)
        return
    installed = json.loads(RECEIPT.read_bytes())
    for row in installed['installed_outputs']:
        if identity(ROOT / row['path']) != row: raise ValueError('Installed native room changed')
    if any((ROOT / row['path']).exists() for row in installed['retire']):
        raise ValueError('Delete the superseded runtime room files first')
    installed['retired'] = True
    installed['installation_generator'] = identity(Path(__file__).resolve())
    installed['converter_sources'] = [identity(ROOT / 'scripts' / name) for name in (
        'prepare_current_dungeon_route_resources.py','prepare_partner_card_native.py','prepare_current_partner_native.py','home_native_prefab.py')]
    installed['scope'] = 'Current native room, original dependency graph and typed offline room port installed at generic paths. Native import, exact references, room selection, close, cold save restore and selected-widget rendering passed. Other window layouts retain their separately recorded source.'
    RECEIPT.write_bytes((json.dumps(installed,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
    changed = {r['path'] for r in installed['installed_outputs']}
    images_path = ROOT / 'assets/reference/dungeon-ui/current-images-source-manifest.json'; images = json.loads(images_path.read_bytes())
    for row in images['outputs']:
        if row['path'] in changed: row['sha256'] = identity(ROOT / row['path'])['sha256']
    prefab = 'unity/Assets/Game/Resources/Dungeons/UI/DailyDungeonBigMapRoomItem.prefab'
    port = 'unity/Assets/Game/Runtime/Official/WorldUI/WorldDailyDungeonRoomItem.cs'
    images['outputs'] = [r for r in images['outputs'] if r['path'] not in (prefab,port)]+[identity(ROOT / prefab),identity(ROOT / port)]
    images_path.write_bytes((json.dumps(images,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
    grade_path = ROOT / 'assets/reference/dungeon-ui/current-grade-source-manifest.json'; grade = json.loads(grade_path.read_bytes())
    for row in grade['installed_outputs']:
        if row['path'] in changed: row['sha256'] = identity(ROOT / row['path'])['sha256']
    grade['shared_consumer_update'] = RECEIPT.relative_to(ROOT).as_posix()
    grade_path.write_bytes((json.dumps(grade,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
    consumer_path = ROOT / 'assets/reference/dungeon-ui/route-presenter-source-manifest.json'; consumer = json.loads(consumer_path.read_bytes())
    consumer['current_room_bindings'] = RECEIPT.relative_to(ROOT).as_posix()
    consumer_path.write_bytes((json.dumps(consumer,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
    from prepare_current_dungeon_images import refresh_consumers
    refresh_consumers()
    print('Finalized current native room and refreshed shared source consumers.',flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--work', required=True,type=Path)
    parser.add_argument('--finalize',action='store_true'); args=parser.parse_args()
    install(args.work.resolve(),args.finalize)
