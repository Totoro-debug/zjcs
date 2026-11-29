"""Install the validated current dungeon mapping without retaining old payloads."""
import argparse
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from conversion_provenance import verify_recorded_source
from prepare_current_battle_hud import identity,work_directory
from prepare_current_dungeon_runtime import verify


def install(work):
    work=work_directory(work);folder=work/'current-dungeon-data'
    recovery=verify(work);proof=json.loads((folder/'runtime-source-manifest.json').read_bytes())
    if identity(folder/'source-manifest.json')!=proof['recovery']:raise ValueError('Dungeon recovery changed')
    for row in [proof['generator'],proof['mapper']]+proof['sidecar_inputs']['files']:
        verify_recorded_source(row)
    validation=json.loads((folder/'validation-inputs.json').read_bytes())
    if validation['configuration']!=identity(folder/'runtime-source-manifest.json'):raise ValueError('Validated configuration changed')
    for row in [validation['generator'],validation['fixture']]+validation['sources']:
        verify_recorded_source(row)
    log=work/'current-dungeon-rules-5.log'
    required=('Current dungeon runtime data passed:','Current dungeon achievement source comparison passed:',
        'Daily dungeon module rule acceptance passed.')
    if not all(value in log.read_text('utf-8-sig')for value in required):raise ValueError('Complete dungeon rules/save validation')
    if not json.loads((work/'dungeon-runtime-flow-result.json').read_bytes())['passed']:raise ValueError('Complete actual route UI flow')
    for row in proof['outputs']:
        target=ROOT/row['path'];staged=ROOT/row['staged']['path']
        if not target.resolve().is_relative_to((ROOT/'unity/Assets').resolve()):raise ValueError('Invalid runtime target')
        if identity(staged)!=row['staged']or identity(target)!=row['previous']:raise ValueError('Dungeon installation bytes changed: '+row['path'])
        project=work/'movement-effects-unity'/Path(row['path']).relative_to('unity')
        if project.read_bytes()!=staged.read_bytes():raise ValueError('Validated dungeon project differs: '+row['path'])
    for row in proof['outputs']:shutil.copyfile(ROOT/row['staged']['path'],ROOT/row['path'])
    outputs=[identity(ROOT/row['path'])for row in proof['outputs']]
    shared=dict(manifest=proof['manifest'],apk_sha256=recovery['apk_sha256'],
        recovery=recovery,mapper=proof['mapper'],generator=proof['generator'],installer=identity(Path(__file__).resolve()),
        sidecar_inputs=proof['sidecar_inputs'],outputs=outputs,
        scope='Current tables, exact battle scenes, placed entrance identities and original language bindings. Existing single-player private-route scope is preserved. Dungeon layout/behaviour migration is tracked separately.')
    def save(path,data):
        (ROOT/path).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    save('assets/reference/dungeons-runtime-source-manifest.json',shared)
    for name,output,operation in (
        ('daily-dungeon-achievements-source-manifest.json','daily-dungeon-achievements.json','Type 22 Group 39; current segment openers and original cycle formula; preserve saved reward indexes.'),
        ('dungeon-ui/daily-dungeon-top-achievements-source-manifest.json','daily-dungeon-top-achievements.json','Type 57 Domain rows; original group/index identity, difficulty, grade, counts, rewards and language.')):
        save('assets/reference/'+name,dict(manifest=proof['manifest'],apk_sha256=recovery['apk_sha256'],
            source_manifest='assets/reference/dungeons-runtime-source-manifest.json',operation=operation,
            output=next(row for row in outputs if row['path'].endswith('/'+output))))
    print('Installed',len(outputs),'validated current dungeon payloads and bindings without old copies.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    install(parser.parse_args().work.resolve())
