"""Verify retained skill receipts without claiming to re-extract deleted inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def runtime_file(entry, root=ROOT):
    path = (root / entry['path']).resolve()
    if not path.is_relative_to(root) or Path(entry['path']).is_absolute():
        raise ValueError('Runtime receipt path is outside the repository')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != entry['sha256']:
        raise ValueError('Runtime input identity changed: ' + entry['path'])
    return raw


def archived_verifier(entry, root=ROOT):
    path = (root / entry['path']).resolve()
    if not path.is_relative_to(root) or Path(entry['path']).is_absolute():
        raise ValueError('Verifier receipt path is outside the repository')
    revisions = subprocess.check_output(
        ['git', '-C', str(root), 'log', '--format=%H', '--', entry['path']]).decode().splitlines()
    for revision in revisions:
        raw = subprocess.check_output(['git', '-C', str(root), 'show', revision + ':' + entry['path']])
        lf = raw.replace(b'\r\n', b'\n')
        if any(hashlib.sha256(data).hexdigest() == entry['sha256']
               for data in (raw, lf, lf.replace(b'\n', b'\r\n'))):
            return revision
    raise ValueError('Recorded verifier identity is absent from committed history: ' + entry['path'])


def verify_module(proof, root=ROOT):
    retained = set()
    for entry in proof['runtime_inputs']:
        raw = runtime_file(entry, root)
        if entry['path'].startswith('assets/reference/battle-animation/') and entry['path'].endswith('source-manifest.json'):
            retained.update((row['path'], row['sha256']) for row in json.loads(raw).get('native_inputs', []))
    for entry in proof.get('configuration', {}).get('runtime_source_manifests', []):
        runtime_file(entry, root)
    for entry in proof['native_inputs']:
        if (entry['path'], entry['sha256']) not in retained:
            raise ValueError('Native identity is absent from the bound conversion receipts: ' + entry['path'])
    revision = archived_verifier(proof['verifier'], root)
    return dict(native_identities=len(proof['native_inputs']), verifier_revision=revision)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--module', required=True,
                        choices=('ripple-impact', 'return-strike', 'vector-reflection'))
    args = parser.parse_args()
    subprocess.run([sys.executable, str(ROOT / 'scripts/verify_first_promotion_skill_sources.py'),
                    '--recorded-history'], check=True)
    path = ROOT / ('assets/reference/battle-rules/' + args.module + '-source-manifest.json')
    result = verify_module(json.loads(path.read_bytes()))
    print('Recorded skill module verified:', args.module, result)
    print('Reused historical source identities; old inputs and verifier were not re-extracted or executed.')


if __name__ == '__main__':
    main()
