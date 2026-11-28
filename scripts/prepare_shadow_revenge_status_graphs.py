"""Restore the fixed-source fatal listener, spectral form and direct death views."""
from pathlib import Path

from current_battle_native_status_graphs import build_current_status_graphs


if __name__ == '__main__':
    build_current_status_graphs(
        family='ShadowRevengeStatusGraphs', catalog_name='shadow-revenge-current-status-graphs',
        cache_name='shadow-revenge', entities=[25065, 24300, 24301, 24000],
        source_wrappers=[('BattleStatusPlayables', 'MyFightStatus', False),
            ('BattleGridItemEntities', 'MyFightStatusHpLimit', True),
            ('BattleGridItemEntities', 'MyFightStatusDie', True),
            ('BattleGridItemEntities', 'MyFightStatusDamageGetType', True),
            ('BattleGridItemEntities', 'MyFightStatusGlobalRoundUpdate', True),
            ('BattleGridItemEntities', 'MyFightStatusHitApplyDamage', True),
            ('BattleGridItemEntities', 'MyStatusEnd', True)],
        generator=Path(__file__))
