"""Stage selectable original house exteriors and their configured snow overrides."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from current_home_furniture_stage import stage_furniture
from home_native_assets import install_staged_assets, verify_staged_asset_references
from home_native_prefab_routes import install_prefab_routes
from native_spine_assets import sha
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_home_houses import HouseBinding


BUNDLE = 'defaultpackage_assets_prefabs_home_dynamic_theme_houseoutside.bundle'
DESTINATION = ROOT / 'unity/Assets/Official/Home/HouseOutside/Current'
RECEIPT = ROOT / 'assets/reference/home-house-outside-native-source-manifest.json'


class HouseOutsideBinding(HouseBinding):
    def register_scripts(self):
        runtime = ROOT / 'unity/Assets/Game/Runtime/Official'
        self.extra_scripts.update({
            'LightSettingOverride': runtime / 'HomeSceneUiControls/HomeLightSettingOverride.cs',
            'CameraFollower': runtime / 'HomeSceneUiControls/HomeCameraFollower.cs',
            'SpriteRendererGroup': runtime / 'HomeSceneUiControls/SpriteRendererGroup.cs',
            'SkeletonRendererFollower': runtime / 'ProfessionUI/SkeletonRendererFollower.cs',
        })
        super().register_scripts()


def stage(work):
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Use the selected original house-exterior source')
    catalog_path = ROOT / 'unity/Assets/Game/Resources/Home/EntityCreation/catalog.json'
    catalog = json.loads(catalog_path.read_bytes())
    themes = [row for row in catalog['ThemeSkins'] if row['ThemeType'] == 3]
    ids = {row['SkinItemId'] for row in themes}
    weather = [row for row in catalog['WeatherOverrides'] if row['SkinId'] in ids]
    names = tuple(dict.fromkeys(row['PrefabName'] for row in (*themes, *weather)))
    if not themes or not names or any(not name for name in names):
        raise ValueError('The selected official exterior paths are incomplete')
    result = stage_furniture(work, cache_name='home-house-outside-native', bundle=BUNDLE,
        prefabs=tuple('Prefabs/Home/Dynamic/Theme/HouseOutside/' + name + '.prefab' for name in names),
        destination=DESTINATION, previous_receipt=RECEIPT if RECEIPT.exists() else None,
        guid_prefix='zjcs:home-house-outside-current:', receipt_name='current-house-outside-staged.json',
        generator=Path(__file__), binding_factory=HouseOutsideBinding, prepare_cache=True,
        binding_inputs=(ROOT / 'scripts/prepare_current_home_houses.py',))
    code = source.prepared_path / 'official-code/client-source'
    result['inputs'].update(source.verify_code_files([code / (name + '.cs') for name in (
        'CameraFollower', 'LightSettingOverride', 'SkeletonRendererFollower', 'BaseSkeletonFollower',
        'SpriteRendererGroup', 'HomeLightController', 'HomeEntityDataProvider', 'Home.ActorBehaviour/HomeBindingAuthoring')]))
    result['inputs'][catalog_path.relative_to(ROOT).as_posix()] = sha(catalog_path.read_bytes())
    result['configured_themes'] = themes
    result['configured_weather_overrides'] = weather
    result['scope'] = ('Complete native resource closure for selectable original house exteriors and their configured weather overrides; '
                       'formal scene ownership, actor passage and rendered Player verification remain separate.')
    (work / 'current-house-outside-staged.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8', newline='\n')
    return result


def install(work):
    work = work.absolute()
    if work.parent != (ROOT / 'output/validation').resolve() or work.is_symlink() or work.is_junction():
        raise ValueError('Use an owned validation workspace')
    marker = json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))
    if marker.get('format') != 1 or Path(marker.get('repository', '')).resolve() != ROOT:
        raise ValueError('Validation workspace belongs to another repository')
    staged = json.loads((work / 'current-house-outside-staged.json').read_bytes())
    source = OfficialSource()
    if staged['manifest'] != source.version or source.version != current_version() or staged['apk_sha256'] != source.apk_sha256:
        raise ValueError('Use the selected exterior source')
    for relative, expected in staged['inputs'].items():
        if sha((ROOT / relative).read_bytes()) != expected:
            raise ValueError('Exterior input changed after staging: ' + relative)
    previous = {}
    if RECEIPT.exists():
        raw = RECEIPT.read_bytes()
        if staged['previous_receipt'] is None or sha(raw) != staged['previous_receipt']['sha256']:
            raise ValueError('Exterior receipt changed after staging')
        previous = json.loads(raw)['outputs']
        for relative, expected in {**previous, RECEIPT.relative_to(ROOT).as_posix(): sha(raw)}.items():
            path = ROOT / relative
            if sha(path.read_bytes()) != expected:
                raise ValueError('Preserve changed exterior output: ' + relative)
            backup = work / 'previous-assets' / relative
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, backup)
            if sha(backup.read_bytes()) != expected:
                raise ValueError('Exterior rollback copy failed: ' + relative)
    elif staged['previous_receipt'] is not None:
        raise ValueError('The previous exterior receipt is missing')
    folder = ROOT / staged['staged_folder']
    references = verify_staged_asset_references(folder, staged['outputs'], staged['native_scripts'])
    outputs = install_staged_assets(work, folder, staged['outputs'], DESTINATION,
        'native-house-outside', previous_outputs=previous)
    parent_meta = Path(str(DESTINATION.parent) + '.meta')
    if not parent_meta.exists():
        identity = hashlib.md5(('native-house-outside:folder:' + DESTINATION.parent.relative_to(ROOT).as_posix()).encode()).hexdigest()
        parent_meta.write_text('fileFormatVersion: 2\nguid: ' + identity + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n', 'utf8', newline='\n')
    outputs[parent_meta.relative_to(ROOT).as_posix()] = sha(parent_meta.read_bytes())
    routes, route_outputs = install_prefab_routes(staged['prefabs'], previous_outputs=previous)
    result = {key: value for key, value in staged.items() if key not in ('staged_folder', 'previous_receipt', 'outputs')}
    result.update(outputs={**outputs, **route_outputs}, routes=routes, reference_check=references)
    for path in (Path(__file__), ROOT / 'scripts/home_native_prefab_routes.py', ROOT / 'scripts/home_native_assets.py'):
        result['inputs'][path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    RECEIPT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Installed native exteriors:', len(routes), 'routes;', len(outputs), 'asset files', flush=True)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--stage', type=Path)
    action.add_argument('--install', type=Path)
    args = parser.parse_args()
    install(args.install) if args.install else stage(args.stage)
