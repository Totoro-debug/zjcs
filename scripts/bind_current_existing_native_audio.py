"""Bind existing native UI audio to identical selected bank/media payloads."""
from official_source import current_version
import argparse
import json
import re
import subprocess
from pathlib import Path
import wave

from map14_audio_source import AudioSource, sha
from official_apk import ROOT
from prepare_character_creation_opening_audio import parse_pck


def git(*args):
    return subprocess.run(['git', *args], cwd=ROOT, check=True, capture_output=True).stdout


def recover_changed_event(work, bank_id, bank_raw, event_id, media_id):
    stage = work / 'changed-events' / str(bank_id)
    banks, txtps = stage / 'banks', stage / str(event_id)
    banks.mkdir(parents=True, exist_ok=True)
    txtps.mkdir(exist_ok=True)
    bank = banks / (str(bank_id) + '.bnk')
    bank.write_bytes(bank_raw)
    wwiser, decoder = ROOT / '.tools/wwiser/wwiser.py', ROOT / '.tools/vgmstream/vgmstream-cli.exe'
    import sys
    subprocess.run([sys.executable, str(wwiser), str(bank), '-g', '-d', 'none',
        '-go', str(txtps), '-gw', '../banks/', '-gv', '0dB', '-gf', str(event_id)],
        cwd=stage, check=True, capture_output=True, timeout=45,
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    candidates = [p for p in txtps.glob('*.txtp')
        if re.search(r'CAkEvent\[\d+\] ' + str(event_id) + r'\b', p.read_text('utf-8'))]
    txtp, = candidates
    graph = txtp.read_text('utf-8')
    leaves = [line.strip() for line in graph.splitlines() if line.strip() and not line.lstrip().startswith('#')]
    leaf = re.fullmatch(r'\.\./banks/(\d+)\.bnk #s(\d+) #i(?:  #v (-?[\d.]+)dB)?  ##(\d+)\.wem',
                        leaves[0]) if len(leaves) == 1 else None
    if leaf is None or int(leaf[1]) != bank_id or int(leaf[4]) != media_id or 'master volume: auto' in graph:
        raise ValueError('Changed playback structure requires a separate migration: ' + str(event_id))
    wav = txtp.with_suffix('.wav')
    subprocess.run([str(decoder), '-i', '-o', str(wav), str(txtp)], cwd=stage,
        check=True, capture_output=True, timeout=45,
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    with wave.open(str(wav), 'rb') as decoded:
        pcm = dict(channels=decoded.getnchannels(), rate=decoded.getframerate(),
            frames=decoded.getnframes(), sample_width=decoded.getsampwidth(), compression=decoded.getcomptype())
    return dict(sha256=sha(wav.read_bytes()), pcm=pcm, txtp=graph, gain_db=float(leaf[3] or 0),
                tools={p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in (wwiser, decoder)})


def bind(work):
    work = work.resolve()
    if not work.is_relative_to(ROOT / 'output/validation') or work == ROOT / 'output/validation':
        raise ValueError('Use an isolated validation directory')
    work.mkdir(parents=True, exist_ok=True)
    dirty = set(git('diff', '--name-only', 'HEAD').decode('utf-8').splitlines())
    audio = {}
    for name in git('ls-files', '--', 'unity/Assets/**/*.wav', 'unity/Assets/**/*.ogg').decode('utf-8').splitlines():
        meta = Path(str(ROOT / name) + '.meta')
        if not meta.exists():
            continue
        guid, = re.findall(rb'^guid: ([0-9a-f]{32})\r?$', meta.read_bytes(), re.M)
        audio.setdefault(guid.decode(), []).append(name)
    modules, outputs, packages, banks, recovered = [], {}, {}, {}, {}
    with AudioSource(expected_version=current_version(), work_directory=work) as source:
        for receipt in sorted((ROOT / 'assets/reference').rglob('*source-manifest.json')):
            relative = receipt.relative_to(ROOT).as_posix()
            if relative in dirty:
                continue
            raw = receipt.read_bytes()
            historical = json.loads(raw)
            if historical.get('manifest') == source.selected.version:
                continue
            rows = historical.get('audio')
            if not isinstance(rows, dict):
                continue
            selected = []
            for key, row in rows.items():
                if not isinstance(row, dict) or not all(k in row for k in (
                        'output_sha256', 'pointer', 'package', 'bank', 'media_id')):
                    continue
                names = audio.get(row['pointer'].get('guid'), [])
                installed = historical.get('installed_output_sha256', historical.get('installed', historical.get('outputs', {})))
                if isinstance(installed, list):
                    installed = {item['path']: item['sha256'] for item in installed
                                 if isinstance(item, dict) and 'path' in item and 'sha256' in item}
                if isinstance(installed, dict):
                    declared = [name for name, digest in installed.items()
                        if name.startswith('unity/Assets/') and name.endswith('/' + row['output'])
                        and digest == row['output_sha256'] and (ROOT / name).is_file()]
                    if declared:
                        names = declared
                if not names:
                    continue
                package = row['package']
                current = source.package(package)
                if package not in banks:
                    banks[package] = {bank_id: current[offset:offset + size]
                        for bank_id, _, size, offset, _ in parse_pck(current)[0]}
                bank_raw = banks[package][row['bank']['id']]
                bank_unchanged = sha(bank_raw) == row['bank']['sha256']
                recovery = None
                if not bank_unchanged:
                    token = (package, row['bank']['id'], row['event']['id'])
                    if token not in recovered:
                        recovered[token] = recover_changed_event(work, row['bank']['id'], bank_raw,
                                                               row['event']['id'], row['media_id'])
                    recovery = recovered[token]
                    if recovery['sha256'] != row['output_sha256']:
                        raise ValueError('Current decoded audio changed; install separately: ' + row['event']['objectName'])
                for identity in (row.get('media_source') or {}).get('identities', []):
                    source.package(identity['package'])
                media, media_sources = source.media(row['media_id'])
                if row.get('media_source') and sha(media) != row['media_source']['sha256']:
                    raise ValueError('Changed original media requires conversion: ' + str(row['media_id']))
                for name in names:
                    target = ROOT / name
                    if name in dirty or name + '.meta' in dirty:
                        raise ValueError('Audio output has concurrent changes: ' + name)
                    if sha(target.read_bytes()) != row['output_sha256']:
                        raise ValueError('Installed audio differs from conversion receipt: ' + name)
                    outputs[name] = dict(path=name, sha256=row['output_sha256'])
                    meta_name = name + '.meta'
                    meta_raw = (ROOT / meta_name).read_bytes()
                    current_guid, = re.findall(rb'^guid: ([0-9a-f]{32})\r?$', meta_raw, re.M)
                    outputs[name]['guid'] = current_guid.decode()
                    outputs[meta_name] = dict(path=meta_name, sha256=sha(meta_raw))
                selected.append(dict(historical_object=key, event=row['event']['objectName'],
                    event_id=row['event']['id'], package=package, bank_id=row['bank']['id'],
                    bank_sha256=sha(bank_raw), historical_bank_sha256=row['bank']['sha256'],
                    bank_byte_identical=bank_unchanged, current_decode=recovery, media_id=row['media_id'],
                    media_sha256=sha(media), media_sources=media_sources,
                    outputs=names, historical_guid=row['pointer']['guid'], pcm=row['pcm']))
            if selected:
                modules.append(dict(conversion=dict(path=relative, sha256=sha(raw)), bindings=selected))
        used = {binding['package'] for module in modules for binding in module['bindings']}
        used.update(record['package'] for module in modules for binding in module['bindings']
                    for record in binding['media_sources'])
        packages = {name: source.receipts()[name] for name in sorted(used)}
        proof = dict(manifest=source.selected.version, apk_sha256=source.selected.apk_sha256,
            generator=dict(path=Path(__file__).resolve().relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
            packages=packages, modules=modules, outputs=list(outputs.values()),
            format_comparison=dict(unchanged_banks_or_current_decoded_audio_byte_identical=True,
                                   installed_audio_and_importers_preserved=True),
            operation='Bind only existing installed clips selected by historical GUID or declared installed-output map '
                'and matching conversion output SHA256. Preserve actual installed GUIDs. '
                'Original event bank and complete media match selected current packages, or '
                'the current simple playback graph decodes to the exact installed audio bytes. '
                'No new media converted; historical non-audio module provenance retained.')
    for module in modules:
        row = module['conversion']
        if sha((ROOT / row['path']).read_bytes()) != row['sha256']:
            raise ValueError('Conversion receipt changed during binding')
    for row in outputs.values():
        if sha((ROOT / row['path']).read_bytes()) != row['sha256']:
            raise ValueError('Installed audio changed during binding')
    target = ROOT / 'assets/reference/current-existing-native-audio-source-manifest.json'
    target.write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Bound', len(outputs) // 2, 'existing native clips;', len(modules), 'historical receipts.')
    print('Current changed-bank event decodes:', len(recovered))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work)
