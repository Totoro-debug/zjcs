"""Record exact current award-row source and actual native initialization checks."""
import argparse
import json
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity,work_directory
from prepare_current_dungeon_award_item import verify


def write(path,data):path.write_bytes((json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode())


def record(work):
    work=work_directory(work);inputs=work/'current-dungeon-award-item/validation-inputs.json';proof=json.loads(inputs.read_bytes())
    result=work/'dungeon-award-item-result.json';source=OfficialSource();compatibility=verify()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256 or proof['compatibility']!=compatibility:
        raise ValueError('Validate the exact configured current award-row source')
    if json.loads(result.read_bytes()).get('passed')is not True:raise ValueError('Pass native award-row initialization checks')
    for row in (proof['generator'],proof['runner'],proof['compiled_runner'],proof['template'],proof['driver']):
        if identity(ROOT/row['path'])!=row:raise ValueError('Changed award-row validation input')
    if proof['runner']['sha256']!=proof['compiled_runner']['sha256']:raise ValueError('Compile the actual row fixture')
    for row in proof['runtime']:
        if identity(ROOT/row['source']['path'])!=row['source']or identity(ROOT/row['compiled']['path'])!=row['compiled']or row['source']['sha256']!=row['compiled']['sha256']:
            raise ValueError('Compile the actual row provider and assembly')
    main=work/'current-award-item-main-compile.log';text=main.read_text('utf-8-sig')
    if 'Exiting batchmode successfully now!'not in text or 'error CS'in text or 'BuildFailedException:'in text:
        raise ValueError('Pass main Unity compilation and package validation')
    paths=[ROOT/row['source']['path']for row in proof['runtime']]
    relative='assets/reference/dungeon-ui/current-award-item-controller-source-manifest.json'
    receipt=dict(manifest=source.version,apk_sha256=source.apk_sha256,generator=identity(Path(__file__).resolve()),
        source_generator=identity(ROOT/'scripts/prepare_current_dungeon_award_item.py'),compatibility=compatibility,
        validation=identity(inputs),validation_result=identity(result),main_compile=identity(main),installed_outputs=[identity(p)for p in paths],
        scope='Full current AwardPanelItem controller body and explicit current icon manager preserve the native serialized fields/GUID. Actual current native row and HomeAwardIcon passed hidden-anchor creation, original data/callback/auto-transition/self arguments, reuse initialization, disable cleanup and reopen. Existing battle-entry callers retain their separate adapter overload. Complete item services and rendered full settlement-window integration remain pending.')
    target=ROOT/relative;write(target,receipt)
    existing=ROOT/'assets/reference/dungeon-ui/current-award-row-source-manifest.json';data=json.loads(existing.read_bytes())
    port=compatibility['port']['path']
    for row in data['installed_outputs']:
        if row['path']==port:row.update(identity(ROOT/port))
    data.setdefault('shared_runtime_consumers',{})[port]=relative;write(existing,data)
    aggregate=ROOT/'assets/reference/dungeon-ui/current-images-source-manifest.json';data=json.loads(aggregate.read_bytes());changed=False
    for row in data.get('outputs',[]):
        if row['path']==existing.relative_to(ROOT).as_posix():row.update(identity(existing));changed=True
    if changed:write(aggregate,data)
    print('Recorded full current award-row provider and actual native icon initialization/lifetime.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);record(parser.parse_args().work.resolve())
