"""Refresh only the two installed shared hand-in Vorbis clips and their hashes."""
import argparse
import json
from pathlib import Path
import re
import struct
import subprocess
import sys

from bind_current_existing_native_audio import recover_changed_event
from map14_audio_source import sha
from official_apk import ROOT
from official_bundle_reader import OfficialBundleReader
from prepare_character_creation_opening_audio import parse_pck


def vorbis_format(raw):
    offset = raw.index(b'\x01vorbis')
    version, channels, rate, maximum, nominal, minimum = struct.unpack_from('<IBIiii', raw, offset + 7)
    return dict(version=version, channels=channels, sample_rate=rate,
                maximum_bitrate=maximum, nominal_bitrate=nominal, minimum_bitrate=minimum)


def catalog_bytes(name, catalog):
    baseline = subprocess.run(['git', 'show', 'HEAD:' + name], cwd=ROOT,
                              check=True, capture_output=True).stdout
    compact = baseline.count(b'\n') <= 1
    options = dict(ensure_ascii=False, separators=(',', ':')) if compact else dict(ensure_ascii=False, indent=2)
    ending = '\n' if baseline.endswith(b'\n') else ''
    normalized = baseline.replace(b'\r\n', b'\n')
    if (json.dumps(json.loads(baseline), **options) + ending).encode('utf-8') != normalized:
        raise ValueError('Preserve unsupported catalog text layout separately: ' + name)
    return (json.dumps(catalog, **options) + ending).encode('utf-8')


