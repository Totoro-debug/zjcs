"""Convert the current original flame-momentum listener; child graphs are shared."""
from pathlib import Path

from prepare_battle_status_orbit_assets import MAPPED
from current_battle_native_status_graphs import build_current_status_graphs


def main():
    mapped = dict(MAPPED)
    mapped.update({1200213464: ('EntityLifecycle', 'MyEntity'),
                   -109006141: ('EntityActions', 'MyAction'),
                   -1481699058: ('BattleStatusPlayables', 'MyFightStatus'),
                   -812331650: ('BattleGridItemEntities', 'MyFightStatusLogic')})
    build_current_status_graphs(family='FlameMomentumGraphs',catalog_name='flame-momentum-current-graphs',
        cache_name='native-conversion',entities=[25010],generator=Path(__file__),
        source_wrappers=[('BattleStatusPlayables','MyFightStatus',False)],script_bindings=mapped,
        shader_prefix='FlameMomentumGraph_')


if __name__ == '__main__':
    main()
