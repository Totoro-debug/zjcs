"""Install validated current dungeon effect graphs and their generic runtime catalog."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import uuid
from official_apk import ROOT
from official_source import OfficialSource
from conversion_provenance import verify_recorded_source
from prepare_current_battle_hud import identity,work_directory
from verify_current_dungeon_effect_controllers import verify as verify_controllers

RECEIPT=ROOT/'assets/reference/dungeon-ui/current-effects-source-manifest.json'


def install(work):
    work=work_directory(work);folder=work/'current-dungeon-effects';source=OfficialSource()
    proof_path=folder/'source-manifest.json';proof=json.loads(proof_path.read_bytes())
    validation_path=folder/'validation-inputs.json';validation=json.loads(validation_path.read_bytes())
    result=work/'dungeon-effects-result.json'
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:
        raise ValueError('Use the selected current official source')
    if validation['source']!=identity(proof_path) or json.loads(result.read_bytes()).get('passed')is not True:
        raise ValueError('Validate these exact current effect graphs before installation')
    if proof['controller_compatibility']!=verify_controllers():raise ValueError('Current original controller changed')
    for row in [proof['generator'],*proof['converters'],validation['generator'],validation['editor'],validation['runner']]:
        verify_recorded_source(row)
    for row in [validation['fixture'],validation['wrapper'],validation['compiled_runner'],validation['native_canvas_context']['source'],*validation['outputs']]:
        if identity(ROOT/row['path'])!=row:raise ValueError('Validated effect input changed: '+row['path'])
    if validation['compiled_runner']['sha256']!=validation['runner']['sha256']:
        raise ValueError('Compile the exact current effect runner')
    for row in validation['runtime']:
        if identity(ROOT/row['source']['path'])!=row['source'] or identity(ROOT/row['compiled']['path'])!=row['compiled'] or row['source']['sha256']!=row['compiled']['sha256']:
            raise ValueError('Actual compiled current effect controller changed')
    for path,digest in proof['native_inputs'].items():
        if hashlib.sha256((ROOT/path).read_bytes()).hexdigest()!=digest:raise ValueError('Native effect conversion input changed: '+path)
    consumers=validation.get('consumers',[])
    required={'unity/Assets/Game/Runtime/Presentation/Home/DailyDungeonResultPlayerRowAdapter.cs',
              'unity/Assets/Game/Runtime/Presentation/Home/DailyDungeonEffectsCatalog.cs'}
    if not required.issubset({row['path']for row in consumers}):
        raise ValueError('Validate the actual settlement consumers with the generic effect catalog first')
    for row in consumers:
        if identity(ROOT/row['path'])!=row:raise ValueError('Validated effect consumer changed')
    host=ROOT/'unity/Assets/Game/Runtime/Presentation/Home/DailyDungeonResultPlayerRowAdapter.cs'
    if 'DailyDungeonEffectsCatalog.Load()'not in host.read_text(encoding='utf-8-sig')or'DailyDungeonEffectsCatalog.AudioResourcePath'not in host.read_text(encoding='utf-8-sig'):
        raise ValueError('Switch the actual settlement consumer to the generic current effect resources first')
    canonical={}
    for path in RECEIPT.parent.glob('current-*-source-manifest.json'):
        if path==RECEIPT:continue
        for row in json.loads(path.read_bytes()).get('installed_outputs',[]):
            if row['path'].endswith('.meta')and(ROOT/row['path'][:-5]).is_file():
                match=re.search(r'^guid: ([a-f0-9]{32})$',(ROOT/row['path']).read_text(),re.M)
                if match:canonical[match[1]]=row['path'][:-5]
    rows={r['path']:r for r in proof['outputs']};copies=[];shared=[]
    for row in proof['outputs']:
        if identity(ROOT/row['staged']['path'])!=row['staged']:raise ValueError('Staged current effect changed')
        if row['path'].endswith('.meta'):continue
        token,=re.findall(r'^guid: ([a-f0-9]{32})$',(ROOT/rows[row['path']+'.meta']['staged']['path']).read_text(),re.M)
        if token in canonical and canonical[token]!=row['path']:
            existing=ROOT/canonical[token]
            if existing.read_bytes()!=(ROOT/row['staged']['path']).read_bytes():raise ValueError('Shared current effect differs')
            shared.append(dict(requested=row['path'],canonical=identity(existing),meta=identity(Path(str(existing)+'.meta'))))
        else:copies.extend([row,rows[row['path']+'.meta']])
    for row in copies:
        target=ROOT/row['path']
        if row['previous']is None:
            if target.exists():raise ValueError('Preserve existing effect input: '+row['path'])
        elif identity(target)!=row['previous']:raise ValueError('Preserve another session effect change: '+row['path'])
    old_root=ROOT/'unity/Assets/Game/Resources/Dungeons/UI/884_156692/Native/Playables'
    previous_receipt=ROOT/'assets/reference/dungeon-ui/884_156692/daily-dungeon-result-playables-source-manifest.json'
    previous=json.loads(previous_receipt.read_bytes());recorded={row['path']:row for row in previous['outputs']}
    retire=[]
    old_paths=sorted(path for path in old_root.rglob('*')if path.is_file())+[Path(str(old_root)+'.meta')]
    for path in old_paths:
        if not path.is_file():continue
        if not path.resolve().is_relative_to(old_root.resolve())and path!=Path(str(old_root)+'.meta'):
            raise ValueError('Keep retirement within the replaced old effect directory')
        relative=path.relative_to(ROOT).as_posix();raw=path.read_bytes()
        if relative in recorded:
            if recorded[relative]['sha256']not in (hashlib.sha256(raw).hexdigest(),hashlib.sha256(raw.replace(b'\r\n',b'\n')).hexdigest()):
                raise ValueError('Preserve changed old effect payload: '+relative)
        else:
            if path.suffix!='.meta'or b'folderAsset: yes'not in raw:raise ValueError('Review unrecorded old effect payload: '+relative)
            committed=subprocess.run(['git','show','HEAD:'+relative],cwd=ROOT,check=True,stdout=subprocess.PIPE).stdout
            if raw.replace(b'\r\n',b'\n')!=committed.replace(b'\r\n',b'\n'):
                raise ValueError('Preserve changed old effect folder metadata: '+relative)
        retire.append(identity(path))
    folders=set()
    bases=[ROOT/'unity/Assets/Game/Resources/Dungeons',ROOT/'unity/Assets/Official/Dungeons']
    for row in copies:
        parent=(ROOT/row['path']).parent
        base,=[base for base in bases if parent.is_relative_to(base)]
        while parent!=base:
            if not Path(str(parent)+'.meta').exists():folders.add(parent)
            parent=parent.parent
    for row in copies:
        target=ROOT/row['path'];target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/row['staged']['path']).read_bytes())
    installed=[identity(ROOT/row['path'])for row in copies]
    for folder_path in sorted(folders):
        token=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-folder:'+folder_path.relative_to(ROOT).as_posix()).hex
        meta=Path(str(folder_path)+'.meta');meta.write_bytes(('fileFormatVersion: 2\nguid: '+token+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode())
        installed.append(identity(meta))
    receipt=dict(proof,installation_generator=identity(Path(__file__).resolve()),validation=identity(validation_path),validation_result=identity(result),installed_outputs=installed,shared_dependencies=shared,consumers=consumers,retire=retire,retired=False)
    RECEIPT.write_bytes((json.dumps(receipt,ensure_ascii=False,indent=2)+'\n').encode())
    print('Installed validated current effect closure at generic paths; old resource retirement remains pending.',flush=True)


def finalize(work):
    work=work_directory(work);data=json.loads(RECEIPT.read_bytes())
    for row in data['installed_outputs']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Installed effect changed: '+row['path'])
    if any((ROOT/row['path']).exists()for row in data['retire']):raise ValueError('Delete all replaced old effect payloads first')
    for row in data['consumers']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Validated actual effect consumer changed')
    known={row['path']for row in data['installed_outputs']}
    for row in data['consumers']:
        for path in (ROOT/row['path'],Path(str(ROOT/row['path'])+'.meta')):
            if path.relative_to(ROOT).as_posix()not in known:data['installed_outputs'].append(identity(path))
    data.update(retired=True,installation_generator=identity(Path(__file__).resolve()),
        scope='Current original dungeon settlement/chest/item performance graphs, complete Windows dependency closure and decoded source audio installed at generic paths. Exact original controller bodies, native serialized fields, actual graph scheduling/attachment/particle rendering with orthographic UI baking, full delayed sound triggers and PCM/gain, stop and pool release were verified. Actual settlement row uses the generic catalog; complete result-window migration remains separate.')
    RECEIPT.write_bytes((json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode())
    for name in ('884_156692/daily-dungeon-result-playables-source-manifest.json','daily-dungeon-result-ui-source-manifest.json','daily-dungeon-result-bindings-source-manifest.json'):
        path=RECEIPT.parent/name;previous=json.loads(path.read_bytes())
        previous.setdefault('current_resource_replacements',{})['SettlementEffects']=RECEIPT.relative_to(ROOT).as_posix()
        path.write_bytes((json.dumps(previous,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
    from prepare_current_dungeon_images import refresh_consumers
    refresh_consumers()
    normalized=['current-chests-source-manifest.json','current-item-award-source-manifest.json','current-item-icon-source-manifest.json',
        'current-player-row-source-manifest.json','current-reward-slot-source-manifest.json',
        '884_156692/daily-dungeon-result-playables-source-manifest.json','daily-dungeon-result-ui-source-manifest.json',
        'daily-dungeon-result-bindings-source-manifest.json','matching-panel-source-manifest.json','route-presenter-source-manifest.json']
    peer=ROOT/'assets/reference/npc-adventure-ui/884_156692/source-manifest.json'
    for path in [RECEIPT.parent/name for name in normalized]+[peer]:path.write_bytes(path.read_bytes().replace(b'\r\n',b'\n'))
    image_path=RECEIPT.parent/'current-images-source-manifest.json';images=json.loads(image_path.read_bytes())
    changed={path.relative_to(ROOT).as_posix():identity(path)for path in
        [RECEIPT.parent/'matching-panel-source-manifest.json',RECEIPT.parent/'route-presenter-source-manifest.json',peer]}
    for row in images['outputs']:
        if row['path']in changed:row.update(changed[row['path']])
    image_path.write_bytes((json.dumps(images,ensure_ascii=False,indent=2)+'\n').encode())
    print('Finalized current settlement effects and retired old payloads.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);parser.add_argument('--finalize',action='store_true')
    args=parser.parse_args();(finalize if args.finalize else install)(args.work.resolve())
