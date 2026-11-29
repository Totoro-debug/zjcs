"""Install the validated current shared confirmation and remove replaced payloads."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import uuid
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity,work_directory
from prepare_current_shared_confirm_controller import verify
from conversion_provenance import verify_recorded_source

LEGACY=ROOT/'unity/Assets/Official/Partners/UI/Confirm'
RECEIPT=ROOT/'assets/reference/shared-confirm-source-manifest.json'


def guid(path):
    value,=re.findall(r'^guid: ([a-f0-9]{32})$',path.read_text('utf-8-sig'),re.M)
    return value


def run_rg(arguments):
    result=subprocess.run(['rg',*arguments],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if result.returncode not in (0,1):raise ValueError(result.stderr)
    return [ROOT/line for line in result.stdout.splitlines()]


def plan(work):
    folder=work/'current-shared-confirm';source=folder/'source-manifest.json';proof=json.loads(source.read_bytes());config=OfficialSource()
    if proof['manifest']!=config.version or proof['apk_sha256']!=config.apk_sha256:raise ValueError('Use the fixed official confirmation source')
    rows={row['path']:row for row in proof['outputs']};tokens={}
    for row in proof['outputs']:
        if identity(ROOT/row['staged']['path'])!=row['staged']:raise ValueError('Current staged output changed')
        if row['path'].endswith('.meta'):tokens[guid(ROOT/row['staged']['path'])]=row['path'][:-5]
    existing={}
    for meta in run_rg(['--no-ignore','-l','--glob','*.meta','|'.join(tokens),'unity/Assets']):
        token=guid(meta)
        if token in tokens:existing.setdefault(token,[]).append(Path(str(meta)[:-5]))
    retired=[];actions=[];reused=[]
    allowed={LEGACY/'ConfirmDialog.prefab',LEGACY/'partner-confirm-texts.json'}
    for token,name in tokens.items():
        row=rows[name];staged=ROOT/row['staged']['path'];destination=ROOT/name;matches=existing.get(token,[])
        if len(matches)>1:raise ValueError('Existing shared confirmation GUID collision: '+token)
        owner=matches[0]if matches else None
        if owner and owner!=destination:
            if owner in allowed:
                if subprocess.check_output(['git','diff','HEAD','--',owner.relative_to(ROOT).as_posix()],cwd=ROOT):raise ValueError('Preserve independently edited legacy confirmation')
                retired.extend((identity(owner),identity(Path(str(owner)+'.meta'))))
            elif owner.read_bytes()==staged.read_bytes():
                reused.append(dict(staged=row['staged'],installed=identity(owner),metadata=identity(Path(str(owner)+'.meta'))));continue
            else:raise ValueError('Preserve differing shared confirmation dependency: '+str(owner))
        if destination.exists()and row['previous']!=identity(destination):raise ValueError('Preserve independently modified current confirmation destination')
        actions.extend((row,rows[name+'.meta']))
    retained=[]
    retire_names={row['path']for row in retired}
    for meta in LEGACY.rglob('*.meta'):
        asset=Path(str(meta)[:-5])
        if not asset.is_file()or asset.relative_to(ROOT).as_posix()in retire_names:continue
        users=run_rg(['--no-ignore','-l','-F','--glob','*.prefab','--glob','*.asset','--glob','*.mat','--glob','*.unity',guid(meta),'unity/Assets'])
        users=[path.relative_to(ROOT).as_posix()for path in users if path.relative_to(ROOT).as_posix()not in retire_names and path!=asset]
        if users:retained.append(dict(asset=identity(asset),users=users))
        else:retired.extend((identity(asset),identity(meta)))
    result=dict(source=identity(source),actions=actions,reused=reused,retire=retired,retained_shared_legacy_assets=retained)
    (folder/'installation-plan.json').write_bytes((json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode())
    return proof,result


def install(work):
    folder=work/'current-shared-confirm';validation_path=folder/'validation-inputs.json';validation=json.loads(validation_path.read_bytes());result=work/'dungeon-shared-confirm-result.json'
    if json.loads(result.read_bytes()).get('passed')is not True:raise ValueError('Pass the actual current confirmation lifecycle first')
    compatibility=verify();proof,changes=plan(work)
    if validation['source']!=changes['source']or validation['controller_compatibility']!=compatibility:raise ValueError('Validate the exact staged confirmation and controller')
    for row in (proof['generator'],proof['binding_generator'],validation['generator'],validation['shared_generator'],validation['editor'],validation['runner']):verify_recorded_source(row)
    for row in validation['runtime']:
        if identity(ROOT/row['source']['path'])!=row['source']or identity(ROOT/row['compiled']['path'])!=row['compiled']or row['source']['sha256']!=row['compiled']['sha256']:raise ValueError('Actual confirmation runtime changed')
    for row in (validation['fixture'],validation['compiled_runner']):
        if identity(ROOT/row['path'])!=row:raise ValueError('Actual confirmation verification input changed')
    for row in validation['outputs']:
        if row['path'].endswith('/Assets/Official/Dungeons/Confirmation/LanguageFont.asset')and identity(ROOT/row['path'])!=row:
            from install_current_dungeon_leave import discard_isolated_font_cache
            leave=json.loads((ROOT/'assets/reference/dungeon-ui/current-leave-source-manifest.json').read_bytes())
            discard_isolated_font_cache(work,leave,row)
        if identity(ROOT/row['path'])!=row:raise ValueError('Actual compiled native confirmation input changed: '+row['path'])
    for row in validation['rendered_editor'].values():
        if identity(ROOT/row['path'])!=row:raise ValueError('Actual rendered editor harness changed')
    if validation['rendered_editor']['source']['sha256']!=validation['rendered_editor']['compiled']['sha256']:raise ValueError('Compile the exact rendered editor harness')
    if validation['runner']['sha256']!=validation['compiled_runner']['sha256']:raise ValueError('Compile the exact native lifecycle runner')
    for row in changes['retire']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Legacy confirmation changed before replacement')
    installed=[]
    for row in changes['actions']:
        target=ROOT/row['path'];source=ROOT/row['staged']['path'];target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(source.read_bytes());installed.append(identity(target))
        parent=target.parent
        while parent.is_relative_to(ROOT/'unity/Assets')and parent!=ROOT/'unity/Assets':
            meta=Path(str(parent)+'.meta')
            if not meta.exists():
                raw='fileFormatVersion: 2\nguid: '+uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:shared-confirm-folder:'+parent.relative_to(ROOT).as_posix()).hex+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n'
                meta.write_bytes(raw.encode());installed.append(identity(meta))
            parent=parent.parent
    for row in changes['retire']:(ROOT/row['path']).unlink()
    for folder_path in sorted([LEGACY,*[path for path in LEGACY.rglob('*')if path.is_dir()]],key=lambda p:len(p.parts),reverse=True):
        if folder_path.exists()and not any(folder_path.iterdir()):
            folder_path.rmdir();meta=Path(str(folder_path)+'.meta')
            if meta.exists():changes['retire'].append(identity(meta));meta.unlink()
    runtime=[ROOT/row['source']['path']for row in validation['runtime']]
    installed.extend(identity(path)for path in runtime)
    previous=json.loads(RECEIPT.read_bytes())if RECEIPT.is_file()else{}
    recorded={row['path']for row in installed}
    for row in previous.get('installed_outputs',[]):
        path=ROOT/row['path']
        if row['path']not in recorded and path.suffix=='.meta'and Path(str(path)[:-5]).is_dir():
            if identity(path)!=row:raise ValueError('Preserve independently changed shared confirmation folder metadata')
            installed.append(row);recorded.add(row['path'])
    prior_retired=previous.get('retired',[])if previous.get('manifest')==proof['manifest']else[]
    retired={row['path']:row for row in [*prior_retired,*changes['retire']]}
    if any((ROOT/name).exists()for name in retired):raise ValueError('A recorded replaced confirmation payload reappeared')
    current=dict(proof,controller_compatibility=compatibility,validation=identity(validation_path),validation_result=identity(result),installation_generator=identity(Path(__file__).resolve()),
        installed_outputs=installed,reused=changes['reused'],retired=list(retired.values()),retained_shared_legacy_assets=changes['retained_shared_legacy_assets'],
        scope='Complete fixed-source native shared confirmation, current controller, language and PCM at generic paths. Actual native hierarchy, fields, rendering, source PCM, show/hide, callbacks, cancellation, mask protection, hint alignment, timed lock and reuse verified. Existing partner confirmation catalog retains its stable prefab/text GUIDs. Replaced payloads deleted without backup; shared legacy dependencies with remaining consumers are explicitly retained until those consumers migrate.')
    RECEIPT.write_bytes((json.dumps(current,ensure_ascii=False,indent=2)+'\n').encode())
    print('Installed current shared confirmation;',len(changes['retire']),'replaced files deleted;',len(changes['retained_shared_legacy_assets']),'legacy shared dependencies still used elsewhere.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);parser.add_argument('--install',action='store_true');args=parser.parse_args();work=work_directory(args.work)
    if args.install:install(work)
    else:
        _,changes=plan(work);print('Prepared shared confirmation replacement:',len(changes['actions']),'writes,',len(changes['reused']),'shared assets,',len(changes['retire']),'obsolete files.',flush=True)
