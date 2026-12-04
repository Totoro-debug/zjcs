"""Install current same-format visibility JSONs compatible with installed maps."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_source import ROOT, OfficialSource


RECEIPT = 'assets/reference/official-map/current-mainline-grid-visibility-data-source-manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def install(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    proof = json.loads((work / 'visibility-installation-plan.json').read_bytes())
    assert proof['manifest'] == OfficialSource().version
    assert not any(row['format_changed'] for row in proof['outputs'])
    assert all(row['dimensions_match'] and not row['mismatched_placements'] and not row['removed_placements']
        for row in proof['maps']), 'Current visibility data needs its active map definition updated first'
    inputs = json.loads((work / 'inputs.json').read_bytes())
    for name, expected in inputs.items():
        assert sha(ROOT / name) == expected, ('Concurrent input change', name)
    for name, expected in proof['formatter_inputs'].items():
        assert sha(ROOT / name) == expected, ('Formatter input changed', name)
    for row in proof['tools']:
        assert sha(ROOT / row['path']) == row['sha256']
    for row in proof['outputs']:
        assert row['path'].startswith('unity/')
        assert sha(work / 'staged' / row['path']) == row['sha256']
        assert sha(ROOT / row['path']) == row['previous_sha256']
        assert sha(ROOT / (row['path'] + '.meta')) == row['meta_sha256']
    for row in proof['outputs']:
        backup = work / 'installed-preimages' / row['path']
        assert not backup.exists()
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / row['path'], backup)
        assert sha(backup) == row['previous_sha256']
        shutil.copy2(work / 'staged' / row['path'], ROOT / row['path'])
        assert sha(ROOT / row['path']) == row['sha256']
    proof['format_comparison'] = 'Formats match; no runtime validation required under the user instruction. Ground dimensions and every installed placement retain their compatible identities and coordinates.'
    proof['tools'].append(dict(path='scripts/install_current_mainline_visibility_data.py', sha256=sha(Path(__file__))))
    (ROOT / RECEIPT).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Installed current visibility JSONs:', len(proof['outputs']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    install(parser.parse_args().work)
