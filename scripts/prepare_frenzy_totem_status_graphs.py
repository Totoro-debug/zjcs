"""Restore the original Frenzy Totem aura and its applied property status views."""
from pathlib import Path
from current_battle_native_status_graphs import build_current_status_graphs


if __name__ == '__main__':
    build_current_status_graphs(family='FrenzyTotemStatusGraphs',
        catalog_name='frenzy-totem-current-status-graphs', cache_name='frenzy-totem',
        entities=[25107, 24193, 24387],
        source_wrappers=[('BattleStatusPlayables', 'MyFightStatus', False),
            ('BattleGridItemEntities', 'MyFightStatusProp', False),
            ('BattleGridItemEntities', 'MyFightStatusRoundInterval', False),
            ('BattleGridItemEntities', 'MyFightStatusMoveRange', False)],
        generator=Path(__file__))
