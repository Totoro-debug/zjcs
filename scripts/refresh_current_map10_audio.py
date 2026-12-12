"""Refresh installed Map10 media only, preserving each existing audio format."""
from official_source import current_version
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import wave

from bind_current_handin_shared_audio import vorbis_format
from map14_audio_source import AudioSource, sha
from official_apk import ROOT
from prepare_character_creation_opening_audio import read_field
from prepare_unity_map14_audio import fields


def wav_format(path):
    with wave.open(str(path), 'rb') as audio:
        return dict(channels=audio.getnchannels(), sample_rate=audio.getframerate(),
                    sample_width=audio.getsampwidth(), compression=audio.getcomptype())


def refresh(work):
    work = work.resolve()
    if not work.is_relative_to(ROOT / 'output/validation') or work == ROOT / 'output/validation':
        raise ValueError('Use an isolated validation directory')
    work.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(ROOT / '.tools/audio-encoding/python'))
    import soundfile as sf
    config_path = ROOT / 'unity/Assets/StreamingAssets/Map10Audio/map10-audio.json'
    config_raw = config_path.read_bytes()
    config = json.loads(config_raw)
    if config['mapClassId'] != 10:
        raise ValueError('Unexpected existing audio mapping')
    pending, prior, outputs, bindings = {}, {}, [], []
    decoder = ROOT / '.tools/vgmstream/vgmstream-cli.exe'
    with AudioSource(expected_version=current_version(), work_directory=work) as source:
        for entry in config['events']:
            if len(entry['files']) != 1:
                raise ValueError('Preserve multi-file playback before conversion')
            file = entry['files'][0]
            target = (ROOT / 'unity/Assets/StreamingAssets' / file['path']).resolve()
            if not target.is_relative_to(config_path.parent) or not target.is_file():
                raise ValueError('Refresh existing Map10 files only')
            event_id, banks = source.load_event(entry['eventKey'])
            action_ids = [value for name, value, _ in fields(source.by_id[event_id][0]) if name == 'ulActionID']
            action_id, = action_ids
            action = source.by_id[action_id][0]
            sound_id = read_field(action, 'idExt')
            sound = source.by_id[sound_id][0]
            if read_field(action, 'ulActionType') != 1027 or read_field(sound, 'eHircType') != 2:
                raise ValueError('Recover current playback graph before selecting media')
            media_id = read_field(sound, 'sourceID')
            media, origins = source.media(media_id)
            wem, wav = work / (str(media_id) + '.wem'), work / (str(media_id) + '.wav')
            wem.write_bytes(media)
            subprocess.run([str(decoder), '-o', str(wav), str(wem)], cwd=work,
                check=True, capture_output=True, timeout=45,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            old = target.read_bytes()
            prior[target] = sha(old)
            if target.suffix == '.wav' and file['audioType'] == 'WAV':
                before, after = wav_format(target), wav_format(wav)
                content = wav.read_bytes()
            elif target.suffix == '.ogg' and file['audioType'] == 'OGGVORBIS':
                samples, rate = sf.read(wav, dtype='float32', always_2d=True)
                staged = work / (str(media_id) + '.ogg')
                # Bound native encoder writes for long background tracks.
                with sf.SoundFile(staged, mode='w', samplerate=rate, channels=samples.shape[1],
                                  format='OGG', subtype='VORBIS') as encoded:
                    for offset in range(0, len(samples), 4096):
                        encoded.write(samples[offset:offset + 4096])
                content = staged.read_bytes()
                before, after = vorbis_format(old), vorbis_format(content)
            else:
                raise ValueError('Unsupported existing Map10 audio format')
            if before != after:
                raise ValueError('Changed audio format requires validation: ' + file['path'])
            if content != old:
                pending[target] = content
            name = target.relative_to(ROOT).as_posix()
            outputs.append(dict(path=name, sha256=sha(content)))
            meta = Path(str(target) + '.meta')
            metadata = meta.read_bytes()
            prior[meta] = sha(metadata)
            guid, = re.findall(rb'^guid: ([0-9a-f]{32})\r?$', metadata, re.M)
            outputs.append(dict(path=name + '.meta', sha256=sha(metadata)))
            bindings.append(dict(event=entry['eventKey'], event_id=event_id, action_id=action_id,
                sound_id=sound_id, media_id=media_id, media_sha256=sha(media), media_sources=origins,
                banks=banks, action_fields=fields(action), sound_fields=fields(sound),
                path=name, previous_sha256=sha(old), sha256=sha(content), guid=guid.decode(),
                previous_format=before, format=after))
            print('Staged', entry['eventKey'], 'changed=' + str(content != old), flush=True)
        # Preserve all existing event/file/playable bindings and text layout.
        old_token = ('"manifest":"' + config['manifest'] + '"').encode()
        new_token = ('"manifest":"' + source.selected.version + '"').encode()
        if config_raw.count(old_token) != 1:
            raise ValueError('Review existing Map10 mapping layout')
        content = config_raw.replace(old_token, new_token)
        prior[config_path] = sha(config_raw)
        pending[config_path] = content
        outputs.append(dict(path=config_path.relative_to(ROOT).as_posix(), sha256=sha(content)))
        used = set(source.bank_sources)
        used.update(origin['package'] for row in bindings for origin in row['media_sources'])
        tools = [Path(__file__).resolve(), decoder, Path(sf.__file__),
                 ROOT / 'scripts/map14_audio_source.py', ROOT / 'scripts/bind_current_handin_shared_audio.py',
                 *sorted((ROOT / '.tools/audio-encoding/python/_soundfile_data').glob('*.dll'))]
        proof = dict(manifest=source.selected.version, apk_sha256=source.selected.apk_sha256,
            tools={p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in tools},
            packages={name: source.receipts()[name] for name in sorted(used)},
            encoder=dict(soundfile=sf.__version__, libsndfile=sf.__libsndfile_version__, vorbis_write_frames=4096),
            bindings=bindings, outputs=outputs,
            format_comparison=dict(existing_container_channels_rate_and_codec_preserved=True,
                                   importer_and_guid_bytes_preserved=True),
            operation='Existing Map10 mapping selects all conversion inputs. Resolve current original '
                'event/action/sound/media, decode full WEM and retain each existing WAV or Vorbis format. '
                'Keep the established direct-media conversion boundary; mixer/playback rules have separate provenance. '
                'No unused media converted; only the audio mapping manifest value changes.')
    for path, expected in prior.items():
        if sha(path.read_bytes()) != expected:
            raise ValueError('Concurrent Map10 audio edit: ' + str(path))
    for path, content in pending.items():
        path.write_bytes(content)
    receipt = ROOT / 'assets/reference/official-map/current-map10-audio-source-manifest.json'
    receipt.write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Refreshed', len(bindings), 'existing Map10 audio bindings;', len(pending) - 1, 'changed clips.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    refresh(parser.parse_args().work)
