"""Recover the selected original airship rebate windows and serialized fields."""
import argparse
import json
from pathlib import Path

from current_native_ui_recovery import recover_roots
from official_source import OfficialSource
from official_manifest import read_asset_manifest
from official_apk import ROOT

NAMES = ('TopUpRebatePanel', 'PayRebateTakePanel', 'PayRebateConfirmTakeDialog',
         'TopUpRebateFormulaDialog', 'TopUpRebatePayDetailDialog',
         'TopUpRebateDetailItem', 'TopUpRebateItem')


def recover(work):
    source = OfficialSource()
    assets = read_asset_manifest(source.manifest_bytes('DefaultPackage'))
    roots, paths = [], []
    for name in NAMES:
        relative = 'Prefabs/UI/Pay/TopUpRebate/' + name + '.prefab'
        matches = [row for row in assets if row['path'] == 'Assets/' + relative]
        if len(matches) != 1:
            raise ValueError('Resolve the selected native rebate window: ' + name)
        roots.append((name, matches[0]['bundle'], relative))
        paths.append(source.prepared_path/'official-code/client-source'/(name+'.cs'))
    folder = recover_roots(work, roots, folder_name='native-rebate-windows',
                           code_paths=paths, generator=Path(__file__))
    counts = {}
    for name in NAMES:
        data = json.loads((folder/(name+'.json')).read_bytes())
        counts[name] = dict(documents=len(data['documents']), components=len(data['scripts']),
                            unresolved=len(data['unresolved']))
    print(json.dumps(counts, ensure_ascii=False))
    return folder


def record(folder):
    import hashlib
    proof = json.loads((folder/'source-manifest.json').read_bytes())
    for row in proof['prefabs']:
        if hashlib.sha256((folder/row['output']).read_bytes()).hexdigest() != row['output_sha256']:
            raise ValueError('Recovered native rebate data changed: ' + row['name'])
    # Preserve source identity and reproducible recovered-data hashes; temporary
    # component-index locations do not belong in the persistent source receipt.
    proof['component_cache'] = {'sha256': proof['component_cache']['sha256']}
    path = ROOT/'assets/reference/home-airship-rebate-native-source-manifest.json'
    path.write_text(json.dumps(proof, ensure_ascii=False, indent=2)+'\n', 'utf8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--record', action='store_true')
    args = parser.parse_args()
    folder = recover(args.work)
    if args.record: record(folder)
