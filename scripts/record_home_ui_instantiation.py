"""Verify current official ResetUI semantics used by furniture icon creation."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import OfficialSource, ROOT

RECEIPT = ROOT / 'assets/reference/home-ui-instantiation-source-manifest.json'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code/client-source'
    originals = [code / (name + '.cs') for name in
                 ('UIUtils', 'EUIInstantiateFlag', 'FurnitureRepairDialog', 'FurnitureRepairedNotifyDialog')]
    inputs = source.verify_code_files(originals)
    for path in (Path(__file__), ROOT / 'scripts/official_source.py', ROOT / 'official-source.json'):
        inputs[path.relative_to(ROOT).as_posix()] = digest(path)
    runtime = [ROOT / 'unity/Assets/Game/Runtime' / relative for relative in (
        'Official/ProfessionUI/ProfessionUiInstantiation.cs',
        'Official/ProfessionUI/ProfessionUiInstantiation.cs.meta',
        'Official/ProfessionUI/EUIInstantiateFlag.cs',
        'Official/HomeUI/FurnitureRepairDialog.cs',
        'Official/HomeUI/FurnitureRepairedNotifyDialog.cs')]
    return (json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, runtime_bindings={path.relative_to(ROOT).as_posix(): digest(path) for path in runtime},
        scope='Current UIUtils.ResetUI flag order and GameObject-prefab Instantiate<T> default All, '
              'used by original repair and repaired-notification icon creation. Original hierarchy '
              'and icon resource payloads remain pinned by home-repair-native-source-manifest.json.'),
        ensure_ascii=False, indent=2) + '\n').encode('utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    raw = build()
    if args.check:
        if RECEIPT.read_bytes() != raw:
            raise ValueError('Home UI instantiation inputs differ')
    else:
        RECEIPT.write_bytes(raw)
    print('HOME_UI_INSTANTIATION_SOURCE_VERIFIED')
