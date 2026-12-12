"""Stage the six complete current house themes with their original component bindings."""
from official_source import current_version
import argparse
import json
from pathlib import Path

from current_home_furniture_stage import stage_furniture
from home_native_furniture_builder import HomeNativeFurnitureBinding
from home_native_prefab import load_mesh, load_text
from official_apk import ROOT
from official_source import OfficialSource


NAMES = ('House', 'HouseChristmas', 'HouseChineseStyle', 'House1stAnniversary',
         'HouseChineseOdyssey', 'HouseHalloween')
DESTINATION = ROOT / 'unity/Assets/Official/Home/House/Current'


class HouseBinding(HomeNativeFurnitureBinding):
    def __init__(self, *args, **kwargs):
        runtime = ROOT / 'unity/Assets/Game/Runtime/Official'
        super().__init__(*args, **kwargs, extra_scripts={
            'HomeSlotEntityData': runtime / 'HomeEntityRuntime/HomeSlotEntityData.cs',
            'HomeLightController': runtime / 'HomeModelEnvironment/HomeLightController.cs',
            'Home.EnvDrive.HomeTimeDriveClock': runtime / 'HomeModelEnvironment/HomeTimeDriveClock.cs',
            'HomeMutexLightLayer': runtime / 'HomeRelations/HomeMutexLightLayer.cs',
        })

    def load(self, source_guid):
        if source_guid in self.redirects:
            return self.redirects[source_guid]
        original = self.objects.get(source_guid)
        if original is not None and original.type.name == 'TextAsset':
            result = load_text(self, source_guid, original)
        elif original is not None and original.type.name == 'Mesh':
            result = load_mesh(self, source_guid, original)
        else:
            return super().load(source_guid)
        result['guid'] = self._namespace_guid(result['guid'])
        return result


def stage(work):
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Current house migration requires the selected current source')
    original_code = source.prepared_path / 'official-code/client-source'
    inputs = source.verify_code_files([original_code / (name + '.cs') for name in (
        'HomeLight', 'HomeLightOverride', 'HomeLightBehaviourOverride', 'HomeLightTimeConfig',
        'BehaviourActTiming', 'PlayerBehaviourNotifyData', 'HomeDayTime', 'HomeEnvironmentConfig',
        'HomeLightController', 'HomeEnvironmentUtils', 'Home.EnvDrive/HomeTimeDriveClock',
        'HomeSlotEntityData', 'HomeEntityManager', 'HomeEntityManagerMono')])
    result = stage_furniture(work, cache_name='home-house-native',
        bundle='defaultpackage_assets_prefabs_home_dynamic_theme_house.bundle',
        prefabs=tuple('Prefabs/Home/Dynamic/Theme/House/' + name + '.prefab' for name in NAMES),
        destination=DESTINATION,
        previous_receipt=ROOT / 'assets/reference/home-house-native-source-manifest.json',
        guid_prefix='zjcs:home-house-current:', receipt_name='current-house-staged.json',
        generator=Path(__file__), binding_factory=HouseBinding)
    result['inputs'].update(inputs)
    result['scope'] = ('Complete original house resource closure staged for isolated runtime validation; '
                       'formal city theme replacement, actor schedules and furniture rebinding remain separate.')
    (work / 'current-house-staged.json').write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', type=Path, required=True,
                        help='Existing owned output/validation workspace; runtime assets are not modified')
    stage(parser.parse_args().stage)
