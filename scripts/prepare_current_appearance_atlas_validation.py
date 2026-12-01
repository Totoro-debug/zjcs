"""Stage only the changed atlas proxy runtime into an owned Unity project."""
import argparse
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from validation_assemblies import stage_runtime_modules


def prepare(project):
    project = project.resolve()
    assert project.parent.parent == ROOT / 'output/validation'
    marker = json.loads((project.parent / '.zjcs-validation.json').read_bytes())
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    modules = stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime',
        ['Zjcs.Official.AppearanceAtlasAssets', 'Zjcs.Offline.NativeSpine'])
    definition = project / 'Assets/Editor/ConquerorCheck.asmdef'
    assembly = json.loads(definition.read_bytes())
    assembly['references'] = sorted(set(assembly['references']) | modules | {'spine-unity', 'spine-csharp'})
    definition.write_bytes((json.dumps(assembly, indent=2) + '\n').encode())
    shutil.copy2(ROOT / 'scripts/fixtures/current_appearance_atlas_validation.cs',
                 project / 'Assets/Editor/CurrentAppearanceAtlasValidation.cs')
    print('Staged current appearance atlas runtime', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, required=True)
    prepare(parser.parse_args().project)
