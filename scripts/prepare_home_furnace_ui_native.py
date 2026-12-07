"""Recover the complete pinned furnace/cooking native UI before runtime binding."""
import argparse
import hashlib
import json
import os
import uuid
from pathlib import Path

from home_native_cache_verification import verify_native_cache
from home_native_furniture_builder import prepare_native_cache
from official_source import OfficialSource, ROOT
from prepare_current_partner_native import PartnerNativeRecovery, identity

BUNDLES = ('defaultpackage_assets_prefabs_ui_bagualupanel.bundle',
           'defaultpackage_assets_prefabs_ui_cooking.bundle')
REQUIRED = ('Prefabs/UI/BagualuPanel/BagualuPanel.prefab',
            'Prefabs/UI/BagualuPanel/MergePanel.prefab',
            'Prefabs/UI/BagualuPanel/ComposeTargetDialog.prefab',
            'Prefabs/UI/BagualuPanel/GemPanel.prefab',
            'Prefabs/UI/BagualuPanel/DecomposePanel.prefab',
            'Prefabs/UI/Cooking/CookingPanel.prefab',
            'Prefabs/UI/Cooking/PlayerCookingDialog.prefab')
RECEIPT = ROOT / 'assets/reference/home-furnace-ui-recovery-source-manifest.json'


def prepare():
    source = OfficialSource()
    cache = source.prepared_path / 'home-furnace-ui-native'
    if not (cache / 'native-export-source-manifest.json').exists() and not (cache / 'native-export').exists():
        prepare_native_cache(cache, list(BUNDLES))
    return verify_native_cache(cache, list(REQUIRED), source.version)


def recover(cache, work):
    recovery = PartnerNativeRecovery(native_cache=cache, export_name='native-export', bundle=BUNDLES[0])
    try:
        for bundle in BUNDLES:
            roots = {}
            for path, reference in recovery.apk.container(bundle):
                if not path.endswith('.prefab'):
                    continue
                obj = reference.deref()
                if obj.type.name != 'GameObject':
                    continue
                if path in roots and roots[path] != identity(obj):
                    raise ValueError('Ambiguous original furnace prefab address: ' + path)
                roots[path] = identity(obj)
            for path in sorted(roots):
                if not path.startswith('Assets/'):
                    raise ValueError('Original furnace prefab address lacks Assets prefix: ' + path)
                recovery.recover(Path(path).stem, work / 'original', bundle=bundle,
                                 native_relative=path.removeprefix('Assets/'))
        recovery.finalize()
        proof = recovery.proof
        proof['inputs'] = {path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                           for path in (Path(__file__), ROOT / 'scripts/prepare_current_partner_native.py',
                                        ROOT / 'scripts/home_native_furniture_builder.py',
                                        ROOT / 'scripts/home_native_cache_verification.py')}
        code = recovery.apk.source.prepared_path / 'official-code/client-source'
        controllers = [code / (name + '.cs') for name in
                       ('BagualuPanel', 'MergePanel', 'MergeDetailPanel', 'ComposeTargetDialog',
                        'ComposeTargetPanelListItem', 'ComposeTargetPanelContainer')]
        proof['inputs'].update(recovery.apk.source.verify_code_files(controllers))
        (work / 'original/source-manifest.json').write_text(
            json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
        print('Recovered complete original furnace UI:', len(recovery.outputs), 'prefabs', flush=True)
        return proof
    finally:
        recovery.apk.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--recover', action='store_true')
    parser.add_argument('--record', action='store_true', help='Record recovery provenance; install no runtime assets')
    parser.add_argument('--work', type=Path)
    args = parser.parse_args()
    work = (args.work or ROOT / 'output/validation' / ('home-furnace-ui-' + uuid.uuid4().hex)).resolve()
    if not work.is_relative_to((ROOT / 'output/validation').resolve()) or work == ROOT / 'output/validation':
        raise ValueError('Use an isolated validation directory')
    work.mkdir(parents=True, exist_ok=True)
    marker = work / '.zjcs-validation.json'
    if marker.exists():
        if Path(json.loads(marker.read_text('utf-8-sig'))['repository']).resolve() != ROOT:
            raise ValueError('Validation workspace belongs to another repository')
    else:
        marker.write_text(json.dumps(dict(format=1, repository=str(ROOT), ownerPid=os.getpid())) + '\n', 'utf8')
    print('Original furnace UI recovery:', work, flush=True)
    cache = prepare()
    if args.recover or args.record:
        proof = recover(cache, work)
        if args.record:
            RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
