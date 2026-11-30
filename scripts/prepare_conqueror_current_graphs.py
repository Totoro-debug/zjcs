"""Convert verified current native status graphs for the conqueror profession."""
from pathlib import Path

from prepare_battle_status_orbit_assets import MAPPED
from current_battle_native_status_graphs import build_current_status_graphs


def main():
    mapped = dict(MAPPED)
    mapped.update({1200213464: ('EntityLifecycle', 'MyEntity'),
                   -109006141: ('EntityActions', 'MyAction'),
                   -1481699058: ('BattleStatusPlayables', 'MyFightStatus'),
                   -2102852653: ('BattleGridItemEntities', 'MyFightStatusRoundStart')})
    build_current_status_graphs(family='ConquerorGraphs',catalog_name='conqueror-current-graphs',
        cache_name='native-conversion',entities=[24235],generator=Path(__file__),
        source_wrappers=[('BattleStatusPlayables','MyFightStatus',False)],script_bindings=mapped,
        shader_prefix='ConquerorGraph_')


if __name__ == '__main__':
    main()
