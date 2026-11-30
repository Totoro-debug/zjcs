"""Convert the current original target missing-health damage passive entity."""
from pathlib import Path

from prepare_battle_status_orbit_assets import MAPPED
from current_battle_native_status_graphs import build_current_status_graphs


def main():
    mapped = dict(MAPPED)
    mapped.update({1200213464: ('EntityLifecycle', 'MyEntity'),
                   -109006141: ('EntityActions', 'MyAction'),
                   -1481699058: ('BattleStatusPlayables', 'MyFightStatus'),
                   2100482724: ('BattleGridItemEntities', 'MyFightStatusHitApplyDamage')})
    build_current_status_graphs(family='SoulBreakerGraphs',catalog_name='soul-breaker-current-graphs',
        cache_name='native-conversion',entities=[25095],generator=Path(__file__),
        source_wrappers=[('BattleStatusPlayables','MyFightStatus',False)],script_bindings=mapped,
        shader_prefix='SoulBreakerGraph_')


if __name__ == '__main__':
    main()
