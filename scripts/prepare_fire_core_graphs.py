"""Convert the current original fire core burst skill and hit graphs."""
from pathlib import Path

from current_battle_native_skill_graphs import build_current_skill_graphs, verified_noise_mask_binding
from official_apk import ROOT
from official_source import OfficialSource


def main():
    cache_name = 'native-conversion'
    shaders = verified_noise_mask_binding(OfficialSource().prepared_path / cache_name,
        reference_receipt='assets/reference/battle-animation/conqueror-current-graphs-source-manifest.json')
    build_current_skill_graphs(
        DEST=ROOT / 'unity/Assets/Official/Combat/FireCoreSkillGraphs/Resources/Combat/FireCoreSkillGraphs',
        DATA=ROOT / 'unity/Assets/Game/Resources/Combat/fire-core-current-skill-graphs.json',
        RECEIPT=ROOT / 'assets/reference/battle-animation/fire-core-current-skill-graphs-source-manifest.json',
        GROUPS={
            'skills': ('skill_entity_id', 'MyFightSkill', [10540]),
            'hits': ('hit_entity_id', 'MyFightHitFixed', [10541]),
            'moves': ('action_entity_id', 'MyFightActionSkillMove', []),
            'damages': ('damage_entity_id', 'MyFightDamage', []),
        },
        family='FireCoreSkillGraphs', cache_name=cache_name, generator=Path(__file__),
        external_assets=shaders, restore_current_views=True,
    )


if __name__ == '__main__':
    main()
