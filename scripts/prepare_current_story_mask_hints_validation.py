"""Stage a real native claim-hint render and record the shared localizer binding."""
from official_source import current_version
import argparse
import hashlib
import json
import shutil
from pathlib import Path

from official_apk import ROOT


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    project = work / 'world-unity'
    relatives = ('Assets/Game/Runtime/Presentation/World/NativeStoryMaskHost.cs',
                 'Assets/Game/Runtime/Presentation/Home/HomeFeatureRuntime.FurnitureStoryHints.cs',
                 'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.StoryUI.cs',
                 'Assets/Game/Resources/StoryUI/initial-mask-hints.json',
                 'Assets/Game/Resources/StoryUI/initial-mask-hints.json.meta')
    for relative in relatives:
        shutil.copy2(ROOT / 'unity' / relative, project / relative)
    fixture = ROOT / 'scripts/fixtures/map10_story_mask_hints_validation.cs'
    editor = project / 'Assets/Editor/OpeningIslandEntryValidation'
    shutil.copy2(fixture, editor / fixture.name)
    assembly, = editor.glob('*.asmdef')
    definition = json.loads(assembly.read_bytes())
    if 'Zjcs.Official.StoryMasks' not in definition['references']:
        definition['references'].append('Zjcs.Official.StoryMasks')
    assembly.write_text(json.dumps(definition, indent=2) + '\n', encoding='utf8', newline='\n')
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    inputs = (ROOT / 'assets/reference/character-creation/initial-mask-hints-source-manifest.json',
              ROOT / 'assets/reference/official-map/story-mask-native-source-manifest.json',
              ROOT / 'assets/reference/official-map/story-mask-runtime-source-manifest.json',
              fixture, Path(__file__).resolve())
    output = ROOT / 'assets/reference/official-map/current-initial-story-mask-localization-source-manifest.json'
    output.write_text(json.dumps(dict(manifest=current_version(),
        inputs={p.relative_to(ROOT).as_posix(): sha(p) for p in inputs},
        outputs={('unity/' + relative): sha(ROOT / 'unity' / relative) for relative in relatives},
        scope='Home onboarding and the initial island share the original referenced tip translations and the existing native mask localizer. Original hint parameters and full story/window integration remain separate.'),
        ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Staged the original shared mask, selected tip texts and real native claim-hint render')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
