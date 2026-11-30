"""Prepare the complete current native NPC item for guarded rendered validation."""
import argparse
import json
import shutil
import uuid
from pathlib import Path
from official_apk import ROOT
from prepare_current_battle_hud import identity, work_directory


def prepare(work):
    work=work_directory(work)
    project=work/'source/unity'
    if not (work/'committed-source-snapshot.json').is_file():
        raise ValueError('Use the owned existing isolated Unity snapshot')
    folder=project/'Assets/CurrentNpcSelectionItemValidation'
    editor=folder/'Editor'
    editor.mkdir(parents=True,exist_ok=True)
    runner=ROOT/'scripts/fixtures/current_npc_selection_item_flow.cs'
    compiled=folder/'CurrentNpcSelectionItemFlowRunner.cs'
    shutil.copyfile(runner,compiled)
    assembly=folder/'CurrentNpcSelectionItemValidation.asmdef'
    assembly.write_text(json.dumps(dict(name='CurrentNpcSelectionItemValidation',references=[
        'Zjcs.Official.NpcAdventureUI','Zjcs.Offline.NpcAdventureUI','Zjcs.Official.ProfessionUI',
        'Zjcs.Official.WorldUI','Zjcs.Presentation.Home','Unity.ugui','Unity.TextMeshPro'])),encoding='utf-8')
    (editor/'CurrentNpcSelectionItemValidation.Editor.asmdef').write_text(json.dumps(dict(
        name='CurrentNpcSelectionItemValidation.Editor',references=['CurrentNpcSelectionItemValidation'],includePlatforms=['Editor'])),encoding='utf-8')
    template=project/'Assets/CurrentNpcSkillGridValidation/Editor/CurrentNpcSkillGridFlowValidation.cs'
    text=template.read_text('utf-8-sig').replace('CurrentNpcSkillGridFlow','CurrentNpcSelectionItemFlow').replace('dungeon-npc-skill-grid-flow','dungeon-npc-selection-item-flow')
    compiled_editor=editor/'CurrentNpcSelectionItemFlowValidation.cs'
    compiled_editor.write_bytes(text.encode())
    for path in (folder,*folder.rglob('*')):
        if path.suffix!='.meta' and not Path(str(path)+'.meta').exists():
            Path(str(path)+'.meta').write_text('fileFormatVersion: 2\nguid: '+uuid.uuid4().hex+'\n'+
                ('folderAsset: yes\n'if path.is_dir()else''),encoding='utf-8')
    proof=dict(generator=identity(Path(__file__).resolve()),runner=identity(runner),compiled_runner=identity(compiled),
        assembly=identity(assembly),editor_template=identity(template),editor=identity(compiled_editor),
        assets=identity(work/'current-npc-selection-asset-validation-inputs.json'))
    (work/'current-npc-selection-item-flow-inputs.json').write_bytes((json.dumps(proof,indent=2)+'\n').encode())
    print('Prepared guarded current native NPC item rendering with actual resource/data/icon adapters and explicit host spies.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',required=True,type=Path)
    prepare(parser.parse_args().work.resolve())
