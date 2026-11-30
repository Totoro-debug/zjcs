"""Validate the staged current npc-skill-grid attachment in the existing isolated full project."""
import argparse
import json
import shutil
import uuid
from pathlib import Path
from official_apk import ROOT
from prepare_current_battle_hud import identity, work_directory


def prepare(work):
    work = work_directory(work)
    project = work / 'source/unity'
    if not (work / 'committed-source-snapshot.json').is_file():
        raise ValueError('Use the existing isolated committed Unity project')
    target = project / 'Assets/CurrentNpcSkillGridValidation'
    marker = work / 'current-npc-skill-grid-isolated-path.txt'
    if target.exists() and (not marker.is_file() or marker.read_text('utf-8') != str(target)):
        raise ValueError('Preserve independently owned validation input')
    target.mkdir(exist_ok=True)
    marker.write_text(str(target), encoding='utf-8')
    runner = ROOT / 'scripts/fixtures/current_npc_skill_grid_validation.cs'
    compiled = target / 'CurrentNpcSkillGridFlowRunner.cs'
    shutil.copyfile(runner, compiled)
    refs = ['Zjcs.Presentation.Home', 'Zjcs.Offline.Progression', 'Zjcs.Offline.State',
        'Zjcs.Offline.World', 'Zjcs.Official.DungeonSettlementUI', 'Zjcs.Official.WorldUI',
        'Zjcs.Official.ProfessionUI', 'Zjcs.Official.NpcAdventureUI', 'Zjcs.Official.HomeTaskUI', 'Zjcs.Official.World.NativeLabelUI',
        'Zjcs.Offline.CharacterCreation', 'Zjcs.Official.HomeSceneInput',
        'Zjcs.Official.HomeMainUiControls', 'Unity.TextMeshPro', 'UnityEngine.UI']
    (target / 'CurrentNpcSkillGridValidation.asmdef').write_text(json.dumps(dict(
        name='CurrentNpcSkillGridValidation', references=refs)), encoding='utf-8')
    editor = target / 'Editor'
    editor.mkdir(exist_ok=True)
    (editor / 'CurrentNpcSkillGridValidation.Editor.asmdef').write_text(json.dumps(dict(
        name='CurrentNpcSkillGridValidation.Editor', references=['CurrentNpcSkillGridValidation'],
        includePlatforms=['Editor'])), encoding='utf-8')
    template = work / 'source/unity/Assets/CurrentDungeonResultFlowValidation/Editor/CurrentDungeonResultFlowValidation.cs'
    text = template.read_text('utf-8-sig').replace('CurrentDungeonResultFlow', 'CurrentNpcSkillGridFlow').replace('dungeon-result-flow', 'dungeon-npc-skill-grid-flow')
    compiled_editor = editor / 'CurrentNpcSkillGridFlowValidation.cs'
    compiled_editor.write_bytes(text.encode())
    for path in [target, *target.rglob('*')]:
        if path.suffix != '.meta' and not Path(str(path)+'.meta').exists():
            Path(str(path)+'.meta').write_text('fileFormatVersion: 2\nguid: '+uuid.uuid4().hex+'\n'+('folderAsset: yes\n' if path.is_dir() else ''), encoding='utf-8')
    runtime = []
    for name in ('DailyDungeonUiBindingModule.cs', 'DailyDungeonResultItemIconAdapter.cs'):
        source = ROOT / 'unity/Assets/Game/Runtime/Presentation/Home' / name
        destination = project / source.relative_to(ROOT / 'unity')
        shutil.copyfile(source, destination)
        runtime.append(dict(source=identity(source), compiled=identity(destination)))
    native_folder = ROOT / 'unity/Assets/Game/Runtime/Official/NpcAdventureUI'
    for source in [Path(str(native_folder)+'.meta'), *sorted(native_folder.rglob('*'))]:
        if not source.is_file(): continue
        destination = project / source.relative_to(ROOT / 'unity')
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        runtime.append(dict(source=identity(source), compiled=identity(destination)))
    folder = work / 'current-npc-skill-grid'
    proof_path = folder / 'source-manifest.json'
    proof = json.loads(proof_path.read_bytes())
    from install_current_dungeon_result_window import shared_outputs
    selected, reused = shared_outputs(proof)
    outputs = []
    for row in selected:
        source = ROOT / row['staged']['path']
        if identity(source) != row['staged']: raise ValueError('Staged current native grid changed')
        destination = project / Path(row['path']).relative_to('unity')
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        outputs.append(identity(destination))
    for row in reused:
        source = ROOT / row['canonical']['path']
        if identity(source) != row['canonical']: raise ValueError('Shared current native dependency changed')
        destination = project / source.relative_to(ROOT / 'unity')
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        shutil.copyfile(Path(str(source)+'.meta'), Path(str(destination)+'.meta'))
        outputs.extend((identity(destination), identity(Path(str(destination)+'.meta'))))
    (folder / 'validation-inputs.json').write_bytes((json.dumps(dict(generator=identity(Path(__file__).resolve()),
        runner=identity(runner), compiled_runner=identity(compiled), editor=identity(compiled_editor),
        editor_template=identity(template), source=identity(proof_path), runtime=runtime, outputs=outputs, reused=reused), indent=2)+'\n').encode())
    (work / 'dungeon-npc-skill-grid-flow-result.json').write_bytes(b'{"passed":false,"pending":true}\n')
    print('Prepared current npc-skill-grid preview in the isolated actual Home runtime and current native icon provider.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    prepare(parser.parse_args().work.resolve())
