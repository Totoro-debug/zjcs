"""Stage current NPC source assets and real model rendering in an owned project."""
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
    proof = json.loads((work / 'current-island-npc-views-source-manifest.json').read_bytes())
    if proof['manifest'] != current_version(): raise ValueError('Current original NPC source required')
    runtime = ROOT / 'unity/Assets/Game/Runtime'; roots = {'Zjcs.Offline.World.NativeMapNpcPresentation',
        'Zjcs.Offline.World.MainlinePlayerState', 'Zjcs.Offline.World.NativeMap14ClientEntities',
        'Zjcs.Offline.World.MainlineStoryPlayables', 'Zjcs.Offline.World.NativeMap14VisibilityHandlers'}
    paths = {ROOT / row['path'] for row in proof['native_scripts'].values()}
    paths |= {ROOT / row['source'] for row in proof['managed_bindings']}
    for path in paths:
        parent = path.parent
        while parent.is_relative_to(runtime):
            definitions = list(parent.glob('*.asmdef'))
            if definitions:
                definition, = definitions; roots.add(json.loads(definition.read_bytes())['name']); break
            parent = parent.parent
    selected = stage_runtime_modules(project, runtime, roots)
    # TMP's runtime initializer requires the project's existing settings. Without
    # them its editor import prompt prevents native text initialization.
    shutil.copytree(ROOT / 'unity/Assets/TextMesh Pro', project / 'Assets/TextMesh Pro', dirs_exist_ok=True)
    for relative, digest in proof['inputs'].items():
        if hashlib.sha256((ROOT / relative).read_bytes()).hexdigest() != digest:
            raise ValueError('NPC input changed: ' + relative)
    target = project / 'Assets/Official/World/Map/10/NativeNpcViewsCurrent'
    for relative, digest in proof['staged_outputs'].items():
        source = work / 'island-npc-view-assets' / relative
        if hashlib.sha256(source.read_bytes()).hexdigest() != digest: raise ValueError('NPC staged asset changed: ' + relative)
        destination = target / relative; destination.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(source, destination)
    for relative in proof['inputs']:
        if relative.startswith('unity/Assets/Official/Combat/NpcMecanim/'):
            source = ROOT / relative; destination = project / Path(relative).relative_to('unity')
            destination.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(source, destination)
    folder = project / 'Assets/Editor/IslandNpcViewsValidation'; folder.mkdir(exist_ok=True)
    shutil.copy2(ROOT / 'scripts/fixtures/island_npc_views_validation.cs', folder / 'IslandNpcViewsValidation.cs')
    shutil.copy2(ROOT / 'scripts/fixtures/native_npc_lifecycle_validation.cs', folder / 'NativeNpcLifecycleValidation.cs')
    references = selected | {'Unity.TextMeshPro', 'Unity.ugui', 'spine-unity', 'spine-csharp', 'UniTask',
        'Unity.RenderPipelines.Universal.Runtime', 'Unity.RenderPipelines.Core.Runtime'}
    (folder / 'Zjcs.Validation.IslandNpcViews.asmdef').write_text(json.dumps(dict(name='Zjcs.Validation.IslandNpcViews',
        includePlatforms=['Editor'], references=sorted(references)), indent=2) + '\n', 'utf8', newline='\n')
    print('Staged current NPC native views:', len(selected), 'runtime modules', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
