"""Install validated current reward assets and delete the superseded icon payload."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import uuid
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity,work_directory
from prepare_current_dungeon_reward_catalog import CATALOG,SCRIPT,OLD


RECEIPT=ROOT/'assets/reference/dungeon-ui/current-reward-catalog-source-manifest.json'


def write(path,data,work):
    raw=(json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode()
    if path.is_file()and path.read_bytes()==raw:return
    if not path.resolve().is_relative_to(ROOT):raise ValueError('Unexpected receipt output')
    temporary=work/('reward-catalog-write-'+uuid.uuid4().hex+'.tmp')
    temporary.write_bytes(raw);os.replace(temporary,path)


def inputs(work):
    work=work_directory(work);folder=work/'current-dungeon-reward-catalog';source=folder/'source-manifest.json';proof=json.loads(source.read_bytes())
    validation=folder/'validation-inputs.json';test=json.loads(validation.read_bytes());result=work/'dungeon-reward-catalog-result.json';official=OfficialSource()
    if proof['manifest']!=official.version or proof['apk_sha256']!=official.apk_sha256:raise ValueError('Use the configured current reward source')
    if json.loads(result.read_bytes()).get('passed')is not True:raise ValueError('Pass complete native reward import/GPU/catalog/render checks')
    for row in [proof['generator'],proof['metadata_generator'],test['generator'],test['source'],test['template'],test['fixture'],test['validator'],test['driver'],test['editor_template'],test['runner'],test['compiled_runner'],test['visual_adapter'],test['compiled_visual_adapter']]+proof['selection']+proof['code_sources']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Changed verified reward input: '+row['path'])
    for row in test['compiled']:
        if identity(ROOT/row['source']['path'])!=row['source']or identity(ROOT/row['compiled']['path'])!=row['compiled']or row['source']['sha256']!=row['compiled']['sha256']:
            raise ValueError('Imported reward data differs from the staged source')
    for first,second in [('runner','compiled_runner'),('visual_adapter','compiled_visual_adapter')]:
        if test[first]['sha256']!=test[second]['sha256']:raise ValueError('Use the actual native item runtime and fixture')
    for row in proof['outputs']:
        if identity(ROOT/row['staged']['path'])!=row['staged']:raise ValueError('Changed staged current reward output')
    return work,source,proof,validation,result


def preflight(work,proof):
    if OLD.resolve()!=ROOT/'unity/Assets/Official/Dungeons/884_156692/RewardIcons' or not OLD.resolve().is_relative_to(ROOT/'unity/Assets'):
        raise ValueError('Unexpected old icon deletion root')
    known={row['path']:row for row in proof['retire']};actual={p.relative_to(ROOT).as_posix()for p in OLD.rglob('*')if p.is_file()}
    if Path(str(OLD)+'.meta').is_file():actual.add(Path(str(OLD)+'.meta').relative_to(ROOT).as_posix())
    if actual!=set(known):raise ValueError('Old reward payload changed; prepare a fresh complete retirement selection')
    tokens=[]
    for row in proof['retire']:
        path=ROOT/row['path']
        if identity(path)!=row:raise ValueError('Preserve an independently changed old reward input')
        if path.suffix=='.meta':tokens.extend(re.findall(r'^guid: ([a-f0-9]{32})$',path.read_text('utf-8-sig'),re.M))
    pattern=work/'current-reward-retired-guids.txt';pattern.write_bytes(('\n'.join(tokens)+'\n').encode())
    scan=subprocess.run(['rg','-l','-F','-f',str(pattern),'unity/Assets','-g','*.asset','-g','*.prefab','-g','*.unity','-g','*.mat','-g','*.controller','-g','*.overrideController','-g','*.anim','-g','*.cs','-g','*.json'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
    if scan.returncode not in (0,1):raise RuntimeError(scan.stderr)
    consumers=[name for name in scan.stdout.splitlines()if (ROOT/name).resolve()!=CATALOG.resolve()]
    write(work/'current-dungeon-reward-catalog/retirement-preflight.json',dict(source=identity(work/'current-dungeon-reward-catalog/source-manifest.json'),guids=len(tokens),external_consumers=consumers),work)
    if consumers:raise ValueError('Migrate remaining old reward icon consumers: '+', '.join(consumers))
    for row in proof['outputs']:
        path=ROOT/row['path'];current=identity(path)if path.is_file()else None
        if current!=row['previous']and(current is None or current['sha256']!=row['staged']['sha256']):
            raise ValueError('Preserve an independently changed reward target: '+row['path'])


def install(work,only_preflight=False):
    work,source,proof,validation,result=inputs(work);preflight(work,proof)
    if only_preflight:print('Reward retirement preflight passed: no external consumers.',flush=True);return
    installed=[]
    for row in proof['outputs']:
        path=ROOT/row['path'];staged=ROOT/row['staged']['path'];path.parent.mkdir(parents=True,exist_ok=True)
        if not path.is_file()or path.read_bytes()!=staged.read_bytes():shutil.copyfile(staged,path)
        installed.append(identity(path))
    directory=ROOT/'unity/Assets/Official/Dungeons/Rewards';meta=Path(str(directory)+'.meta')
    if not meta.exists():meta.write_bytes(('fileFormatVersion: 2\nguid: '+uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-reward-directory').hex+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode())
    installed.append(identity(meta))
    # The user explicitly requested deletion without retaining old payloads.
    # Every selected file and incoming GUID reference was checked above.
    for row in proof['retire']:(ROOT/row['path']).unlink()
    for path in sorted((p for p in OLD.rglob('*')if p.is_dir()),key=lambda p:len(p.parts),reverse=True):path.rmdir()
    OLD.rmdir()
    receipt=dict(manifest=proof['manifest'],apk_sha256=proof['apk_sha256'],generator=identity(Path(__file__).resolve()),
        staged_source=identity(source),validation=identity(validation),validation_result=identity(result),
        retirement_preflight=identity(work/'current-dungeon-reward-catalog/retirement-preflight.json'),
        metadata_inputs=proof['inputs'],code_sources=proof['code_sources'],code_inputs=proof['code_inputs'],factory_compatibility=proof['factory_compatibility'],
        items=proof['items'],bindings=proof['bindings'],sprites=proof['sprites'],textures=proof['textures'],
        detail_dialog_counts=proof['detail_dialog_counts'],installed_outputs=installed,retired_outputs=proof['retire'],
        scope='Current configured dungeon, random equipment pool and achievement rewards use current metadata and complete native Sprite geometry/atlas/texture payloads in generic paths. All selected item fields and Sprite bindings, original geometry/UV/physics and exact GPU mip bytes passed; rendered contact sheets were inspected. Superseded cropped PNG payloads and metadata were deleted without backup. Complete live settlement-window/item-detail interaction remains separate.')
    write(RECEIPT,receipt,work)
    historical=ROOT/'assets/reference/dungeon-ui/daily-dungeon-reward-icons-source-manifest.json';prior=json.loads(historical.read_bytes())
    prior['retired_by']=RECEIPT.relative_to(ROOT).as_posix();write(historical,prior,work)
    print('Installed current reward catalog and native images; deleted',len(proof['retire']),'old payload/metadata files without backup.',flush=True)


def record_checks(work):
    work=work_directory(work);proof=json.loads(RECEIPT.read_bytes());log=work/'current-reward-catalog-main-compile.log';text=log.read_text('utf-8-sig')
    if 'Exiting batchmode successfully now!'not in text or 'error CS'in text or 'BuildFailedException:'in text:raise ValueError('Pass main Unity import/compilation')
    for row in proof['installed_outputs']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Installed current reward output changed')
    if OLD.exists()or Path(str(OLD)+'.meta').exists():raise ValueError('Remove the retired old reward payload')
    _,_,_,validation,result=inputs(work)
    runtime=[ROOT/'unity/Assets/Game/Runtime/Presentation/Home'/name for name in ('DailyDungeonResultItemIconAdapter.cs','DailyDungeonResultItemIconAdapter.Visuals.cs')]
    outputs={row['path']:row for row in proof['installed_outputs']}
    for path in runtime:outputs[path.relative_to(ROOT).as_posix()]=identity(path)
    official=OfficialSource();originals=[official.prepared_path/'official-code/client-source'/name for name in ('ItemAwardIcon.cs','DailyDungeonUtils.cs')]
    code_inputs=official.verify_code_files(originals)
    static=work/'current-reward-catalog-project-check-final.log'
    if not static.read_text('utf-8-sig').startswith('Unity static metadata check passed ('):
        raise ValueError('Pass the complete project metadata check')
    proof.update(generator=identity(Path(__file__).resolve()),validation=identity(validation),validation_result=identity(result),main_compile=identity(log),
        project_static_check=identity(static),installed_outputs=list(outputs.values()),quantity_rule=dict(sources=[identity(p)for p in originals],code_inputs=code_inputs,
            adaptation='Current ItemAwardIcon.ShowOriginalIcon hides counts for non-stackable items. The existing dungeon preview suppresses random-item quantities; local preview/single-item presentation keeps its existing count switches. The production view now receives current CanOverlap metadata.'))
    if 'actual native UGUI item prefab'not in proof['scope']:
        proof['scope']+=' The actual native UGUI item prefab and production visual adapter passed current catalog binding, original quality backgrounds and metadata-driven quantity visibility across all selected dialog families.'
    write(RECEIPT,proof,work)
    relative=RECEIPT.relative_to(ROOT).as_posix();wanted={p.relative_to(ROOT).as_posix()for p in runtime}
    for name in ('current-item-icon-source-manifest.json','current-item-award-source-manifest.json','current-player-row-source-manifest.json'):
        path=RECEIPT.parent/name;document=json.loads(path.read_bytes());changed=False
        for key in ('outputs','installed_outputs'):
            for row in document.get(key,[]):
                if row.get('path')in wanted:
                    row.update(identity(ROOT/row['path']));document.setdefault('shared_runtime_consumers',{})[row['path']]=relative;changed=True
        if changed:write(path,document,work)
    print('Recorded main Unity compilation with the current reward assets and deleted old payload.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);parser.add_argument('--preflight',action='store_true');parser.add_argument('--record-checks',action='store_true');args=parser.parse_args()
    if args.record_checks:record_checks(args.work.resolve())
    else:install(args.work.resolve(),args.preflight)
