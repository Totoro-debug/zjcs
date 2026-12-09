"""Stage the exact chick-run sequence with the native island regression."""
import argparse
import json
from pathlib import Path
import shutil
from official_apk import ROOT
from prepare_map10_native_windows_validation import prepare as prepare_windows


def prepare(work):
    prepare_windows(work)
    folder = work / 'world-unity/Assets/Editor/OpeningIslandEntryValidation'
    shutil.copy2(ROOT / 'scripts/fixtures/map10_chick_run_playable_validation.cs', folder / 'Map10ChickRunPlayableValidation.cs')
    shutil.copy2(ROOT / 'scripts/fixtures/map10_chick_model_validation.cs', folder / 'Map10ChickModelValidation.cs')
    target = work / 'world-unity/Assets/Game/Resources/Map10/NativeStoryPlayables'
    source = ROOT / 'unity/Assets/Game/Resources/Map10/NativeStoryPlayables'
    shutil.copytree(source, target, dirs_exist_ok=True)
    shutil.copy2(Path(str(source) + '.meta'), Path(str(target) + '.meta'))
    assembly = folder / 'OpeningIslandEntryValidation.asmdef'
    config = json.loads(assembly.read_bytes())
    config['references'] = sorted(set(config['references']) | {'Zjcs.Official.StoryAnimation',
        'Zjcs.Official.StoryPlayables', 'Zjcs.Official.StoryPlayableManager', 'Zjcs.Offline.World.MainlineStoryPlayables',
        'Zjcs.Official.EntityViews', 'Zjcs.Official.StorySourceFade', 'Zjcs.Offline.NativeSpine', 'spine-unity', 'spine-csharp',
        'Unity.RenderPipelines.Universal.Runtime', 'Unity.RenderPipelines.Core.Runtime'})
    assembly.write_text(json.dumps(config), 'utf8')
    entry = folder / 'OpeningIslandEntryValidation.cs'
    text = entry.read_text('utf8')
    marker = 'yield return Map10NativeWindowsValidation.Check();'
    if text.count(marker) != 1:
        raise ValueError('Review changed native window regression entry')
    text = text.replace(marker, marker + '\n            yield return Map10ChickRunPlayableValidation.Check();\n            yield return Map10ChickModelValidation.Check();')
    entry.write_text(text, 'utf8')
    # Other scenarios may have staged their fixtures in this reused project.
    # Keep the dependency closure, including their existing editor references.
    rescue = folder / 'Map10SavingChickValidation.cs'
    if rescue.exists():
        config['references'] = sorted(set(config['references']) | {'Zjcs.Offline.HomeExperienceUI', 'Zjcs.Official.HomeExperienceRules'})
        assembly.write_text(json.dumps(config), 'utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    prepare(parser.parse_args().workspace.resolve())
