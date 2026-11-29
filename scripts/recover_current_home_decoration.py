"""Recover every original decoration window/template from the selected source."""
import argparse
from pathlib import Path

from current_native_ui_recovery import recover_roots
from official_manifest import read_asset_manifest
from official_source import OfficialSource


def recover(work):
    source = OfficialSource()
    records = read_asset_manifest(source.manifest_bytes('DefaultPackage'))
    roots = [(Path(row['path']).stem, row['bundle'], row['path'].removeprefix('Assets/'))
             for row in records if '/Prefabs/UI/Home/Skin/' in row['path'] and row['path'].endswith('.prefab')]
    if not any(name == 'HomeSkinPanel' for name, _, _ in roots):
        raise ValueError('The selected official decoration panel is absent')
    code = source.prepared_path / 'official-code/client-source'
    paths = [path for path in code.glob('*.cs') if path.stem.startswith('HomeSkin')
             or path.stem in ('IHomeSkinContent', 'ItemIconHomeSkin', 'TipDotHomeSkinItemNewConditionNode',
                              'HomeViewController', 'HomeViewControlConfig')]
    if not any(path.stem == 'HomeSkinPanel' for path in paths):
        raise ValueError('The original decoration controllers are absent')
    return recover_roots(work, roots, folder_name='current-home-decoration-native',
                         code_paths=paths, generator=Path(__file__))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    recover(parser.parse_args().work.resolve())
