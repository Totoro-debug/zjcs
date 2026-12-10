"""Check the actual task-claim and task-tracing story graphs after island entry."""
import argparse
import json
from pathlib import Path
import shutil
from official_apk import ROOT
from prepare_map10_native_windows_validation import prepare as prepare_windows
from prepare_opening_island_entry_validation import prepare as prepare_entry
from validation_assemblies import stage_runtime_modules


def prepare(work):
    if not (work / 'world-unity/Assets/Editor/OpeningIslandEntryValidation').is_dir():
        prepare_entry(work)
    prepare_windows(work)
    project = work / 'world-unity'
    stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', ['Zjcs.Presentation.World'])
    folder = project / 'Assets/Editor/OpeningIslandEntryValidation'
    shutil.copy2(ROOT / 'scripts/fixtures/map10_task_story_validation.cs', folder / 'Map10TaskStoryValidation.cs')
    assembly = folder / 'OpeningIslandEntryValidation.asmdef'
    definition = json.loads(assembly.read_bytes())
    definition['references'] = sorted(set(definition['references']) | {'Zjcs.Official.MapTracking'})
    assembly.write_text(json.dumps(definition), 'utf8')
    text_path = ROOT / 'unity/Assets/Game/Resources/Home/home-mainline-task-data.json'
    target = project / 'Assets/Game/Resources/Home/home-mainline-task-data.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(text_path, target)
    entry = folder / 'OpeningIslandEntryValidation.cs'
    text = entry.read_text('utf8')
    marker = 'yield return Map10NativeWindowsValidation.CheckAfterStory(runtime);'
    if text.count(marker) != 1:
        raise ValueError('Review the completed first-battle and drag-guide checkpoint')
    text = text.replace(marker, marker + '\n                    yield return Map10TaskStoryValidation.Check(runtime);')
    marker = 'StoryCameraDragRuntimeValidation.VerifyRestored(reopened);'
    if text.count(marker) != 1:
        raise ValueError('Review the reopened island checkpoint')
    text = text.replace(marker, marker + '\n            Map10TaskStoryValidation.VerifyRestored(reopened);')
    entry.write_text(text, 'utf8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    prepare(parser.parse_args().workspace.resolve())
