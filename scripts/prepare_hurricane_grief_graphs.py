"""Convert current original entities and their complete native view dependencies."""
from pathlib import Path

from current_battle_native_skill_graphs import verified_noise_mask_binding, build_current_skill_graphs
from official_apk import ROOT
from current_battle_native_status_graphs import build_current_status_graphs
from official_source import OfficialSource


def main():
    cache_name = 'native-conversion'
    shaders = verified_noise_mask_binding(OfficialSource().prepared_path / cache_name)
    build_current_status_graphs(family='HurricaneGriefGraphs', catalog_name='hurricane-grief-current-graphs',
        cache_name=cache_name, entities=[24488], generator=Path(__file__),
        source_wrappers=[('BattleStatusPlayables', 'MyFightStatus', False), ('BattleGridItemEntities', 'MyFightStatusActionStart', True)],
        external_assets=shaders)
    build_current_skill_graphs(
        DEST=ROOT / 'unity/Assets/Official/Combat/HurricaneGriefSkillGraphs/Resources/Combat/HurricaneGriefSkillGraphs',
        DATA=ROOT / 'unity/Assets/Game/Resources/Combat/hurricane-grief-current-skill-graphs.json',
        RECEIPT=ROOT / 'assets/reference/battle-animation/hurricane-grief-current-skill-graphs-source-manifest.json',
        GROUPS={
            'skills': ('skill_entity_id', 'MyFightSkill', [12660]),
            'hits': ('hit_entity_id', 'MyFightHitFixed', [12661]),
            'moves': ('action_entity_id', 'MyFightActionSkillMove', []),
            'damages': ('damage_entity_id', 'MyFightDamage', []),
        },
        family='HurricaneGriefSkillGraphs', cache_name=cache_name,
        generator=Path(__file__), external_assets=shaders, restore_current_views=True)


if __name__ == '__main__':
    main()
