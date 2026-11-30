"""Convert the current original Psychic Ward cast, impact and persistent effect."""
from pathlib import Path
import argparse

from current_battle_native_skill_graphs import build_current_skill_graphs, verified_noise_mask_binding
from current_battle_native_status_graphs import build_current_status_graphs
from official_apk import ROOT
from official_source import OfficialSource
from prepare_battle_status_orbit_assets import MAPPED


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument('--statuses-only', action='store_true')
    selection.add_argument('--skills-only', action='store_true')
    args = parser.parse_args()
    source = OfficialSource()
    cache_name = 'native-conversion'
    cache = ROOT / '.tools/source-packages/current' / source.version / cache_name
    assets = ROOT / 'unity/Assets/Official/Combat'
    data = ROOT / 'unity/Assets/Game/Resources/Combat'
    receipts = ROOT / 'assets/reference/battle-animation'
    shader = verified_noise_mask_binding(cache,
        reference_receipt='assets/reference/battle-animation/conqueror-current-graphs-source-manifest.json')
    if not args.statuses_only:
        build_current_skill_graphs(
            DEST=assets / 'SagePsychicWardGraphs/Resources/Combat/SagePsychicWardGraphs',
            DATA=data / 'sage-psychic-ward-current-skill-graphs.json',
            RECEIPT=receipts / 'sage-psychic-ward-current-skill-graphs-source-manifest.json',
            GROUPS={
                'skills': ('skill_entity_id', 'MyFightSkill', [11760]),
                'hits': ('hit_entity_id', 'MyFightHitFixed', [11761]),
                'moves': ('action_entity_id', 'MyFightActionSkillMove', []),
                'damages': ('damage_entity_id', 'MyFightDamage', [11762]),
            },
            family='SagePsychicWardGraphs', cache_name=cache_name, generator=Path(__file__),
            external_assets=shader,restore_current_views=True,
        )
    if args.skills_only:
        return
    mapped = {
        **MAPPED,
        1200213464: ('EntityLifecycle', 'MyEntity'),
        -1481699058: ('BattleStatusPlayables', 'MyFightStatus'),
        -109006141: ('EntityActions', 'MyAction'),
        1504869675: ('BattleGridItemEntities', 'MyFightStatusBattleFormulaDamageCustomProps'),
    }
    build_current_status_graphs(family='SagePsychicWardStatusGraphs',
        catalog_name='sage-psychic-ward-current-status-graphs',cache_name=cache_name,
        entities=[24181],generator=Path(__file__),
        source_wrappers=[('BattleStatusPlayables','MyFightStatus',False)],script_bindings=mapped,
        shader_prefix='SagePsychicWardStatusGraph_',external_assets=shader)


if __name__ == '__main__':
    main()
