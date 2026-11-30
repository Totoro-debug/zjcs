"""Convert the current original fear status graph and its full native closure."""
from pathlib import Path

from prepare_battle_status_orbit_assets import MAPPED
from current_battle_native_status_graphs import build_current_status_graphs


def main():
    mapped = dict(MAPPED)
    mapped.update({1200213464: ('EntityLifecycle', 'MyEntity'),
                   -109006141: ('EntityActions', 'MyAction'),
                   -1481699058: ('BattleStatusPlayables', 'MyFightStatus')})
    build_current_status_graphs(family='FearGraphs',catalog_name='fear-current-graphs',
        cache_name='native-conversion',entities=[24194],generator=Path(__file__),
        source_wrappers=[('BattleStatusPlayables','MyFightStatus',False)],script_bindings=mapped,
        shader_prefix='FearGraph_')


if __name__ == '__main__':
    main()
