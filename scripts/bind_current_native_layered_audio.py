"""Bind an installed fixed layered furniture sound through its identical bank."""
import json
from pathlib import Path
import re

from map14_audio_source import sha
from official_apk import ROOT
from official_bundle_reader import OfficialBundleReader
from prepare_character_creation_opening_audio import parse_pck


def bind():
    receipt = ROOT / 'assets/reference/home-hangup-windows-native-source-manifest.json'
    original_raw = receipt.read_bytes()
    historical = json.loads(original_raw)
    row, = [entry for entry in historical['audio'].values()
            if entry['event']['objectName'] == 'Furniture_Animation_Normal']
    bank_id = row['bank']['id']
    leaves = re.findall(r'^\s*\.\./banks/(\d+)\.bnk .*?##(\d+)\.wem', row['txtp'], re.M)
    if len(leaves) != 5 or {int(identity) for identity, _ in leaves} != {bank_id}:
        raise ValueError('Recover all original layered sound dependencies')
    target_name, = [name for name, digest in historical['installed_output_sha256'].items()
        if name.endswith('/' + row['output']) and digest == row['output_sha256']]
    target = ROOT / target_name
    raw = target.read_bytes()
    if sha(raw) != row['output_sha256']:
        raise ValueError('Installed layered sound changed')
    meta = Path(str(target) + '.meta')
    metadata = meta.read_bytes()
    with OfficialBundleReader() as reader:
        package = reader.read('WwiseBnk', row['package'])
        bank, = [package.data[offset:offset + size]
            for identity, _, size, offset, _ in parse_pck(package.data)[0] if identity == bank_id]
        if sha(bank) != row['bank']['sha256']:
            raise ValueError('Changed layered sound bank requires migration')
        proof = dict(manifest=reader.source.version, apk_sha256=reader.source.apk_sha256,
            generator=dict(path=Path(__file__).resolve().relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
            conversion=dict(path=receipt.relative_to(ROOT).as_posix(), sha256=sha(original_raw)),
            source=dict(package=row['package'], package_sha256=sha(package.data),
                        provenance=dict(package.provenance), bank_id=bank_id, bank_sha256=sha(bank)),
            playback=dict(event=row['event'], txtp=row['txtp'], interpretation=row['interpretation'], pcm=row['pcm']),
            outputs=[dict(path=target_name, sha256=sha(raw)),
                     dict(path=target_name + '.meta', sha256=sha(metadata))],
            format_comparison=dict(complete_bank_byte_identical=True, audio_and_importer_bytes_preserved=True),
            operation='Retain the existing complete five-layer fixed mix. Every media leaf is embedded '
                'in the identical current original bank; preserve original delays, gain, WAV, GUID and importer.')
    if receipt.read_bytes() != original_raw or target.read_bytes() != raw or meta.read_bytes() != metadata:
        raise ValueError('Layered sound input changed during binding')
    output = ROOT / 'assets/reference/current-native-layered-audio-source-manifest.json'
    output.write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Bound the existing complete layered furniture sound.')


if __name__ == '__main__':
    bind()
