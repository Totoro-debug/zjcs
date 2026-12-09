"""Stage actual current island popup/container restoration and native waits."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import uuid
from official_apk import ROOT
from prepare_map10_native_audio_validation import prepare as prepare_audio
from prepare_map10_native_windows import build

SOURCES = [
    'Assets/Game/Runtime/Offline/StoryUI/NativeStoryWindowBindings.cs',
    'Assets/Game/Runtime/Offline/StoryUI/NativeStoryWindowFactoryHost.cs',
    'Assets/Game/Runtime/Official/World/Map13MiniMapWindows/WindowMask.cs']


def prepare(work):
    prepare_audio(work)
    build(work)
    project = work / 'world-unity'
    folder = project / 'Assets/Editor/OpeningIslandEntryValidation'
    shutil.copy2(ROOT / 'scripts/fixtures/map10_native_windows_validation.cs', folder / 'Map10NativeWindowsValidation.cs')
    entry = folder / 'OpeningIslandEntryValidation.cs'
    text = entry.read_text('utf8')
    marker = '            Debug.Log("Opening island: creating isolated character");'
    if text.count(marker) != 1:
        raise ValueError('Review changed island entry before adding source container exercise')
    text = text.replace(marker, '            yield return Map10NativeWindowsValidation.Check();\n' + marker)
    # The entry observer exits immediately; persist its diagnostic before the
    # native logger can be interrupted by that exit.
    text = text.replace('            failure ??= message;', '            failure ??= message;\n'
        '            File.AppendAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "native-window-error.txt"), message + "\\n" + stack + "\\n");')
    entry.write_text(text, 'utf8')
    assembly = folder / 'OpeningIslandEntryValidation.asmdef'
    definition = json.loads(assembly.read_bytes())
    definition['references'] = sorted(set(definition['references']) | {
        'Zjcs.Offline.StoryUI', 'Zjcs.Official.WindowContainers', 'Zjcs.Official.WindowOperations',
        'Zjcs.Official.World.Map13MiniMapWindows', 'Zjcs.Official.StoryMasks', 'UniTask'})
    assembly.write_text(json.dumps(definition), 'utf8')
    inputs = []
    for relative in SOURCES:
        source = ROOT / 'unity' / relative
        meta = Path(str(source) + '.meta')
        if not meta.exists():
            meta.write_bytes(('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL,
                'zjcs:map10-native-windows:' + relative).hex + '\n').encode())
        for original in (source, meta):
            target = project / original.relative_to(ROOT / 'unity')
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(original, target)
            inputs.append(dict(path=original.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(original.read_bytes()).hexdigest()))
    for relative in ('Assets/Game/Runtime/Official/WindowContainers', 'Assets/Game/Runtime/Official/WindowOperations',
        'Assets/Game/Runtime/Official/World/Map13MiniMapWindows', 'Assets/Game/Runtime/Offline/StoryUI'):
        shutil.copytree(ROOT / 'unity' / relative, project / relative, dirs_exist_ok=True)
    target = project / 'Assets/Game/Resources/Map10/Windows/window-bindings.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(work / 'map10-native-windows/bindings.json', target)
    validation = dict(inputs=inputs, payload_sha256=hashlib.sha256(target.read_bytes()).hexdigest())
    (work / 'map10-native-windows/validation-inputs.json').write_bytes((json.dumps(validation, indent=2) + '\n').encode())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace.resolve())
