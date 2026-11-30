"""Convert current wind-orb states and their original shared-stack native views."""
from pathlib import Path

from current_battle_native_skill_graphs import verified_noise_mask_binding
from current_battle_native_status_graphs import build_current_status_graphs
from official_source import OfficialSource


def main():
    cache_name = 'native-conversion'
    shaders = verified_noise_mask_binding(OfficialSource().prepared_path / cache_name)
    build_current_status_graphs(family='WindOrbGraphs', catalog_name='wind-orb-current-graphs',
        cache_name=cache_name, entities=[25096, 24385, 24069, 24065], generator=Path(__file__),
        source_wrappers=[('BattleStatusPlayables', 'MyFightStatus', False),
                         ('BattleGridItemEntities', 'MyFightStatusHitSkill', True),
                         ('BattleGridItemEntities', 'MyFightStatusRoundBeforeEnd', True),
                         ('BattleGridItemEntities', 'MyFightStatusShareStack', True),
                         ('BattleGridItemEntities', 'MyFightGameplayTag', True),
                         ('BattleGridItemEntities', 'MyFightStatusStackChange', True),
                         ('BattleGridItemEntities', 'MyFightStatusHitDmgAddPer', True)],
        external_assets=shaders)


if __name__ == '__main__':
    main()
