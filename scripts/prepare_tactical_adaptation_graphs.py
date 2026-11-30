"""Convert current original entities and their complete native view dependencies."""
from pathlib import Path

from current_battle_native_skill_graphs import verified_noise_mask_binding
from current_battle_native_status_graphs import build_current_status_graphs
from official_source import OfficialSource


def main():
    cache_name = 'native-conversion'
    shaders = verified_noise_mask_binding(OfficialSource().prepared_path / cache_name)
    build_current_status_graphs(family='TacticalAdaptationGraphs', catalog_name='tactical-adaptation-current-graphs',
        cache_name=cache_name, entities=[25118, 24393, 24394], generator=Path(__file__),
        source_wrappers=[('BattleStatusPlayables', 'MyFightStatus', False), ('BattleGridItemEntities', 'MyFightStatusMoveRange', True), ('BattleGridItemEntities', 'MyFightStatusProp', True)],
        external_assets=shaders)


if __name__ == '__main__':
    main()
