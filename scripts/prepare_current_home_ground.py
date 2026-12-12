"""Stage selectable original Home grounds with the actual shared runtime controllers."""
from official_source import current_version
import argparse
import json
from pathlib import Path

from current_home_furniture_stage import stage_furniture
from home_native_staged_install import install_home_stage
from native_spine_assets import sha
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_home_outside import HouseOutsideBinding

BUNDLE = 'defaultpackage_assets_prefabs_home_dynamic_theme_ground.bundle'
DESTINATION = ROOT / 'unity/Assets/Official/Home/Ground/Current'
RECEIPT = ROOT / 'assets/reference/home-ground-native-source-manifest.json'


class GroundBinding(HouseOutsideBinding):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs, audio_cache_name='home-ground-audio',
            audio_packages=('wwisebnk_assets_wwisedata_android_ui_sfx_01_pck.rawfile',))

    def register_scripts(self):
        runtime = ROOT / 'unity/Assets/Game/Runtime/Official'
        self.extra_scripts.update({
            'HomeVisitorManagerMono': runtime / 'HomeVisitorHost/HomeVisitorManagerMono.cs',
            'HomeNpcVisitorView': runtime / 'HomeVisitorViews/HomeNpcVisitorView.cs',
            'HomePlayerVisitorView': runtime / 'HomeVisitorViews/HomePlayerVisitorView.cs',
            'AppearanceSystem.Runtime.AppearanceMecanim': runtime / 'CombatAppearance/AppearanceMecanim.cs',
            'AppearanceSystem.Runtime.AppearanceCharacter': runtime / 'CombatAppearance/AppearanceCharacter.cs',
            'AppearanceSystem.PlayerAnimatorAppearance': runtime / 'CombatAppearance/PlayerAnimatorAppearance.cs',
            'AppearanceRendererPartHandler': runtime / 'ProfessionUI/AppearanceRendererPartHandler.cs',
            'AppearanceSystem.Runtime.AppearanceSkinClip': runtime / 'ProfessionUI/AppearanceSkinClip.cs',
            'HomePlayerSpineLightAtten': ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI/ProfessionNativeHomeLightAttenuation.cs',
            'AttachAgent': runtime / 'StoryAttachment/AttachAgent.cs',
            'Home.Skin.HomeWeatherSnow': runtime / 'HomeWeather/HomeWeatherSnow.cs',
            'HomeVisitorSpotManager': runtime / 'HomeVisitorSpots/HomeVisitorSpotManager.cs',
            'HomeVisitorSpotData': runtime / 'HomeVisitorSpots/HomeVisitorSpotData.cs',
            'HomeVisitor': runtime / 'HomeVisitorEntrance/HomeVisitor.cs',
            'CountRedDotSprite': runtime / 'HomeVisitorEntrance/CountRedDotSprite.cs',
            'HomeRandomReward': runtime / 'HomeRandomRewardItems/HomeRandomReward.cs',
            'HomeRandomRewardSlotData': runtime / 'HomeRandomRewardItems/HomeRandomRewardSlotData.cs',
            'HomeRandomAnimalRewardItem': runtime / 'HomeRandomRewardItems/HomeRandomAnimalRewardItem.cs',
            'HomeRandomClutterRewardItem': runtime / 'HomeRandomRewardItems/HomeRandomClutterRewardItem.cs',
            'CullingGroupWrapper': runtime / 'World/NativeEnvironment/CullingGroupWrapper.cs',
            'Spine.Extension.RenderExistingMesh': runtime / 'HomeFurniture/RenderExistingMesh.cs',
            'Spine.Unity.SkeletonRendererCustomMaterials': ROOT / 'unity/Assets/Spine/Runtime/spine-unity/Components/SkeletonRendererCustomMaterials/SkeletonRendererCustomMaterials.cs',
        })
        super().register_scripts()

    def replace(self, value):
        if isinstance(value, dict) and set(value) == {'class', 'ns', 'asm'} and value['class'] in (
                'TipDotHomeHasNpcConditionNode', 'TipDotHomeHasBlessingCardItemConditionNode'):
            return dict(value, ns='Zjcs.Official.HomeVisitorPresenceTips', asm='Zjcs.Official.HomeVisitorPresenceTips')
        return super().replace(value)


def stage(work):
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Use the selected original ground source')
    catalog_path = ROOT / 'unity/Assets/Game/Resources/Home/EntityCreation/catalog.json'
    catalog = json.loads(catalog_path.read_bytes())
    themes = [row for row in catalog['ThemeSkins'] if row['ThemeType'] == 4]
    ids = {row['SkinItemId'] for row in themes}
    weather = [row for row in catalog['WeatherOverrides'] if row['SkinId'] in ids]
    names = tuple(dict.fromkeys(row['PrefabName'] for row in (*themes, *weather)))
    if not themes or not names or any(not name for name in names):
        raise ValueError('The original ground selection is incomplete')
    result = stage_furniture(work, cache_name='home-ground-native', bundle=BUNDLE,
        prefabs=tuple('Prefabs/Home/Dynamic/Theme/Ground/' + name + '.prefab' for name in names),
        destination=DESTINATION, previous_receipt=RECEIPT if RECEIPT.exists() else None,
        guid_prefix='zjcs:home-ground-current:', receipt_name='current-ground-staged.json',
        generator=Path(__file__), binding_factory=GroundBinding,
        binding_inputs=tuple(ROOT / 'scripts' / name for name in ('prepare_current_home_houses.py',
            'prepare_current_home_outside.py', 'home_native_furniture_builder.py')))
    result['inputs'][catalog_path.relative_to(ROOT).as_posix()] = sha(catalog_path.read_bytes())
    condition = ROOT / 'assets/reference/home-visitor-presence-tips-source-manifest.json'
    result['inputs'][condition.relative_to(ROOT).as_posix()] = sha(condition.read_bytes())
    result['configured_themes'] = themes
    result['configured_weather_overrides'] = weather
    result['scope'] = 'Original selectable ground resource closure. Integrated visitors, local pickups and complete scene verification remain separate.'
    (work / 'current-ground-staged.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--stage', type=Path)
    action.add_argument('--install', type=Path)
    args = parser.parse_args()
    if args.install:
        install_home_stage(args.install, staged_name='current-ground-staged.json', destination=DESTINATION,
            receipt=RECEIPT, prefix='native-home-ground', generator=Path(__file__))
    else:
        stage(args.stage)
