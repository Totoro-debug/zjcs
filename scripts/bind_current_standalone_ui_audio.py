"""Bind installed standalone UI clips using current original playback graphs."""
import argparse
import json
from pathlib import Path
import re

from bind_current_existing_native_audio import recover_changed_event
from map14_audio_source import sha
from official_apk import ROOT
from official_bundle_reader import OfficialBundleReader
from prepare_character_creation_opening_audio import parse_pck


def bind(work):
    work = work.resolve()
    if not work.is_relative_to(ROOT / 'output/validation') or work == ROOT / 'output/validation':
        raise ValueError('Use an isolated validation directory')
    decoded, packages, modules, outputs = {}, {}, [], []
    with OfficialBundleReader() as reader:
        for name in ('profession-ui/windows-audio', 'official-map/map12-ui-audio',
                     'official-map/map12-team-target-audio', 'npc-assistance/roadblock-supplements'):
            receipt = ROOT / ('assets/reference/' + name + '-source-manifest.json')
            raw = receipt.read_bytes()
            historical = json.loads(raw)
            expected = {row['path']: row['sha256'] for row in historical['outputs']}
            bindings = []
            events = historical.get('events')
            if name == 'official-map/map12-team-target-audio':
                target_name, = [path for path in expected if path.endswith('.wav')]
                events = [dict(historical, path=target_name,
                               bank=dict(historical['bank'], package=historical['package']['name']))]
            elif name == 'npc-assistance/roadblock-supplements':
                events = []
                for original in historical['audio']:
                    bank_id, media_id = re.findall(r'\.\./(\d+)\.bnk .*?##(\d+)\.wem', original['graph'])[0]
                    package_name, = [package for package, row in original['packages'].items()
                        if any(bank['bankId'] == int(bank_id) for bank in row.get('banks', []))]
                    target_name, = [path for path in expected if path.endswith('/' + original['event'] + '.wav')]
                    events.append(dict(name=original['event'], event_id=original['eventId'],
                        bank_id=int(bank_id), media_id=int(media_id), clip=target_name,
                        bank=dict(package=package_name)))
            for event in events:
                event_id = event.get('event_id', event.get('id'))
                bank_id = event.get('bank_id', event.get('bank', {}).get('id'))
                media_id = event.get('media_id', event.get('media', {}).get('id'))
                target_name = event.get('clip', event.get('path'))
                package_name = event.get('bank', {}).get('package') or (
                    'wwisebnk_assets_wwisedata_android_' + event['bank_name'].lower() + '_pck.rawfile')
                package = reader.read('WwiseBnk', package_name)
                packages[package_name] = dict(sha256=sha(package.data), source=dict(package.provenance))
                bank_raw, = [package.data[offset:offset + size]
                    for identity, _, size, offset, _ in parse_pck(package.data)[0] if identity == bank_id]
                token = (package_name, bank_id, event_id)
                if token not in decoded:
                    decoded[token] = recover_changed_event(work, bank_id, bank_raw, event_id, media_id)
                playback = decoded[token]
                if playback['sha256'] != expected[target_name]:
                    raise ValueError('Changed decoded clip requires installation: ' + target_name)
                target = ROOT / target_name
                if sha(target.read_bytes()) != expected[target_name]:
                    raise ValueError('Installed audio changed: ' + target_name)
                meta = Path(str(target) + '.meta')
                meta_raw = meta.read_bytes()
                if (sha(meta_raw) != expected[target_name + '.meta'] and
                        sha(meta_raw.replace(b'\r\n', b'\n')) != expected[target_name + '.meta']):
                    raise ValueError('Installed audio importer changed: ' + target_name)
                guid, = re.findall(rb'^guid: ([0-9a-f]{32})\r?$', meta_raw, re.M)
                outputs.extend([dict(path=target_name, sha256=sha(target.read_bytes()), guid=guid.decode()),
                    dict(path=target_name + '.meta', sha256=sha(meta_raw))])
                bindings.append(dict(event_id=event_id, name=event['name'], package=package_name,
                    bank_id=bank_id, bank_sha256=sha(bank_raw), media_id=media_id,
                    playback=playback, output=target_name))
            modules.append(dict(conversion=dict(path=receipt.relative_to(ROOT).as_posix(), sha256=sha(raw)), bindings=bindings))
        tools = [Path(__file__).resolve(), ROOT / 'scripts/bind_current_existing_native_audio.py']
        proof = dict(manifest=reader.source.version, apk_sha256=reader.source.apk_sha256,
            tools={p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in tools},
            packages=packages, modules=modules, outputs=outputs,
            format_comparison=dict(current_decoded_audio_byte_identical=True, importers_and_guids_preserved=True),
            operation='Current original simple playback graphs, including media indexes and gain, '
                'decode to the exact installed standalone UI WAV files. No unused clips converted; '
                'non-audio module assets retain independent provenance.')
    for module in modules:
        row = module['conversion']
        if sha((ROOT / row['path']).read_bytes()) != row['sha256']:
            raise ValueError('Historical audio receipt changed during binding')
    for row in outputs:
        if sha((ROOT / row['path']).read_bytes()) != row['sha256']:
            raise ValueError('Installed audio changed during binding')
    target = ROOT / 'assets/reference/current-standalone-ui-audio-source-manifest.json'
    target.write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Bound', len(outputs) // 2, 'existing standalone UI clips from', len(decoded), 'current playback graphs.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work)
