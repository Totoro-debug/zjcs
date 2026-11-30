"""Verify complete current equipment-icon ports against their selected original declarations."""
import hashlib
import json

from official_apk import ROOT
from official_source import OfficialSource
from prepare_equipment_icon_runtime import NAMES, DEST, RECEIPT, port


def verify():
    source = OfficialSource()
    proof = json.loads(RECEIPT.read_bytes())
    if proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256:
        raise ValueError('Equipment icons must use the selected official source')
    for relative, digest in {**proof['inputs'], **proof['outputs']}.items():
        if hashlib.sha256((ROOT / relative).read_bytes()).hexdigest() != digest:
            raise ValueError('Equipment icon source or port changed: ' + relative)
    for name in NAMES:
        original = source.prepared_path / 'official-code/client-source' / (name + '.cs')
        if (DEST / (name + '.cs')).read_text('utf8') != port(name, original.read_text('utf-8-sig')):
            raise ValueError('The complete current equipment icon declaration must be retained: ' + name)
    print('Verified complete current equipment, mini-gem and lock icon ports', flush=True)


if __name__ == '__main__':
    verify()
