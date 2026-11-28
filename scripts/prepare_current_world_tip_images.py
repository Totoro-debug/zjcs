"""Migrate the two world-tip Sprite aliases to verified current native images."""
import argparse
import copy
import json
from pathlib import Path
import re
import subprocess

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity, work_directory
from prepare_current_hud_images import guid, sha, write_receipt


HUD = ROOT/'assets/reference/battle-hud/current-images-source-manifest.json'
WORLD = ROOT/'assets/reference/battle-hud/world-tips-source-manifest.json'
RECEIPT = ROOT/'assets/reference/battle-hud/current-world-tip-images-source-manifest.json'
CONFIG = ROOT/'unity/Assets/Game/Resources/Combat/world-tips.json'
EDITOR = ROOT/'unity/Assets/Game/Editor/Combat/OfficialBattleWorldTipsAssetTools.cs'
STATUS = ROOT/'assets/reference/battle-hud/status-item-source-manifest.json'
DEST = ROOT/'unity/Assets/Official/Combat/ElementFeedback/Resources/Combat/ElementFeedback'


def stage(work):
    work=work_directory(work)
    source=OfficialSource();hud=json.loads(HUD.read_bytes());world=json.loads(WORLD.read_bytes())
    config=json.loads(CONFIG.read_bytes());outputs={};sprites=[];bindings=[];removals=[];inputs=[]
    if hud['manifest']!=source.version or hud['apk_sha256']!=source.apk_sha256:
        raise ValueError('Verify the current native HUD images first')
    for entry in config['spriteAssets']:
        name=Path(entry['sourcePath']).name
        binding,=[row for row in hud['bindings'] if row['file']==name]
        current,=[copy.deepcopy(row) for row in hud['sprites'] if row['identity']==binding['original']]
        if entry['key']!='Sprite_'+binding['original_sha256'][:16]:
            raise ValueError('The world-tip alias no longer identifies this exact original Sprite')
        original=ROOT/current['path'];target=DEST/(entry['key']+'.asset')
        if sha(original.read_bytes())!=current['sha256']:
            raise ValueError('Current native Sprite differs from its receipt')
        raw=re.sub(rb'(?m)^  m_Name: [^\r\n]+',b'  m_Name: '+entry['key'].encode(),original.read_bytes(),count=1)
        outputs[target]=raw
        current.update(path=target.relative_to(ROOT).as_posix(),guid=guid(target),sha256=sha(raw))
        current['expected'].update(path=target.relative_to(ROOT/'unity').as_posix(),guid=current['guid'],name=entry['key'])
        sprites.append(current)
        inputs.extend([identity(original),identity(Path(str(original)+'.meta'))])
        bindings.append(dict(key=entry['key'],source=binding,previous_alias=identity(target)))
        old=ROOT/entry['sourcePath']
        if old.parent.resolve()!=(ROOT/'unity/Assets/Official/Combat/HUD/Sprites').resolve():
            raise ValueError('The old world-tip image is outside the obsolete HUD image directory')
        removals.extend([identity(old),identity(Path(str(old)+'.meta'))])
        entry['sourcePath']=original.relative_to(ROOT).as_posix()
        entry['sourceSha256']=sha(original.read_bytes())
    if len(sprites)!=2 or len({s['path'] for s in sprites})!=2:
        raise ValueError('Review the world-tip image scope')
    outputs[CONFIG]=(json.dumps(config,ensure_ascii=True,indent=2)+'\n').replace('\n','\r\n').encode('utf-8')
    for sprite in sprites:
        meta=Path(str(ROOT/sprite['path'])+'.meta');outputs[meta]=meta.read_bytes()
    planned=[]
    for path,raw in outputs.items():
        staged=work/'staged'/path.relative_to(ROOT);staged.parent.mkdir(parents=True,exist_ok=True);staged.write_bytes(raw)
        planned.append(dict(path=path.relative_to(ROOT).as_posix(),staged=staged.relative_to(ROOT).as_posix(),sha256=sha(raw),previous_sha256=sha(path.read_bytes())))
    textures=[copy.deepcopy(t) for t in hud['textures'] if t['identity'] in {s['texture'] for s in sprites}]
    for texture in textures:
        inputs.extend([identity(ROOT/texture['path']),identity(Path(str(ROOT/texture['path'])+'.meta'))])
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,generator=identity(Path(__file__).resolve()),
        previous_hud_receipt=identity(HUD),previous_world_receipt=identity(WORLD),previous_status_receipt=identity(STATUS),
        inputs=inputs,outputs=planned,sprites=sprites,textures=textures,bindings=[],world_tip_aliases=bindings,removals=removals,
        runtime=[identity(EDITOR)]+[identity(ROOT/'unity/Assets/Game/Runtime/Presentation/Combat'/(name+'.cs')) for name in ('OfficialBattleWorldTips','OfficialBattleSceneView')],
        scope='Only the two native world-tip image aliases are migrated. Remaining historical world-tip rules and prefab data retain their actual source.',
        adaptations=['Keep existing resource keys, Sprite asset GUIDs and alias names; reuse complete current native geometry and atlas bindings.'])
    (work/'current-world-tip-images-source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Staged two complete current world-tip Sprite aliases and shared native atlas dependencies.',flush=True)
    return proof


