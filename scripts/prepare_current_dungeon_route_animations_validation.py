"""Stage current split animations for actual Spine decoding and pose checks."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

from official_apk import ROOT
from prepare_current_battle_hud import identity, work_directory


def prepare(work):
    work = work_directory(work)
    folder = work / 'current-dungeon-route'
    proof = json.loads((folder / 'animations-source-manifest.json').read_bytes())
    oracle_source = ROOT / 'scripts/fixtures/current_dungeon_route_animation_reference.mjs'
    oracle_path = folder / 'animations-reference.json'
    subprocess.run(['node', str(oracle_source), str(folder), str(oracle_path)], cwd=ROOT, check=True)
    oracle = json.loads(oracle_path.read_bytes())
    durations = {r['name']: r['duration'] for r in oracle['clips']}
    project = work / 'movement-effects-unity'
    destination = project / 'Assets/Resources/Dungeons/RouteAnimations'
    destination.mkdir(parents=True, exist_ok=True)
    rows = []
    for row in proof['outputs']:
        for key in ('payload', 'meta'):
            source = ROOT / row[key]['path']
            if identity(source) != row[key]:
                raise ValueError('Current animation input changed: ' + str(source))
            shutil.copyfile(source, destination / source.name)
        rows.append(dict(name=row['name'], resource=row['resource'], guid=row['guid'], sourceGuid=row['asset_guid'], address=row['address'], duration=durations[row['name']]))
    for key in ('payload', 'meta'):
        row = proof['catalog'][key]
        source = ROOT / row['path']
        if identity(source) != row:
            raise ValueError('Current animation catalog changed')
        shutil.copyfile(source, destination / source.name)
    fixture = dict(clips=rows, strings=proof['string_pool'], baseAnimations=oracle['baseAnimations'],
        skeleton='Assets/CurrentDungeonNativeAssets/AppearanceAssets/Npc/npc_middle_model/npc_middle_model_SkeletonData.asset')
    (work / 'dungeon-route-animations-fixture.json').write_text(json.dumps(fixture, ensure_ascii=False), encoding='utf-8')
    source = ROOT / 'scripts/fixtures/current_dungeon_route_animations_validation.cs'
    shutil.copyfile(source, project / 'Assets/Editor/CurrentDungeonRouteAnimationsValidation.cs')
    (folder / 'animations-validation-inputs.json').write_text(json.dumps(dict(
        source=identity(folder / 'animations-source-manifest.json'), fixture=identity(source),
        reference_decoder=identity(oracle_source), reference=identity(oracle_path),
        generator=identity(Path(__file__).resolve())), indent=2) + '\n', encoding='utf-8')
    print('Prepared current split animation decoding:', len(rows), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    prepare(parser.parse_args().work.resolve())
