"""Stage actual module orchestration and a runtime lifecycle/ownership fixture."""
import argparse
import json
from pathlib import Path
import re
import shutil

from official_apk import ROOT
from prepare_current_battle_hud import work_directory, identity


def prepare(work):
    work=work_directory(work);project=work/'movement-effects-unity'
    if not (project/'Assets/Editor/RoundUiValidation.asmdef').exists():
        from prepare_current_round_ui_validation import stage
        stage(work)
    proof=json.loads((work/'current-hud-runtime-source-manifest.json').read_bytes())
    for row in proof['outputs']:
        source=ROOT/row['staged'];target=project/Path(row['path']).relative_to('unity')
        target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
    target=project/'Assets/Game/Validation/BattleHudRuntime';target.mkdir(parents=True,exist_ok=True)
    source=(ROOT/'scripts/fixtures/current_battle_hud_runtime_validation.cs').read_text('utf-8-sig')
    chunks=re.split(r'(?m)^// FILE: ([A-Za-z0-9_]+\.cs)\r?\n',source)
    if chunks[0].strip():raise ValueError('Fixture files must be declared explicitly')
    for index in range(1,len(chunks),2):
        (target/chunks[index]).write_text(chunks[index+1],encoding='utf-8')
    (target/'BattleHudRuntimeValidation.asmdef').write_text(json.dumps(dict(name='BattleHudRuntimeValidation',
        references=['Zjcs.Official.BattleHudUI','Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI']),indent=2)+'\n',encoding='utf-8')
    editor=project/'Assets/Editor'
    shutil.copyfile(ROOT/'scripts/fixtures/current_battle_hud_runtime_validation_editor.cs',editor/'CurrentBattleHudRuntimeValidation.cs')
    definition=editor/'RoundUiValidation.asmdef';data=json.loads(definition.read_bytes())
    data['references']=sorted(set(data['references'])|{'BattleHudRuntimeValidation','Zjcs.Official.BattleHudUI'})
    definition.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    proof['validation']=dict(generator=identity(Path(__file__).resolve()),
        fixtures=[identity(ROOT/'scripts/fixtures'/name) for name in ('current_battle_hud_runtime_validation.cs','current_battle_hud_runtime_validation_editor.cs')],
        outputs=[identity(path) for path in target.glob('*.cs')]+[identity(editor/'CurrentBattleHudRuntimeValidation.cs')])
    (work/'current-hud-runtime-source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Prepared selected native HUD orchestration and real runtime lifecycle tests:',project,flush=True)
    return project


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    prepare(parser.parse_args().work.resolve())
