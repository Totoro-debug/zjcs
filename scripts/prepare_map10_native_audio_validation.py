"""Stage real island entry/drag and original native music/voice checks."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from official_apk import ROOT
from prepare_story_camera_drag_validation import prepare as prepare_drag


def prepare(work):
    prepare_drag(work)
    project = work / 'world-unity'
    folder = project / 'Assets/Editor/OpeningIslandEntryValidation'
    shutil.copy2(ROOT / 'scripts/fixtures/map10_native_audio_validation.cs', folder / 'Map10NativeAudioValidation.cs')
    entry = folder / 'OpeningIslandEntryValidation.cs'
    text = entry.read_text('utf8')
    marker = '                VerifyFirstBattleRegionGate(runtime);'
    close = '                runtime.Close(); yield return null; yield return null;'
    if text.count(marker) != 1 or text.count(close) != 1:
        raise ValueError('Review changed island entry check points')
    text = text.replace(marker, marker + '\n                yield return Map10NativeAudioValidation.CheckEntry(runtime);')
    text = text.replace(close, close + '\n                yield return Map10NativeAudioValidation.CheckClosed();')
    for marker, method in [('Debug.Log("FIRST_BATTLE_GRAPH_START_BUTTON_PASSED");', 'CheckBattle'),
        ('Debug.Log("FIRST_BATTLE_GRAPH_RESULT_PASSED");', 'CheckReturnedMusic')]:
        if text.count(marker) != 1:
            raise ValueError('Review changed island battle music check point')
        text = text.replace(marker, marker + '\n                    Map10NativeAudioValidation.' + method + '();')
    entry.write_text(text, 'utf8')
    assembly = folder / 'OpeningIslandEntryValidation.asmdef'
    definition = json.loads(assembly.read_bytes())
    definition['references'] = sorted(set(definition['references']) | {
        'AK.Wwise.Unity.API', 'Zjcs.Official.BattleBgm', 'Zjcs.Official.ProfessionUI', 'Zjcs.Offline.BattleNativePlayables'})
    assembly.write_text(json.dumps(definition), 'utf8')
    runtime = ROOT / 'unity/Assets/Game/Runtime'
    names = ['Offline/BattleNativePlayables/OfflineWorldWwiseAudio.cs',
        'Offline/BattleNativePlayables/OfflineBattleWwiseSoundHost.cs',
        'Offline/BattleNativePlayables/OfflineBattleWwiseSoundHost.Packages.cs',
        'Presentation/World/Mainline/OfficialMainlineMapRuntime.Audio.cs',
        'Presentation/World/Mainline/OfficialMainlineMapRuntime.Dialogue.cs']
    for name in names:
        for suffix in ('', '.meta'):
            source = Path(str(runtime / name) + suffix)
            target = project / source.relative_to(ROOT / 'unity')
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    proof = json.loads((ROOT / 'assets/reference/official-map/map10-native-audio-source-manifest.json').read_bytes())
    for row in proof['outputs']:
        source = ROOT / row['path']
        if hashlib.sha256(source.read_bytes()).hexdigest() != row['sha256']:
            raise ValueError('Native island sound input changed: ' + row['path'])
        target = project / source.relative_to(ROOT / 'unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    for relative in ('Assets/Official/Combat/NativeSound/Packages',
        'Assets/Official/Combat/NativeSound/Resources/Combat/Wwise'):
        shutil.copytree(ROOT / 'unity' / relative, project / relative, dirs_exist_ok=True)
    for name in ('OfficialBattleWwisePackageBuild.cs', 'OfficialBattleWwisePackageBuild.Map10.cs'):
        shutil.copy2(ROOT / 'unity/Assets/Game/Editor/BattleSounds' / name, folder / name)
    for relative in ('official-source.json',
        'assets/reference/battle-animation/windows-sound-runtime-source-manifest.json',
        'assets/reference/battle-animation/windows-sound-routing-source-manifest.json',
        'assets/reference/battle-animation/current-sound-packages-source-manifest.json',
        'assets/reference/official-map/map10-native-audio-source-manifest.json'):
        target = work / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        source = ROOT / relative
        if source.is_file():
            shutil.copy2(source, target)
        else:
            # Older sound package tooling still needs the retired base receipt
            # to compare the fixed current complete package set. Keep the
            # historical input inside this validation workspace only.
            if relative != 'assets/reference/battle-animation/windows-sound-runtime-source-manifest.json':
                raise FileNotFoundError(source)
            removed = subprocess.run(['git', 'log', '-1', '--diff-filter=D', '--format=%H', '--', relative],
                cwd=ROOT, check=True, capture_output=True, text=True, encoding='utf8').stdout.strip()
            if not removed:
                raise FileNotFoundError(source)
            parent = subprocess.run(['git', 'rev-parse', removed + '^'], cwd=ROOT, check=True,
                capture_output=True, text=True, encoding='utf8').stdout.strip()
            payload = subprocess.run(['git', 'show', parent + ':' + relative], cwd=ROOT, check=True,
                capture_output=True).stdout
            target.write_bytes(payload)
    # Build validation resolves receipt outputs relative to this owned root.
    target = work / CATALOG_RELATIVE
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / CATALOG_RELATIVE, target)


CATALOG_RELATIVE = 'unity/Assets/Official/World/Map/10/Resources/Map10/Audio/native-sound.json'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    prepare(parser.parse_args().workspace.resolve())
