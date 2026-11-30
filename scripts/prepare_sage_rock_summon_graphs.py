"""Convert the current original Rock Emperor cast, attacks and damage graphs."""
from pathlib import Path

from current_battle_native_skill_graphs import build_current_skill_graphs, verified_noise_mask_binding
from official_apk import ROOT
from official_source import OfficialSource
from current_battle_native_status_graphs import build_current_status_graphs


def main():
    cache_name = 'native-conversion'
    source = OfficialSource()
    cache = ROOT / '.tools/source-packages/current' / source.version / cache_name
    shader = verified_noise_mask_binding(cache)
    build_current_skill_graphs(
        DEST=ROOT / 'unity/Assets/Official/Combat/SageRockSummonGraphs/Resources/Combat/SageRockSummonGraphs',
        DATA=ROOT / 'unity/Assets/Game/Resources/Combat/sage-rock-summon-current-skill-graphs.json',
        RECEIPT=ROOT / 'assets/reference/battle-animation/sage-rock-summon-current-skill-graphs-source-manifest.json',
        GROUPS={
            'skills': ('skill_entity_id', 'MyFightSkill', [12140, 56800, 56810]),
            'hits': ('hit_entity_id', None, [12141, 56801, 56811]),
            'moves': ('action_entity_id', 'MyFightActionSkillMove', []),
            'damages': ('damage_entity_id', 'MyFightDamage', [56802, 56812]),
        },
        family='SageRockSummonGraphs', cache_name=cache_name, generator=Path(__file__),
        external_assets=shader, restore_current_views=True,
    )
    statuses = {12142: '12140', 24216: '24216', 25110: '25110', 25121: '25121'}
    build_current_status_graphs(
        family='SageRockSummonStatuses', catalog_name='sage-rock-summon-current-status-graphs',
        cache_name=cache_name, entities=list(statuses),
        entity_paths={entity: f'Prefabs/EcEntity/Fight/FightSkill/{folder}/{entity}.prefab'
                      for entity, folder in statuses.items()},
        source_wrappers=[('BattleStatusPlayables', 'MyFightStatus', False),
                         ('BattleGridItemEntities', 'MyStatusEnd', True),
                         ('BattleGridItemEntities', 'MyFightGameplayTag', True),
                         ('BattleGridItemEntities', 'MyFightStatusProp', True),
                         ('BattleGridItemEntities', 'MyStatusAutoRemove', True),
                         ('BattleGridItemEntities', 'MyFightStatusRoundStart', False)],
        generator=Path(__file__), external_assets=shader, shader_prefix='SageRockSummonStatus_')



if __name__ == '__main__':
    main()
