"""Prepare current actor import and independent SDK pose comparison."""
import argparse
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from prepare_current_battle_hud import identity, work_directory


def prepare(work):
    work = work_directory(work)
    folder = work / 'current-dungeon-route'
    project = work / 'movement-effects-unity'
    receipt = folder / 'actor-source-manifest.json'
    proof = json.loads(receipt.read_bytes())
    destination = project / 'Assets/CurrentDungeonRouteActor'
    destination.mkdir(exist_ok=True)
    for row in proof['outputs']:
        source = ROOT / row['path']
        if identity(source) != row:
            raise ValueError('Current actor staged input changed')
        shutil.copyfile(source, destination / source.name)
    fixture = ROOT / 'scripts/fixtures/current_dungeon_route_actor_validation.cs'
    shutil.copyfile(fixture, project / 'Assets/Editor/CurrentDungeonRouteActorValidation.cs')
    definition = project / 'Assets/Editor/RoundUiValidation.asmdef'
    data = json.loads(definition.read_bytes())
    data['references'] = sorted(set(data['references']) | {'Zjcs.Offline.PartnersUI', 'Zjcs.Official.PartnerDetailUI', 'Zjcs.Offline.ProfessionUI', 'spine-unity', 'spine-csharp'})
    definition.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    runtime = ROOT / 'unity/Assets/Game/Runtime'
    sources = [runtime / 'Offline/PartnersUI' / name for name in ('PartnerNativeUiActor.cs', 'PartnerNativeUiPose.cs', 'PartnerNativeUiPhysicsPose.cs', 'PartnerNativeUiSkeletonAsset.cs')]
    sources += [runtime / 'Official/PartnersUI/Detail/AppearanceCombineSkin.cs']
    sources += sorted((runtime / 'Offline/ProfessionUI').glob('ProfessionNative*.cs'))
    snapshots = []
    changed = []
    for source in sources:
        target = project / source.relative_to(ROOT / 'unity')
        if not target.is_file():
            raise ValueError('Prepare the actual shared runtime dependency first: ' + str(source))
        if source.read_bytes() != target.read_bytes():
            shutil.copyfile(source, target)
            changed.append(source.relative_to(ROOT).as_posix())
        snapshots.append(dict(source=identity(source), compiled=identity(target)))
    (folder / 'actor-validation-inputs.json').write_text(json.dumps(dict(source=identity(receipt),
        fixture=identity(fixture), runtime=snapshots, generator=identity(Path(__file__).resolve())), indent=2) + '\n', encoding='utf-8')
    print('Prepared current local UI actor comparison; refreshed runtime sources:', changed, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    prepare(parser.parse_args().work.resolve())
