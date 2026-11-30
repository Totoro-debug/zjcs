"""Convert current original status entities and their managed view registry."""
from pathlib import Path

from current_battle_native_skill_graphs import verified_noise_mask_binding
from current_battle_native_status_graphs import build_current_status_graphs
from official_source import OfficialSource


def main():
    cache_name = 'native-conversion'
    shaders = verified_noise_mask_binding(OfficialSource().prepared_path / cache_name,
        reference_receipt='assets/reference/battle-animation/conqueror-current-graphs-source-manifest.json')
    build_current_status_graphs(family='FlameSoulGraphs', catalog_name='flame-soul-current-graphs',
        cache_name=cache_name, entities=[24386], generator=Path(__file__),
        source_wrappers=[('BattleStatusPlayables', 'MyFightStatus', False), ('BattleGridItemEntities', 'MyFightStatusProp', True)],
        external_assets=shaders)


if __name__ == '__main__':
    main()
