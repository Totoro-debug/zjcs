"""Prepare a temporary production-project runner with isolated character saves."""
import argparse
import json
import subprocess
from pathlib import Path
import shutil
import uuid
from official_apk import ROOT
from prepare_current_battle_hud import identity, work_directory


def prepare(work):
    work = work_directory(work)
    project = work / 'source/unity'
    if not (project / 'ProjectSettings/ProjectVersion.txt').is_file():
        raise ValueError('Create the existing committed Unity snapshot in this validation workspace first')
    target = project / 'Assets/CurrentDungeonResultFlowValidation'
    marker = work / 'current-result-flow-isolated-path.txt'
    if target.exists() and (not marker.is_file() or marker.read_text('utf-8') != str(target)):
        raise ValueError('Preserve an independently owned validation directory')
    target.mkdir(exist_ok=True)
    marker.write_text(str(target), encoding='utf-8')
    source = ROOT / 'scripts/fixtures/current_dungeon_result_flow_validation.cs'
    compiled = target / 'CurrentDungeonResultFlowRunner.cs'
    shutil.copyfile(source, compiled)
    refs = ['Zjcs.Presentation.Home', 'Zjcs.Offline.Progression', 'Zjcs.Offline.State',
        'Zjcs.Offline.World', 'Zjcs.Official.DungeonSettlementUI', 'Zjcs.Official.WorldUI',
        'Zjcs.Offline.CharacterCreation', 'Zjcs.Official.HomeSceneInput',
        'Zjcs.Official.HomeMainUiControls', 'UnityEngine.UI']
    (target / 'CurrentDungeonResultFlowValidation.asmdef').write_text(json.dumps(dict(
        name='CurrentDungeonResultFlowValidation', references=refs)), encoding='utf-8')
    editor = target / 'Editor'
    editor.mkdir(exist_ok=True)
    (editor / 'CurrentDungeonResultFlowValidation.Editor.asmdef').write_text(json.dumps(dict(
        name='CurrentDungeonResultFlowValidation.Editor', references=['CurrentDungeonResultFlowValidation'],
        includePlatforms=['Editor'])), encoding='utf-8')
    template = ROOT / 'scripts/fixtures/current_dungeon_shared_confirm_editor.cs'
    text = template.read_text('utf-8-sig').replace('CurrentDungeonSharedConfirm', 'CurrentDungeonResultFlow')
    text = text.replace('dungeon-shared-confirm', 'dungeon-result-flow')
    text = text.replace('        CurrentDungeonResultFlowAssetsValidation.Check();', '').replace('+80);', '+240);')
    text = text.replace('        File.WriteAllText(ResultPath,',
        '        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION","1");\n        File.WriteAllText(ResultPath,', 1)
    text = text.replace('using System.IO;', 'using System.IO;\nusing System.Linq;\nusing System.Reflection;')
    text = text.replace('        EditorSceneManager.NewScene(',
        '        var displaySetup=AppDomain.CurrentDomain.GetAssemblies().Select(assembly=>assembly.GetType("Zjcs.Editor.Home.HomeAcceptanceLauncher")).Single(type=>type!=null);\n'
        '        displaySetup.GetMethod("ConfigurePortraitGameView",BindingFlags.Static|BindingFlags.NonPublic).Invoke(null,new object[]{675,1463});\n'
        '        EditorSceneManager.NewScene(')
    compiled_editor = editor / 'CurrentDungeonResultFlowValidation.cs'
    compiled_editor.write_bytes(text.encode())
    for path in [target, *target.rglob('*')]:
        if path.suffix == '.meta' or Path(str(path) + '.meta').exists():
            continue
        Path(str(path) + '.meta').write_text('fileFormatVersion: 2\nguid: ' + uuid.uuid4().hex
            + '\n' + ('folderAsset: yes\n' if path.is_dir() else ''), encoding='utf-8')
    base = ROOT / 'unity/Assets/Game/Runtime/Presentation/Home'
    sources = [base / name for name in ('DailyDungeonResultPanelAdapter.cs',
        'DailyDungeonResultPanelAdapter.Native.cs', 'DailyDungeonResultPlayerRowAdapter.cs', 'DailyDungeonUiBindingModule.cs', 'HomeHudView.Dungeons.cs',
        'HomeHudView.DungeonClaimWindows.cs', 'HomeFeatureRuntime.DailyDungeons.cs', 'HomeAcceptanceDriver.cs')]
    sources.append(ROOT / 'unity/Assets/Game/Runtime/Official/DungeonImages/OfficialDungeonSpriteCatalog.cs')
    sources.append(ROOT / 'unity/Assets/Game/Runtime/Offline/BattleNativePlayables/OfflineBattleWwiseRuntime.Bgm.cs')
    installation = json.loads((ROOT / 'assets/reference/dungeon-ui/current-result-window-source-manifest.json').read_bytes())
    for row in installation['installed_outputs']:
        source_path = ROOT / row['path']
        if identity(source_path) != row:
            raise ValueError('Installed native result payload changed: ' + row['path'])
        destination = project / source_path.relative_to(ROOT / 'unity')
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_path, destination)
    for row in installation['retired']:
        (project / Path(row['path']).relative_to('unity')).unlink(missing_ok=True)
    for relative in installation.get('deduplicated', []):
        (project / Path(relative).relative_to('unity')).unlink(missing_ok=True)
    for row in installation.get('reused', []):
        path = ROOT / row['canonical']['path']
        if identity(path) != row['canonical']:
            raise ValueError('Shared native dependency changed')
        destination = project / path.relative_to(ROOT / 'unity')
        shutil.copyfile(path, destination)
        shutil.copyfile(Path(str(path) + '.meta'), Path(str(destination) + '.meta'))
    runtime = []
    for source_path in sources:
        destination = project / source_path.relative_to(ROOT / 'unity')
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_path, destination)
        shutil.copyfile(Path(str(source_path) + '.meta'), Path(str(destination) + '.meta'))
        runtime.append(dict(source=identity(source_path), compiled=identity(destination)))
    assembly = base / 'Zjcs.Presentation.Home.asmdef'
    # Other sessions can have unrelated pending assembly references. Keep this
    # committed snapshot's dependency set and add only this change's reference.
    snapshot = json.loads((work / 'committed-source-snapshot.json').read_bytes())
    data = json.loads(subprocess.check_output(['git', '-C', str(ROOT), 'show', snapshot['commit'] + ':' + assembly.relative_to(ROOT).as_posix()]))
    if 'Zjcs.Official.BattleBgm' not in data['references']:
        data['references'].append('Zjcs.Official.BattleBgm')
    destination = project / assembly.relative_to(ROOT / 'unity')
    destination.write_bytes((json.dumps(data, indent=4) + '\n').encode())
    binding = ROOT / 'unity/Assets/StreamingAssets/Dungeons/UI/result-bindings.json'
    compiled_binding = project / binding.relative_to(ROOT / 'unity')
    shutil.copyfile(binding, compiled_binding)
    image_catalog = ROOT / 'unity/Assets/Official/Dungeons/Resources/Dungeons/Images/catalog.json'
    compiled_images = project / image_catalog.relative_to(ROOT / 'unity')
    shutil.copyfile(image_catalog, compiled_images)
    sound_path = ROOT / 'assets/reference/battle-animation/current-all-sound-packages-source-manifest.json'
    sound = json.loads(sound_path.read_bytes())
    sound_outputs = []
    for row in sound['installed_outputs'] + [sound['catalog'], sound['registry']]:
        source_path = ROOT / row['path']
        if identity(source_path) != row:
            raise ValueError('Current production sound package changed')
        destination_path = (project / source_path.relative_to(ROOT / 'unity')
            if source_path.is_relative_to(ROOT / 'unity') else project.parent / source_path.relative_to(ROOT))
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_path, destination_path)
        sound_outputs.append(dict(source=identity(source_path), compiled=identity(destination_path)))
    proof = dict(generator=identity(Path(__file__).resolve()), runner=identity(source),
        compiled_runner=identity(compiled), editor_template=identity(template), compiled_editor=identity(compiled_editor),
        runtime=runtime, compiled_assembly=identity(destination), bindings=dict(source=identity(binding), compiled=identity(compiled_binding)),
        image_catalog=dict(source=identity(image_catalog), compiled=identity(compiled_images)),
        current_sound_packages=identity(sound_path), sound_outputs=sound_outputs,
        installed_source=identity(ROOT / 'assets/reference/dungeon-ui/current-result-window-source-manifest.json'))
    proof['display_setup'] = identity(ROOT / 'unity/Assets/Game/Editor/Home/HomeAcceptanceLauncher.cs')
    (work / 'current-dungeon-result-flow-inputs.json').write_bytes((json.dumps(proof, indent=2) + '\n').encode())
    (work / 'dungeon-result-flow-result.json').write_bytes(b'{"passed":false,"pending":true}\n')
    print('Prepared the full production result-window flow with independent character saves.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    prepare(parser.parse_args().work.resolve())
