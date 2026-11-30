"""Convert the current original Chaos Rune and shared confusion graphs."""
from pathlib import Path

from battle_native_script_bindings import shared_bindings
from current_battle_native_skill_graphs import build_current_skill_graphs, verified_noise_mask_binding
from official_apk import ROOT
from official_source import OfficialSource
from current_battle_native_status_graphs import build_current_status_graphs


def main():
    manifest = OfficialSource().version
    cache_name = 'native-conversion'
    cache = ROOT / '.tools/source-packages/current' / manifest / cache_name
    shaders = verified_noise_mask_binding(cache,
        reference_receipt='assets/reference/battle-animation/conqueror-current-graphs-source-manifest.json')
    build_current_skill_graphs(
        DEST=ROOT / 'unity/Assets/Official/Combat/ChaosRuneSkillGraphs/Resources/Combat/ChaosRuneSkillGraphs',
        DATA=ROOT / 'unity/Assets/Game/Resources/Combat/chaos-rune-current-skill-graphs.json',
        RECEIPT=ROOT / 'assets/reference/battle-animation/chaos-rune-current-skill-graphs-source-manifest.json',
        GROUPS={
            'skills': ('skill_entity_id', 'MyFightSkill', [11380]),
            'hits': ('hit_entity_id', 'MyFightHitFixed', [11381]),
            'moves': ('action_entity_id', 'MyFightActionSkillMove', []),
            'damages': ('damage_entity_id', 'MyFightDamage', [11382]),
        },
        family='ChaosRuneSkillGraphs', cache_name=cache_name, generator=Path(__file__),
        external_assets=shaders,restore_current_views=True,
    )

    bindings = shared_bindings()
    mapped = {key: bindings['MAPPED'][key] for key in (-253978515, -1107144664, -1247969075, 768753278)}
    mapped[-1481699058] = ('BattleStatusPlayables', 'MyFightStatus')
    build_current_status_graphs(family='ConfusionGraphs',catalog_name='confusion-current-graphs',
        cache_name=cache_name,entities=[24217],generator=Path(__file__),
        source_wrappers=[('BattleStatusPlayables','MyFightStatus',False)],script_bindings=mapped,
        external_assets=shaders)


if __name__ == '__main__':
    main()
