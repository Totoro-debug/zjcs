"""Install the verified current native property-panel dependency for skill details."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import uuid
from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory


def install(work):
    work=work_directory(work);project=work/'source/unity'
    validation=work/'current-skill-property-panel-validation-inputs.json';checked=json.loads(validation.read_bytes())
    result=work/'current-skill-property-panel-result.json'
    if not json.loads(result.read_bytes()).get('passed'):raise ValueError('Validate the complete original property panel before installation')
    for key in ('runner','compiled_runner','editor_template','editor'):
        row=checked[key]
        if identity(ROOT/row['path'])!=row:raise ValueError('Changed current property-panel validation input: '+key)
    dirty=set(subprocess.check_output(['git','diff','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    dirty.update(subprocess.check_output(['git','diff','--cached','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    outputs=[];sources=[]
    for record in checked['sources']:
        path=ROOT/record['path']
        if identity(path)!=record:raise ValueError('Changed current property-panel source snapshot')
        proof=json.loads(path.read_bytes());sources.append(proof)
        for row in proof['outputs']:
            source=ROOT/row['staged']['path'];target=ROOT/row['path'];compiled=project/Path(row['path']).relative_to('unity')
            if identity(source)!=row['staged'] or identity(compiled)['sha256']!=row['staged']['sha256']:
                raise ValueError('Validate the exact current property-panel payload')
            if (identity(target)if target.is_file()else None)!=row['previous'] or row['path']in dirty:
                raise ValueError('Preserve independently edited property-panel target: '+row['path'])
            outputs.append(row)
    for row in outputs:
        target=ROOT/row['path'];target.parent.mkdir(parents=True,exist_ok=True)
        temporary=target.with_name(target.name+'.'+uuid.uuid4().hex+'.tmp');temporary.write_bytes((ROOT/row['staged']['path']).read_bytes());os.replace(temporary,target)
    receipt=dict(manifest=sources[0]['manifest'],apk_sha256=sources[0]['apk_sha256'],generator=identity(Path(__file__).resolve()),
        controller_generator=sources[0]['generator'],controller_inputs=sources[0]['inputs'],shared_property_rows=sources[0]['shared_rows'],
        native_prefabs=sources[1]['prefabs'],native_dependencies=sources[1]['dependencies'],native_adaptations=sources[1]['native_adaptations'],
        validation_inputs=identity(validation),validation_result=identity(result),installed_outputs=[identity(ROOT/row['path'])for row in outputs],
        scope='Complete current native property-panel subtree and controller, original view-property subtraction and the existing shared property rows, blessing button and effect agent. '
              'Current/rank/level preview parameters, owner fallback, sort/hide order, custom blessing comparisons and popup/effect callbacks are checked with explicit calculation probes. '
              'The detached rendering viewport uses the original active layout preferred dimensions. '
              'Actual current numeric tables/formulas, pet calculations and full skill-detail popup integration remain required; no production selector or popup switches to these dependencies at installation.')
    path=ROOT/'assets/reference/dungeon-ui/current-skill-property-panel-source-manifest.json'
    path.write_bytes((json.dumps(receipt,ensure_ascii=False,indent=2)+'\n').encode())
    (work/'current-skill-property-panel-installed.json').write_bytes((json.dumps(dict(receipt=identity(path),outputs=receipt['installed_outputs']),indent=2)+'\n').encode())
    print('Installed complete shared current skill property-panel dependency:',len(outputs),'files.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--work',required=True,type=Path);install(p.parse_args().work.resolve())
