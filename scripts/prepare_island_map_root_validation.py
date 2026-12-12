"""Stage complete native map-root assets and runtime in the owned Unity project."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from validation_assemblies import stage_runtime_modules


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    project = work / 'world-unity'
    receipt = json.loads((work / 'current-island-map-root-source-manifest.json').read_bytes())
    if receipt['manifest'] != current_version(): raise ValueError('Current original map root required')
    for path, digest in receipt['inputs'].items():
        if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != digest: raise ValueError('Native root input changed: ' + path)
    roots = {'Zjcs.Official.MapRootViews', 'Zjcs.Official.MapPlayerTipDots', 'Zjcs.Offline.World.NativeMap14RootVisibility',
        'Zjcs.Offline.World.NativeMapRootPresentation'}
    runtime = ROOT / 'unity/Assets/Game/Runtime'
    for source in {ROOT / row['path'] for row in receipt['native_scripts'].values()}:
        parent = source.parent
        while parent.is_relative_to(runtime):
            definitions = list(parent.glob('*.asmdef'))
            if definitions:
                definition, = definitions; roots.add(json.loads(definition.read_bytes())['name']); break
            parent = parent.parent
    assembly = project / 'Assets/Editor/IslandNpcViewsValidation/Zjcs.Validation.IslandNpcViews.asmdef'
    definition = json.loads(assembly.read_bytes()); roots |= {r for r in definition['references'] if r.startswith('Zjcs.')}
    selected = stage_runtime_modules(project, runtime, roots)
    definition['references'] = sorted(set(definition['references']) | selected)
    assembly.write_text(json.dumps(definition, indent=2) + '\n', 'utf8', newline='\n')
    target = project / 'Assets/Official/World/Map/10/NativeRootCurrent'
    for path, digest in receipt['staged_outputs'].items():
        source = work / 'island-map-root-assets' / path
        if hashlib.sha256(source.read_bytes()).hexdigest() != digest: raise ValueError('Native root staged asset changed: ' + path)
        destination = target / path; destination.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(source, destination)
    fixture = ROOT / 'scripts/fixtures/native_map_root_lifecycle_validation.cs'
    shutil.copy2(fixture, assembly.parent / 'NativeMapRootLifecycleValidation.cs')
    shutil.copy2(ROOT / 'scripts/fixtures/map_player_tip_node_validation.cs', assembly.parent / 'MapPlayerTipNodeValidation.cs')
    print('Staged full original map-root validation:', len(selected), 'runtime modules', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