def bind(work):
    work = work.resolve()
    if not work.is_relative_to(ROOT / 'output/validation') or work == ROOT / 'output/validation':
        raise ValueError('Use an isolated validation directory')
    sys.path.insert(0, str(ROOT / '.tools/audio-encoding/python'))
    import soundfile as sf
    names = ['unity/Assets/Official/World/Map/14/UI/HandIn/handin-ui.json',
             'unity/Assets/Game/Resources/Map14/UI/HandIn/catalog.json',
             'unity/Assets/Game/Resources/Commerce/commerce-runtime.json',
             'unity/Assets/Official/Commerce/source-manifest.json']
    inputs = {name: (ROOT / name).read_bytes() for name in names}
    catalogs = {name: json.loads(raw) for name, raw in inputs.items()}
    original = catalogs[names[0]]
    native_path = ROOT / 'assets/reference/current-existing-native-audio-source-manifest.json'
    native_raw = native_path.read_bytes()
    native = json.loads(native_raw)
    pending, prior, outputs, bindings = {}, {}, [], []
    package_name = 'wwisebnk_assets_wwisedata_android_minimum_pck.rawfile'
    with OfficialBundleReader() as reader:
        package = reader.read('WwiseBnk', package_name)
        if native['manifest'] != reader.source.version or native['apk_sha256'] != reader.source.apk_sha256:
            raise ValueError('Current native sound identity differs')
        for name, row in original['audio'].items():
            row = dict(row)
            candidates = [entry for module in native['modules'] for entry in module['bindings']
                          if entry['event'] == name and entry['package'] == package_name]
            identities = {(entry['event_id'], entry['media_id'], entry['bank_id'], entry['bank_sha256']) for entry in candidates}
            (event_id, media_id, bank_id, expected_bank_sha), = identities
            bank_raw, = [package.data[offset:offset + size] for key, _, size, offset, _ in parse_pck(package.data)[0] if key == bank_id]
            if sha(bank_raw) != expected_bank_sha:
                raise ValueError('Current original bank differs')
            playback = recover_changed_event(work, bank_id, bank_raw, event_id, media_id)
            wav, = (work / 'changed-events' / str(bank_id) / str(event_id)).glob('*.wav')
            path = ROOT / 'unity' / row['unityAssetPath']
            old_raw = path.read_bytes()
            if sha(old_raw) != row['sha256']:
                raise ValueError('Installed Vorbis differs from catalog: ' + str(path))
            prior[path] = sha(old_raw)
            old_format = vorbis_format(old_raw)
            samples, rate = sf.read(wav, dtype='float32', always_2d=True)
            staged = work / (name + '.ogg')
            sf.write(staged, samples, rate, format='OGG', subtype='VORBIS')
            encoded = staged.read_bytes()
            new_format = vorbis_format(encoded)
            if old_format != new_format:
                raise ValueError('Changed Vorbis format requires separate validation: ' + name)
            pending[path] = encoded
            meta = Path(str(path) + '.meta')
            metadata = meta.read_bytes()
            prior[meta] = sha(metadata)
            guid, = re.findall(rb'^guid: ([0-9a-f]{32})\r?$', metadata, re.M)
            outputs.extend([dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(encoded), guid=guid.decode()),
                            dict(path=meta.relative_to(ROOT).as_posix(), sha256=sha(metadata))])
            new_sha = sha(encoded)
            txtp_sha = sha(playback['txtp'].encode('utf-8'))
            # Equip_Back shares an old hash but owns a separate installed file.
            for catalog in (catalogs[names[0]], catalogs[names[1]]):
                item = catalog['audio'][name]
                if item['sha256'] != row['sha256'] or item['unityAssetPath'] != row['unityAssetPath']:
                    raise ValueError('Shared hand-in binding differs')
                item.update(sha256=new_sha, txtp_sha256=txtp_sha)
            runtime_item, = [item for item in catalogs[names[2]]['audio'] if item['eventName'] == name]
            if runtime_item['sha256'] != row['sha256'] or runtime_item['file'] != path.name:
                raise ValueError('Commerce audio binding differs')
            runtime_item['sha256'] = new_sha
            manifest_item = catalogs[names[3]]['runtime_resources'][row['uri']]
            if manifest_item['sha256'] != row['sha256'] or manifest_item['output'] != row['unityAssetPath']:
                raise ValueError('Commerce audio manifest differs')
            manifest_item['sha256'] = new_sha
            manifest_item['source'].update(sha256=new_sha, txtp_sha256=txtp_sha)
            bindings.append(dict(event=name, event_id=event_id, media_id=media_id, bank_id=bank_id,
                bank_sha256=sha(bank_raw), current_playback=playback, previous_sha256=sha(old_raw),
                sha256=new_sha, vorbis_format=new_format))
        for name, catalog in catalogs.items():
            content = catalog_bytes(name, catalog)
            path = ROOT / name
            prior[path] = sha(inputs[name])
            pending[path] = content
            outputs.append(dict(path=name, sha256=sha(content)))
        tools = [Path(__file__).resolve(), ROOT / 'scripts/bind_current_existing_native_audio.py',
                 Path(sf.__file__), *sorted((ROOT / '.tools/audio-encoding/python/_soundfile_data').glob('*.dll'))]
        proof = dict(manifest=reader.source.version, apk_sha256=reader.source.apk_sha256,
            tools={p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in tools},
            encoder=dict(soundfile=sf.__version__, libsndfile=sf.__libsndfile_version__, format='OGG', subtype='VORBIS'),
            native_audio_input=dict(path=native_path.relative_to(ROOT).as_posix(), sha256=sha(native_raw)),
            package=dict(name=package_name, sha256=sha(package.data), source=dict(package.provenance)),
            bindings=bindings, outputs=outputs,
            format_comparison=dict(vorbis_identification_fields_identical=True, guids_and_importers_preserved=True),
            operation='Re-encode only existing shared hand-in Vorbis clips from current original playback '
                'graphs and gain. Preserve codec, channels, sample rate, nominal bitrate, GUIDs and paths. '
                'Update exact file records in hand-in and commerce catalogs; other module provenance is unchanged.')
    if sha(native_path.read_bytes()) != sha(native_raw):
        raise ValueError('Native audio receipt changed during conversion')
    for path, expected in prior.items():
        if sha(path.read_bytes()) != expected:
            raise ValueError('Shared audio dependency changed during conversion: ' + str(path))
    for path, content in pending.items():
        path.write_bytes(content)
    target = ROOT / 'assets/reference/official-map/current-handin-shared-audio-source-manifest.json'
    target.write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Refreshed', len(bindings), 'existing shared hand-in Vorbis clips.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work)
