"""Verify native UI file inputs and declared fixed-source raw packages."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import ROOT, OfficialSource
from official_bundle_reader import OfficialBundleReader


def verify(record):
    source = OfficialSource()
    if record['manifest'] != source.version:
        raise ValueError('Native UI source profile differs')
    packages = []
    files = 0
    for name, proof in record['inputs'].items():
        if isinstance(proof, str):
            if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != proof:
                raise ValueError('Native UI input differs: ' + name)
            files += 1
        elif isinstance(proof, dict) and proof.get('manifest') == source.version and 'sha256' in proof:
            packages.append((name, proof))
        else:
            raise ValueError('Resolve the original native UI input: ' + name)
    if packages:
        with OfficialBundleReader(source) as reader:
            for name, proof in packages:
                resource = reader.read('WwiseBnk', name)
                if (resource.provenance['manifest'] != source.version
                    or hashlib.sha256(resource.data).hexdigest() != proof['sha256']):
                    raise ValueError('Native UI raw package differs: ' + name)
    return dict(files=files, packages=len(packages))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    args = parser.parse_args()
    print('Verified native UI inputs:', verify(json.loads(args.manifest.read_bytes())), flush=True)