def verify():
    from conversion_provenance import verify_recorded_source
    proof=json.loads(RECEIPT.read_bytes());source=OfficialSource()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:
        raise ValueError('Current world-tip image source differs')
    verify_recorded_source(proof['generator'])
    for row in [*proof['inputs'],*proof['outputs'],*proof['runtime'],*proof['consumer_receipts'],proof['current_hud_receipt']]:
        if sha((ROOT/row['path']).read_bytes())!=row['sha256']:
            raise ValueError('Current world-tip image or input changed: '+row['path'])
    for row in proof['removals']:
        if (ROOT/row['path']).exists():raise ValueError('An obsolete world-tip image remains')
    print('Verified two complete current world-tip Sprite aliases; old cropped images removed without backups.',flush=True)


def activate(work):
    work=work_directory(work);proof=json.loads((work/'current-world-tip-images-source-manifest.json').read_bytes())
    result=json.loads((work/'round-ui-result.json').read_bytes())
    if not result.get('passed'):raise ValueError('Complete the real native world-tip image flow first')
    for kind in (10,11):
        if not (work/('current-'+str(kind)+'-world-tip-images.png')).is_file():raise ValueError('Render both actual world-tip image flows')
    for row in [proof['generator'],proof['previous_hud_receipt'],proof['previous_world_receipt'],proof['previous_status_receipt'],*proof['inputs'],*proof['runtime']]:
        if identity(ROOT/row['path'])!=row:raise ValueError('Current world-tip image input changed: '+row['path'])
    project=work/'movement-effects-unity'
    for row in proof['outputs']:
        path=ROOT/row['path']
        if path.is_symlink() or sha(path.read_bytes())!=row['previous_sha256']:raise ValueError('Previous world-tip resource changed: '+row['path'])
        for staged in (ROOT/row['staged'],project/Path(row['path']).relative_to('unity')):
            if sha(staged.read_bytes())!=row['sha256']:raise ValueError('Validate the exact installed world-tip payload: '+row['path'])
    hud=json.loads(HUD.read_bytes());world=json.loads(WORLD.read_bytes());status=json.loads(STATUS.read_bytes())
    old_consumers={r['previous_alias']['path']:r['previous_alias']['sha256'] for r in proof['world_tip_aliases']}
    if {r['consumer']['path']:r['consumer']['sha256'] for r in hud['retained_legacy_consumers']}!=old_consumers:
        raise ValueError('Review the remaining old HUD image consumers')
    patterns=work/'old-world-tip-image-guids.txt'
    patterns.write_text('\n'.join(guid(ROOT/r['path']) for r in proof['removals'] if r['path'].endswith('.png'))+'\n',encoding='utf-8')
    scan=subprocess.run(['rg','-l','-F','-f',str(patterns),'unity/Assets','-g','*.prefab','-g','*.asset','-g','*.mat','-g','*.anim','-g','*.controller','-g','*.cs','-g','*.json'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
    if scan.returncode!=0 or {Path(p).as_posix() for p in scan.stdout.splitlines()}!=set(old_consumers):
        raise ValueError('Rebind all old world-tip image consumers first: '+scan.stdout)
    for row in proof['removals']:
        path=ROOT/row['path']
        if path.is_symlink() or path.parent.resolve()!=(ROOT/'unity/Assets/Official/Combat/HUD/Sprites').resolve() or identity(path)!=row:
            raise ValueError('An obsolete world-tip image changed or is outside its owned directory')
    if status['current_hud_receipt']!=proof['previous_hud_receipt']:
        raise ValueError('The preceding status dependency receipt differs')
    for row in proof['outputs']:(ROOT/row['path']).write_bytes((ROOT/row['staged']).read_bytes())
    for row in proof['removals']:(ROOT/row['path']).unlink()
    update=dict(generator=proof['generator'],receipt=RECEIPT.relative_to(ROOT).as_posix(),input_receipt=proof['previous_hud_receipt'],
        previous_consumers=hud['retained_legacy_consumers'],retired_resource_hashes=proof['removals'],
        operation='Keep world-tip loading aliases; install complete current native Sprites and retire their final obsolete cropped-texture dependencies.')
    hud['retained_legacy_consumers']=[];hud['removals'].extend(proof['removals']);hud.setdefault('consumer_resource_updates',[]).append(update)
    write_receipt(HUD,hud)
    installed={row['path']:row['sha256'] for row in proof['outputs']}
    for row in world['native_sprites']:
        if row['path'] in installed:row['sha256']=installed[row['path']]
    runtime={row['path']:row['sha256'] for row in proof['runtime']}
    for row in world.get('runtime',[]):
        if row['path'] in runtime:row['sha256']=runtime[row['path']]
    world['output_sha256']=installed[CONFIG.relative_to(ROOT).as_posix()]
    world.setdefault('image_resource_updates',[]).append(dict(generator=proof['generator'],receipt=RECEIPT.relative_to(ROOT).as_posix(),
        input_receipt=proof['previous_world_receipt'],manifest=proof['manifest'],scope=proof['scope']))
    write_receipt(WORLD,world)
    status.setdefault('dependency_receipt_updates',[]).append(dict(generator=proof['generator'],receipt=RECEIPT.relative_to(ROOT).as_posix(),
        previous=proof['previous_hud_receipt'],operation='HUD image consumer retirement changes metadata; all installed status payloads remain identical.'))
    status['current_hud_receipt']=identity(HUD);write_receipt(STATUS,status)
    proof['outputs']=[dict(path=row['path'],sha256=row['sha256']) for row in proof['outputs']]
    proof['current_hud_receipt']=identity(HUD);proof['consumer_receipts']=[identity(WORLD),identity(STATUS)]
    write_receipt(RECEIPT,proof);verify()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path);parser.add_argument('--verify',action='store_true');parser.add_argument('--activate',action='store_true');args=parser.parse_args()
    if args.verify:verify()
    elif args.work:(activate if args.activate else stage)(args.work.resolve())
    else:parser.error('--work is required to stage')
