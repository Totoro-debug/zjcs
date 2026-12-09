"""Stage the full camera-drag graph probe in an owned island validation project."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
from official_source import ROOT
from prepare_story_map_front_validation import prepare as prepare_front


def prepare(work):
    prepare_front(work)
    project = work.resolve() / 'world-unity'
    editor = project / 'Assets/Editor/OpeningIslandEntryValidation'
    fixture = editor / 'OpeningIslandEntryValidation.cs'
    text = fixture.read_text('utf8')
    marker = 'Debug.Log("FIRST_BATTLE_GRAPH_FINISH_PASSED placement=" + collectPlacement);'
    if text.count(marker) != 1:
        raise ValueError('Review changed first-battle fixture before adding camera drag flow')
    text = text.replace(marker, marker + '\n                    yield return StoryCameraDragRuntimeValidation.Check(runtime);')
    close = 'reopened.Close(); yield return null; yield return null;'
    if text.count(close) != 1:
        raise ValueError('Review changed island reload fixture before checking camera guide persistence')
    text = text.replace(close, 'StoryCameraDragRuntimeValidation.VerifyRestored(reopened);\n            ' + close)
    reopen = 'reopened.Begin(10, slot, saves, canvas.transform, reopenedModel, reopenedName, null);'
    if text.count(reopen) != 1:
        raise ValueError('Review changed reload entry before isolating completed-story restoration')
    # This probe restores completed FirstBattle/DragCameraGuide state. Starting
    # a different island story belongs to that story's own end-to-end check.
    text = text.replace(reopen, 'reopened.AutoStartPaused = true;\n            ' + reopen)
    fixture.write_text(text, 'utf8')
    shutil.copy2(ROOT / 'scripts/fixtures/story_camera_drag_runtime_validation.cs', editor / 'StoryCameraDragRuntimeValidation.cs')
    resources = json.loads((ROOT / 'assets/reference/official-map/story-camera-drag-assets-source-manifest.json').read_bytes())
    for relative, digest in resources['installed'].items():
        source = ROOT / relative
        if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
            raise ValueError('Installed native drag resource changed: ' + relative)
        target = project / Path(relative).relative_to('unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    sources = ['Assets/Game/Runtime/Official/StoryMasks/DragGuide.cs',
        'Assets/Game/Runtime/Official/StoryMasks/GuideCameraDragPanel.cs',
        'Assets/Game/Runtime/Official/StoryMasks/Zjcs.Official.StoryMasks.asmdef',
        'Assets/Game/Runtime/Presentation/World/NativeMapModelLease.cs',
        'Assets/Game/Runtime/Presentation/World/StoryCameraDragSession.cs']
    sources.extend('Assets/Game/Runtime/Presentation/World/Mainline/' + name for name in (
        'OfficialMainlineMapRuntime.StoryCameraDrag.cs', 'OfficialMainlineMapRuntime.Story.cs',
        'OfficialMainlineMapRuntime.NativeCamera.cs', 'OfficialMainlineMapRuntime.StoryAdapter.cs'))
    for relative in sources:
        for suffix in ('', '.meta'):
            source = Path(str(ROOT / 'unity' / relative) + suffix)
            target = Path(str(project / relative) + suffix)
            shutil.copy2(source, target)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    prepare(parser.parse_args().workspace)
