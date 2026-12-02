"""Pin shared native property explanation windows and their scene-owned adapters."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import ROOT, OfficialSource
from prepare_treasure_item_sources import write_output

RECEIPT = ROOT / 'assets/reference/property-tooltip-runtime-source-manifest.json'


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    inputs = source.verify_code_files([
        code / 'framework-firstpass-source/Framework.UI/WindowContainer.cs',
        code / 'client-source/UIUtils.cs',
    ])
    for name in ('property-tooltip-controls', 'property-tooltip-native', 'treasure-detail-native'):
        path = 'assets/reference/' + name + '-source-manifest.json'
        inputs[path] = hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
    for path in ('unity/Assets/Game/Resources/Treasure/NativeDetail/TextMesh Pro/Assets/Color Gradient Presets/GreenRainbow.asset',
                 'unity/Assets/Game/Resources/Treasure/NativeDetail/TextMesh Pro/Assets/Color Gradient Presets/GreenRainbow.asset.meta',
                 'scripts/record_property_tooltip_runtime.py', 'scripts/test_treasure_detail_native.ps1',
                 'scripts/fixtures/home_property_tooltip_validation.cs',
                 'scripts/fixtures/home_treasure_workbench_validation.cs',
                 'scripts/fixtures/treasure_detail_native_validation.cs',
                 'docs/city-and-home/functions/relics.md', 'docs/city-and-home/buildings/workbench.md'):
        inputs[path] = hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
    paths = []
    for name in ('Official/PropertyTooltipUI', 'Offline/PropertyTooltipUI'):
        folder = ROOT / 'unity/Assets/Game/Runtime' / name
        paths.extend(path for path in folder.rglob('*') if path.is_file())
        paths.append(Path(str(folder) + '.meta'))
    for name in ('Official/WorldUI/WorldPopupWindow.cs',
                 'Official/PartnersUI/Detail/PartnerAdventureUiUtils.cs',
                 'Offline/HomeCurrencyUI/OfflineHomeCurrencyWindows.cs',
                 'Offline/ProfessionUI/OfflineProfessionGradientPresets.cs',
                 'Offline/TreasureUI/OfflineTreasureWindowGroup.cs',
                 'Presentation/Home/HomeHudView.PropertyTooltips.cs',
                 'Presentation/Home/HomeFeatureRuntime.cs', 'Presentation/Home/HomeHudView.cs',
                 'Presentation/Home/Zjcs.Presentation.Home.asmdef'):
        path = ROOT / 'unity/Assets/Game/Runtime' / name
        paths.extend((path, Path(str(path) + '.meta')))
    result = dict(manifest=source.version, inputs=inputs,
        outputs={path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(set(paths))},
        scope='Shared original entry and blessing explanation windows, original list/addition rows and formal city property callbacks.',
        adaptations=[
            'Retain original Dialog type and None mask; attach dialogs to the last panel that can own children.',
            'Share the native window host and original geometry; inject input only into this scene and bind recycled rows before activation.',
            'Reuse the current original property/entry tables and images, existing localization and rank-to-season name service.',
            'Keep resource operations and timer bindings until popup release; explanations do not mutate the character save.'
        ])
    return (json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    raw = build()
    if args.check:
        if not RECEIPT.is_file() or RECEIPT.read_bytes() != raw:
            raise ValueError('Shared property explanation runtime receipt differs')
    else:
        write_output(RECEIPT, raw)
    print('PROPERTY_TOOLTIP_RUNTIME_VERIFIED')
