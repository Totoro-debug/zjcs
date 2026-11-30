"""Validate the staged current node-reward attachment in the existing isolated full project."""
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
    target = project / 'Assets/CurrentDungeonNodeRewardValidation'
    marker = work / 'current-node-reward-isolated-path.txt'
    if target.exists() and (not marker.is_file() or marker.read_text('utf-8') != str(target)):
        raise ValueError('Preserve independently owned validation input')
    target.mkdir(exist_ok=True)
    marker.write_text(str(target), encoding='utf-8')
    runner = ROOT / 'scripts/fixtures/current_dungeon_node_reward_flow_validation.cs'
    compiled = target / 'CurrentDungeonNodeRewardFlowRunner.cs'
    shutil.copyfile(runner, compiled)
    refs = ['Zjcs.Presentation.Home', 'Zjcs.Offline.Progression', 'Zjcs.Offline.State',
        'Zjcs.Offline.World', 'Zjcs.Official.DungeonSettlementUI', 'Zjcs.Official.WorldUI',
        'Zjcs.Official.ProfessionUI', 'Zjcs.Official.HomeTaskUI', 'Zjcs.Official.World.NativeLabelUI',
        'Zjcs.Offline.CharacterCreation', 'Zjcs.Official.HomeSceneInput',
        'Zjcs.Official.HomeMainUiControls', 'Unity.TextMeshPro', 'UnityEngine.UI']
    (target / 'CurrentDungeonNodeRewardValidation.asmdef').write_text(json.dumps(dict(
        name='CurrentDungeonNodeRewardValidation', references=refs)), encoding='utf-8')
    editor = target / 'Editor'
    editor.mkdir(exist_ok=True)
    (editor / 'CurrentDungeonNodeRewardValidation.Editor.asmdef').write_text(json.dumps(dict(
        name='CurrentDungeonNodeRewardValidation.Editor', references=['CurrentDungeonNodeRewardValidation'],
        includePlatforms=['Editor'])), encoding='utf-8')
    template = work / 'source/unity/Assets/CurrentDungeonResultFlowValidation/Editor/CurrentDungeonResultFlowValidation.cs'
    text = template.read_text('utf-8-sig').replace('CurrentDungeonResultFlow', 'CurrentDungeonNodeRewardFlow').replace('dungeon-result-flow', 'dungeon-node-reward-flow')
    compiled_editor = editor / 'CurrentDungeonNodeRewardFlowValidation.cs'
    compiled_editor.write_bytes(text.encode())
    for path in [target, *target.rglob('*')]:
        if path.suffix != '.meta' and not Path(str(path)+'.meta').exists():
            Path(str(path)+'.meta').write_text('fileFormatVersion: 2\nguid: '+uuid.uuid4().hex+'\n'+('folderAsset: yes\n' if path.is_dir() else ''), encoding='utf-8')
    runtime = []
    for name in ('DailyDungeonUiBindingModule.cs', 'HomeHudView.NpcAdventureBattle.cs'):
        source = ROOT / 'unity/Assets/Game/Runtime/Presentation/Home' / name
        destination = project / source.relative_to(ROOT / 'unity')
        shutil.copyfile(source, destination)
        runtime.append(dict(source=identity(source), compiled=identity(destination)))
    for relative in ('Official/DungeonSettlementUI/NpcAdventureNodeRewardItem.cs',
            'Official/DungeonSettlementUI/NpcAdventureNodeRewardItem.cs.meta',
            'Official/DungeonSettlementUI/Zjcs.Official.DungeonSettlementUI.asmdef'):
        source = ROOT / 'unity/Assets/Game/Runtime' / relative
        destination = project / source.relative_to(ROOT / 'unity')
        shutil.copyfile(source, destination)
        runtime.append(dict(source=identity(source), compiled=identity(destination)))
    folder = work / 'current-dungeon-node-reward'
    proof_path = folder / 'source-manifest.json'
    proof = json.loads(proof_path.read_bytes())
    outputs = []
    for row in proof['outputs']:
        source = ROOT / row['staged']['path']
        if identity(source) != row['staged']: raise ValueError('Staged node-reward input changed')
        destination = project / Path(row['path']).relative_to('unity')
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        outputs.append(identity(destination))
    for suffix in ('', '.meta'):
        (project / ('Assets/Game/Resources/Dungeons/UI/884_156692/NpcAdventureNodeRewardItem.prefab'+suffix)).unlink(missing_ok=True)
    binding = folder / 'bindings.json'
    destination = project / 'Assets/StreamingAssets/Dungeons/UI/npc-adventure-bindings.json'
    shutil.copyfile(binding, destination)
    (folder / 'validation-inputs.json').write_bytes((json.dumps(dict(generator=identity(Path(__file__).resolve()),
        runner=identity(runner), compiled_runner=identity(compiled), editor=identity(compiled_editor),
        editor_template=identity(template), source=identity(proof_path), runtime=runtime, outputs=outputs,
        bindings=dict(source=identity(binding), compiled=identity(destination))), indent=2)+'\n').encode())
    (work / 'dungeon-node-reward-flow-result.json').write_bytes(b'{"passed":false,"pending":true}\n')
    print('Prepared current node-reward preview in the isolated actual Home runtime.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    prepare(parser.parse_args().work.resolve())
