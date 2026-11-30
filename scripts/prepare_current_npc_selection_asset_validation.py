"""Import staged current selector sprites, native icons and typed data in the isolated clone."""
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
        raise ValueError('Use the owned existing isolated source snapshot')
    inputs, outputs = [], []
    for name in ('current-npc-selection-images', 'current-npc-skill-icons', 'current-npc-selection-catalog'):
        source = work / name / 'source-manifest.json'
        proof = json.loads(source.read_bytes())
        inputs.append(identity(source))
        for row in proof['outputs']:
            path = ROOT / row['staged']['path']
            if identity(path) != row['staged']:
                raise ValueError('Changed staged selector resource: ' + row['path'])
            destination = project / Path(row['path']).relative_to('unity')
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, destination)
            outputs.append(identity(destination))
    for suffix in ('.cs', '.cs.meta'):
        source = ROOT / ('unity/Assets/Game/Runtime/Official/NpcAdventureUI/ItemIconEmpty' + suffix)
        destination = project / source.relative_to(ROOT / 'unity')
        shutil.copyfile(source, destination)
        outputs.append(identity(destination))
    folder = project / 'Assets/CurrentNpcSelectionAssetValidation'
    editor = folder / 'Editor'
    editor.mkdir(parents=True, exist_ok=True)
    runner = ROOT / 'scripts/fixtures/current_npc_selection_asset_validation.cs'
    compiled = editor / 'CurrentNpcSelectionAssetValidation.cs'
    shutil.copyfile(runner, compiled)
    assembly = editor / 'CurrentNpcSelectionAssetValidation.asmdef'
    assembly.write_text(json.dumps(dict(name='CurrentNpcSelectionAssetValidation', references=[
        'Zjcs.Official.NpcAdventureUI', 'Zjcs.Offline.NpcAdventureUI', 'Zjcs.Official.ProfessionUI', 'Unity.ugui'], includePlatforms=['Editor'])), encoding='utf-8')
    for path in (folder, *folder.rglob('*')):
        if path.suffix != '.meta' and not Path(str(path)+'.meta').exists():
            Path(str(path)+'.meta').write_text('fileFormatVersion: 2\nguid: '+uuid.uuid4().hex+'\n'+
                ('folderAsset: yes\n' if path.is_dir() else ''), encoding='utf-8')
    proof = dict(generator=identity(Path(__file__).resolve()), sources=inputs, outputs=outputs,
        runner=identity(runner), compiled_runner=identity(compiled), assembly=identity(assembly))
    (work / 'current-npc-selection-asset-validation-inputs.json').write_bytes((json.dumps(proof,indent=2)+'\n').encode())
    print('Prepared staged native selector resources for isolated Unity asset import.')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    prepare(parser.parse_args().work.resolve())
