"""Verify installed task popup resources, converter inputs and bound scripts."""
import argparse
import hashlib
import json
from pathlib import Path

from official_bundle_reader import OfficialBundleReader
from official_source import OfficialSource, ROOT


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(path):
    record = json.loads(path.read_text('utf8'))
    source = OfficialSource()
    if record['manifest'] != source.version:
        raise ValueError('Task native receipt uses a different official source')
    bundles = {}
    for kind in ('inputs', 'outputs'):
        for name, expected in record[kind].items():
            if isinstance(expected, dict):
                if kind != 'inputs' or not name.startswith('wwisebnk_'):
                    raise ValueError('Review the additional native input type: ' + name)
                bundles[name] = expected
            elif digest(ROOT / name) != expected:
                raise ValueError('Task native ' + kind + ' changed: ' + name)
    if bundles:
        with OfficialBundleReader(source) as reader:
            for name, expected in bundles.items():
                item = reader.read('WwiseBnk', name)
                if dict(item.provenance, sha256=hashlib.sha256(item.data).hexdigest()) != expected:
                    raise ValueError('Task original language input changed: ' + name)
    for name, row in record['script_bindings'].items():
        script = ROOT / row['path']
        if digest(script) != row['sha256'] or digest(Path(str(script) + '.meta')) != row['meta_sha256']:
            raise ValueError('Task native script binding changed: ' + name)
    print('HOME_TASK_NATIVE_SOURCE_VERIFIED', path.name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True, type=Path)
    args = parser.parse_args()
    verify(args.manifest.resolve())
