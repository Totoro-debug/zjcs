"""Stage the real native character lifecycle check in an owned Unity project."""
import argparse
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
    assembly = project / 'Assets/Editor/IslandNpcViewsValidation/Zjcs.Validation.IslandNpcViews.asmdef'
    assembly.parent.mkdir(parents=True, exist_ok=True)
    definition = json.loads(assembly.read_bytes()) if assembly.is_file() else dict(
        name='Zjcs.Validation.IslandNpcViews', includePlatforms=['Editor'], references=[])
    roots = set(definition['references']) | {'Zjcs.Offline.World.NativeMapCharacterPresentation',
        'Zjcs.Offline.World.NativeMap14ClientComponents',
        'Zjcs.Offline.World.MainlinePlayerState', 'Zjcs.Official.MapRootViews', 'Zjcs.Official.EntityClientComponents'}
    selected = stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', roots)
    definition['references'] = sorted(set(definition['references']) | selected | {
        'Unity.RenderPipelines.Core.Runtime', 'Unity.RenderPipelines.Universal.Runtime',
        'Unity.TextMeshPro', 'Unity.ugui', 'spine-unity', 'spine-csharp', 'UniTask'})
    assembly.write_text(json.dumps(definition, indent=2) + '\n', 'utf8', newline='\n')
    source = ROOT / 'unity'
    for relative in ('Assets/Official/World/Map/14/SharedConfig', 'Assets/Official/World/Map/14/SharedRoot',
            'Assets/Official/World/Map/14/SharedRuntime', 'Assets/Official/World/Map/14/SharedSerialization',
            'Assets/Official/World/Shared/SharedWorldDataCurrent', 'Assets/Official/World/Shared/SharedWorldConfiguration',
            'Assets/Official/World/Shared/SharedClientConfiguration', 'Assets/Official/World/Shared/SharedMapConfiguration',
            'Assets/Official/World/Map/10/NativeRootCurrent', 'Assets/Spine/Runtime', 'Assets/TextMesh Pro', 'Packages'):
        shutil.copytree(source / relative, project / relative, dirs_exist_ok=True)
    for relative in ('Assets/Game/Resources/Map14/Native/shared-assembly-catalog.asset',
                     'Assets/StreamingAssets/PartnerNpcShared/Config/Binary/level_prop.g.bytes'):
        target = project / relative; target.parent.mkdir(parents=True, exist_ok=True)
        for suffix in ('', '.meta'): shutil.copy2(source / (relative + suffix), project / (relative + suffix))
    settings = project / 'ProjectSettings'; settings.mkdir(exist_ok=True)
    for name in ('ProjectVersion.txt', 'ProjectSettings.asset', 'TagManager.asset'):
        shutil.copy2(source / 'ProjectSettings' / name, settings / name)
    shutil.copy2(ROOT / 'scripts/fixtures/native_map_character_validation.cs', assembly.parent / 'NativeMapCharacterValidation.cs')
    print('Staged native character validation:', len(selected), 'runtime modules', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
