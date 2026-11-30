"""Prepare current selector controller rules in the owned isolated Unity clone."""
import argparse
import json
import shutil
import uuid
from pathlib import Path
from official_apk import ROOT
from prepare_current_battle_hud import identity, work_directory
from install_current_dungeon_result_window import shared_outputs


def prepare(work):
    work = work_directory(work)
    project = work / 'source/unity'
    if not (work / 'committed-source-snapshot.json').is_file():
        raise ValueError('Use the existing owned isolated source snapshot')
    native_path = work / 'current-npc-selection-native/source-manifest.json'
    native = json.loads(native_path.read_bytes())
    selected, reused = shared_outputs(native)
    outputs = []
    for row in selected:
        source = ROOT / row['staged']['path']
        if identity(source) != row['staged']:
            raise ValueError('Changed staged current selector graph')
        destination = project / Path(row['path']).relative_to('unity')
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        outputs.append(identity(destination))
    for row in reused:
        source = ROOT / row['canonical']['path']
        if identity(source) != row['canonical']:
            raise ValueError('Changed current shared native dependency')
        destination = project / source.relative_to(ROOT / 'unity')
        destination.parent.mkdir(parents=True, exist_ok=True)
        for previous, target in ((source, destination), (Path(str(source)+'.meta'), Path(str(destination)+'.meta'))):
            shutil.copyfile(previous, target)
            outputs.append(identity(target))
    for name in ('NpcAdventureSelectNpcDialog', 'NpcAdventureSelectNpcItem'):
        for suffix in ('.prefab', '.prefab.meta'):
            old = project / 'Assets/Game/Resources/Dungeons/UI/884_156692' / (name + suffix)
            if old.is_file():
                old.unlink()
    folder = project / 'Assets/CurrentNpcSelectionRulesValidation'
    editor = folder / 'Editor'
    editor.mkdir(parents=True, exist_ok=True)
    runner = ROOT / 'scripts/fixtures/current_npc_selection_rules_validation.cs'
    compiled = editor / 'CurrentNpcSelectionRulesValidation.cs'
    shutil.copyfile(runner, compiled)
    definition = editor / 'CurrentNpcSelectionRulesValidation.asmdef'
    definition.write_text(json.dumps(dict(name='CurrentNpcSelectionRulesValidation', references=[
        'Zjcs.Official.NpcAdventureUI', 'Zjcs.Official.ProfessionUI', 'Zjcs.Official.WorldUI', 'Unity.ugui'],
        includePlatforms=['Editor'])), encoding='utf-8')
    for path in (folder, *folder.rglob('*')):
        meta = Path(str(path) + '.meta')
        if path.suffix != '.meta' and not meta.exists():
            meta.write_text('fileFormatVersion: 2\nguid: ' + uuid.uuid4().hex + '\n' +
                ('folderAsset: yes\n' if path.is_dir() else ''), encoding='utf-8')
    pairs = []
    for name in ('NpcAdventureSelectNpcDialog', 'NpcAdventureSelectNpcItem', 'SkillPanelMismatchRedDotItem',
                 'NpcSelectionServices', 'Profession', 'EquipPos'):
        source = ROOT / 'unity/Assets/Game/Runtime/Official/NpcAdventureUI' / (name + '.cs')
        if not source.is_file():
            source = work / 'current-npc-selection-controllers' / (name + '.cs')
        destination = project / 'Assets/Game/Runtime/Official/NpcAdventureUI' / source.name
        shutil.copyfile(source, destination)
        pairs.append(dict(source=identity(source), compiled=identity(destination)))
    proof = dict(generator=identity(Path(__file__).resolve()), runner=identity(runner),
        compiled_runner=identity(compiled), assembly=identity(definition), native=identity(native_path),
        runtime=pairs, outputs=outputs, reused=reused)
    (work / 'current-npc-selection-rules-inputs.json').write_bytes((json.dumps(proof, indent=2)+'\n').encode())
    print('Prepared full current selector serialization and controller-rule checks in the isolated clone.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    prepare(parser.parse_args().work.resolve())
