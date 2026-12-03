"""Pin the city-owned native treasure window composition and its shared lifetime adapters."""
import argparse
import hashlib
import json

from official_source import ROOT, OfficialSource
from prepare_treasure_item_sources import write_output

RECEIPT = ROOT / 'assets/reference/home-treasure-windows-source-manifest.json'
RUNTIME = 'unity/Assets/Game/Runtime/'
OUTPUTS = (
    'Presentation/Home/HomeHudView.NativeTreasure.cs',
    'Presentation/Home/HomeHudView.NativeTreasure.cs.meta',
    'Official/WorldUI/WorldWindowBlurMask.cs',
    'Presentation/Home/PartnerWindowBlurCapture.cs',
    'Presentation/World/OfficialDungeonPopupMask.cs',
    'Presentation/Home/OfflineNativeItemDetails.cs',
    'Presentation/Home/OfflineNativeItemDetails.cs.meta',
    'Presentation/Home/OfflineNativeItemDetailWindows.cs',
    'Presentation/Home/OfflineNativeItemDetailWindows.cs.meta',
    'Presentation/Home/OfflineHomeIncomeItemDetails.cs',
    'Presentation/Home/HomeHudView.NativePlayer.cs',
    'Offline/HomePlayerHealthUI/OfflineHomePlayerHealthConfiguration.cs',
    'Presentation/Home/HomeFeatureRuntime.cs',
    'Presentation/Home/HomeFeatureRuntime.TreasureSources.cs',
    'Presentation/Home/HomeHudView.cs',
    'Presentation/Home/Zjcs.Presentation.Home.asmdef',
    'Offline/PartnersUI/OfflinePartnerLocalizationService.cs',
    'Offline/PartnersUI/OfflinePartnerGiftRuntimeBindings.cs',
    'Offline/ProfessionUI/OfflineSceneItemIconContext.cs',
    'Offline/ProfessionUI/OfflineProfessionSoundHost.cs',
    'Offline/TreasureUI/OfflineTreasureDetailConfiguration.cs',
    'Offline/TreasureUI/OfflineTreasureWindowView.cs',
    'Offline/TreasureUI/OfflineTreasureWindowGroup.cs',
)


def build():
    sha = lambda name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
    source = OfficialSource()
    inputs = source.verify_code_files([source.prepared_path / "official-code/framework-firstpass-source/ScreenBlurPass.cs"])
    for name in ('treasure-window-native', 'treasure-detail-native', 'treasure-piece-native',
                 'treasure-promote-native', 'treasure-element-native', 'treasure-panel-native',
                 'treasure-slots-native', 'treasure-page-native', 'home-treasure-runtime-assets',
                 'treasure-task-queries', 'treasure-task-progress', 'home-treasure-source-runtime', 'property-tooltip-runtime', 'workbench-item-details', 'home-income-item-details',
                 'pet-item-detail-native', 'home-income-item-detail-images', 'home-rules-current', 'workbench-map-sources'):
        path = 'assets/reference/' + name + '-source-manifest.json'
        inputs[path] = sha(path)
    for name in ('scripts/record_home_treasure_windows.py', 'scripts/test_treasure_detail_native.ps1',
                 'scripts/fixtures/home_treasure_workbench_validation.cs',
                 'scripts/fixtures/home_ordinary_item_detail_validation.cs',
                 'scripts/fixtures/home_workbench_map_hint_validation.cs',
                 'docs/city-and-home/functions/relics/materials-and-gifts.md',
                 'unity/Assets/Official/Partners/UI/FriendshipWindow/PartnerScreenBlur.shader',
                 'unity/Assets/Game/Runtime/Presentation/World/Shaders/ScreenBlur.shader',
                 'scripts/fixtures/treasure_detail_native_validation.cs',
                 'docs/city-and-home/buildings/workbench.md', 'docs/city-and-home/functions/relics.md'):
        inputs[name] = sha(name)
    result = dict(
        manifest=source.version,
        inputs=inputs,
        outputs={RUNTIME + name: sha(RUNTIME + name) for name in OUTPUTS},
        scope='Formal city workbench entry and shared native collection/detail/fragment/cultivation window ownership. '
              'Shared ordinary detail binding, verified source-free material/reward dialogs and native available-source hints backed by actual map state. Ordinary items with sources, remaining source destinations, continuous unlock validation and Windows Player validation remain incomplete.',
        adaptations=[
            'Use the city profile, existing cultivation/slot transactions, lifetime task queries, actual red-dot graphs and popup host.',
            'Extend the existing localization owner with verified native window words; do not replace the application language service.',
            'Keep shared icon pools, attachments and services alive until the original collection and every nested family window finish releasing.',
            'Allow an explicit window sound owner without replacing the application sound host; synchronize visible windows from committed state.',
            'Forward source limits through the real message owner; unsupported destination windows remain explicitly unfinished.',
            'Require an owner for every ordinary source row; do not erase pending sources to open a dialog.',
            'Wait for overlay frame capture before showing the original popup and blur mask; supply the original Blitter identity UV scale/bias to the shared blur shader.',
            'Extend historical health-HUD item classification with verified current item types for previously unknown IDs.'
        ])
    return (json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    raw = build()
    if args.check:
        if not RECEIPT.is_file() or RECEIPT.read_bytes() != raw:
            raise ValueError('City treasure window composition receipt differs')
    else:
        write_output(RECEIPT, raw)
    print('HOME_TREASURE_WINDOWS_VERIFIED')
