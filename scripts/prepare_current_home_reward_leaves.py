"""Stage the original leaf-model closure selected by the complete home skin config."""
from official_source import current_version
import argparse
import json
from pathlib import Path

from current_home_furniture_stage import stage_furniture
from home_native_staged_install import install_home_stage
from native_spine_assets import sha
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_current_home_houses import HouseBinding


BUNDLE = 'defaultpackage_assets_prefabs_home_dynamic_randomreward.bundle'
DESTINATION = ROOT / 'unity/Assets/Official/Home/RandomReward/Current'
RECEIPT = ROOT / 'assets/reference/home-random-reward-leaves-native-source-manifest.json'


def stage(work):
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Use the selected original leaf resources')
    config_path = ROOT / 'assets/reference/home-skin-configuration-source-manifest.json'
    config = json.loads(config_path.read_bytes())
    if config['manifest'] != source.version:
        raise ValueError('Use the selected complete home skin configuration')
    guids = []
    for group in config['configuration']['mLeavePrefabConfigs']:
        for row in group['WeatherPrefabsProxyDict']['mSerializeBuffer']:
            guids.extend(proxy['mAssetGuid'] for proxy in row['Value'])
    assets = {row['guid']: row for row in read_asset_manifest(source.manifest_bytes('DefaultPackage'))}
    selected = [assets[key] for key in dict.fromkeys(guids)]
    if not selected or any(row['bundle'] != BUNDLE or not row['path'].startswith('Assets/Prefabs/Home/Dynamic/RandomReward/') for row in selected):
        raise ValueError('Recheck original configured leaf models')
    result = stage_furniture(work, cache_name='home-random-reward-native', bundle=BUNDLE,
        prefabs=tuple(row['path'].removeprefix('Assets/') for row in selected), destination=DESTINATION,
        previous_receipt=RECEIPT if RECEIPT.exists() else None,
        guid_prefix='zjcs:home-random-reward-leaves-current:', receipt_name='current-reward-leaves-staged.json',
        generator=Path(__file__), binding_factory=HouseBinding,
        binding_inputs=(ROOT / 'scripts/prepare_current_home_houses.py',))
    result['inputs'][config_path.relative_to(ROOT).as_posix()] = sha(config_path.read_bytes())
    result['configured_assets'] = selected
    result['scope'] = 'Original configured leaf-model resource closure. Native pickup owner and complete scene verification remain separate.'
    (work / 'current-reward-leaves-staged.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--stage', type=Path)
    action.add_argument('--install', type=Path)
    args = parser.parse_args()
    if args.install:
        install_home_stage(args.install, staged_name='current-reward-leaves-staged.json',
            destination=DESTINATION, receipt=RECEIPT, prefix='native-home-reward-leaves', generator=Path(__file__))
    else:
        stage(args.stage)
