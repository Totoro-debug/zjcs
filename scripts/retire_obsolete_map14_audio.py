"""Remove unreferenced legacy Map14 Vorbis copies superseded by installed PCM."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from map14_audio_source import sha
from official_apk import ROOT
from official_source import OfficialSource


def retire(work):
    work = work.resolve()
    if not work.is_relative_to(ROOT / 'output/validation') or work == ROOT / 'output/validation':
        raise ValueError('Use an isolated validation directory')
    work.mkdir(parents=True, exist_ok=True)
    source = OfficialSource()
    base = ROOT / 'unity/Assets/Official/World/Map/14/Resources/Map14/Audio'
    receipt = ROOT / 'assets/reference/official-map/current-existing-map-audio-source-manifest.json'
    current_raw = receipt.read_bytes()
    current = json.loads(current_raw)
    if current['manifest'] != source.version or current['apk_sha256'] != source.apk_sha256:
        raise ValueError('Map14 PCM does not use the selected source')
    installed = {row['path']: row['sha256'] for row in current['outputs']}
    voice_receipt = ROOT / 'assets/reference/official-map/map14-dialogue-audio-source-manifest.json'
    music_receipt = ROOT / 'assets/reference/official-map/map14-audio-source-manifest.json'
    voices = json.loads(voice_receipt.read_bytes())
    old_media = {row['media_id']: row for row in voices['inputs']['resources'].values()}
    old_music = json.loads(music_receipt.read_bytes())['inputs']['media']
    mapping_path = base / 'voices.json'
    music_path = base / 'bgm.json'
    mapping, music = json.loads(mapping_path.read_bytes()), json.loads(music_path.read_bytes())
    if mapping['manifest'] != source.version or music['manifest'] != source.version:
        raise ValueError('Audio configuration uses an older source')
    if music['clip'] != 'Map14/Audio/Map14BgmPcm' or len(mapping['events']) != 400:
        raise ValueError('Preserve the actual installed PCM selection')
    paths = sorted((base / 'Voices').glob('*.ogg')) + [base / 'Map14Bgm.ogg']
    if len(paths) != 401:
        raise ValueError('Review changed obsolete audio scope')
    removed, replacements = [], []
    for path in paths:
        if path.parent == base:
            original_sha = old_music['sha256']
            replacement = base / 'Map14BgmPcm.wav'
        else:
            original_sha = old_media[int(path.stem)]['sha256']
            replacement = base / 'VoicesPcm' / (path.stem + '.wav')
            if not any(row['clip'] == 'Map14/Audio/VoicesPcm/' + path.stem for row in mapping['events']):
                raise ValueError('Legacy clip has no current configured replacement')
        name = replacement.relative_to(ROOT).as_posix()
        if sha(path.read_bytes()) != original_sha or sha(replacement.read_bytes()) != installed[name]:
            raise ValueError('Audio payload changed before retirement')
        meta = Path(str(path) + '.meta')
        guid, = re.findall(rb'^guid: ([0-9a-f]{32})\r?$', meta.read_bytes(), re.M)
        removed.append(dict(path=path.relative_to(ROOT).as_posix(), sha256=original_sha,
                            meta_sha256=sha(meta.read_bytes()), guid=guid.decode(), replacement=name))
        replacements.append(dict(path=name, sha256=installed[name]))
    pattern = work / 'obsolete-audio-guids.txt'
    pattern.write_text('\n'.join(row['guid'] for row in removed) + '\n', encoding='ascii')
    globs = [item for ext in ('cs', 'json', 'prefab', 'asset', 'unity', 'mat', 'anim', 'controller',
                              'overrideController', 'playable', 'txt') for item in ('-g', '*.' + ext)]
    references = subprocess.run(['rg', '-l', '-F', '-f', str(pattern), 'unity/Assets', *globs],
                                cwd=ROOT, capture_output=True)
    if references.returncode != 1 or references.stdout:
        raise ValueError('Legacy audio GUID is referenced: ' + references.stdout.decode('utf-8'))
    old_paths = subprocess.run(['rg', '-l', r'Map14/Audio/Voices/|Map14/Audio/Map14Bgm[".]',
        'unity/Assets', *globs], cwd=ROOT, capture_output=True)
    if old_paths.returncode != 1 or old_paths.stdout:
        raise ValueError('Legacy audio resource path is referenced: ' + old_paths.stdout.decode('utf-8'))
    dependencies = [receipt, voice_receipt, music_receipt, mapping_path, music_path,
        ROOT / 'unity/Assets/Game/Runtime/Presentation/World/OfficialMap11MusicPlayer.cs',
        ROOT / 'unity/Assets/Game/Runtime/Presentation/World/OfficialMap11StoryAudioPlayer.cs']
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator=dict(path=Path(__file__).resolve().relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        dependencies=[dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(path.read_bytes())) for path in dependencies],
        removed=removed, outputs=replacements,
        reference_search=dict(guids_referenced=False, legacy_resource_paths_referenced=False,
                              serialized_file_extensions=globs[1::2]),
        operation='Retire only legacy Vorbis copies superseded by configured current PCM. '
            'Current PCM payloads and loading paths are preserved. No unused audio converted or backed up.')
    # Final payload checks precede individual non-recursive deletions.
    for row in removed:
        path = (ROOT / row['path']).resolve()
        if not path.is_relative_to(base.resolve()) or sha(path.read_bytes()) != row['sha256']:
            raise ValueError('Legacy audio changed during reference search')
        if sha(Path(str(path) + '.meta').read_bytes()) != row['meta_sha256']:
            raise ValueError('Legacy audio metadata changed during reference search')
    for row in replacements + proof['dependencies']:
        if sha((ROOT / row['path']).read_bytes()) != row['sha256']:
            raise ValueError('Audio retirement dependency changed')
    for row in removed:
        path = ROOT / row['path']
        path.unlink()
        Path(str(path) + '.meta').unlink()
    directory = base / 'Voices'
    if not any(directory.iterdir()):
        folder_meta = Path(str(directory) + '.meta')
        proof['removed_empty_folder'] = dict(path=directory.relative_to(ROOT).as_posix(),
                                            meta_sha256=sha(folder_meta.read_bytes()))
        directory.rmdir()
        folder_meta.unlink()
    destination = ROOT / 'assets/reference/official-map/current-obsolete-map14-audio-source-manifest.json'
    destination.write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Retired', len(removed), 'unreferenced legacy audio copies; current PCM retained.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    retire(parser.parse_args().work)
