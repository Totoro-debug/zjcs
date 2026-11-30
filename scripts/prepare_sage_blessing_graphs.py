"""Convert the original True Word Blessing listener and damage gain."""
from pathlib import Path

from current_battle_native_skill_graphs import verified_noise_mask_binding
from official_source import OfficialSource
from prepare_battle_status_orbit_assets import MAPPED
from current_battle_native_status_graphs import build_current_status_graphs


def main():
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    mapped = {
        **MAPPED,
        1200213464: ('EntityLifecycle', 'MyEntity'),
        -109006141: ('EntityActions', 'MyAction'),
        -1481699058: ('BattleStatusPlayables', 'MyFightStatus'),
        -550836577: ('BattleGridItemEntities', 'MyFightStatusProp'),
        -2102852653: ('BattleGridItemEntities', 'MyFightStatusRoundStart'),
        1640720687: ('StorySounds', 'MyPlayableSound'),
    }
    build_current_status_graphs(family='SageBlessingGraphs',catalog_name='sage-blessing-current-status-graphs',
        cache_name='native-conversion',entities=[24395,25119],generator=Path(__file__),
        source_wrappers=[('BattleStatusPlayables','MyFightStatus',False)],script_bindings=mapped,
        shader_prefix='SageBlessingGraph_',external_assets=verified_noise_mask_binding(cache,
            reference_receipt='assets/reference/battle-animation/conqueror-current-graphs-source-manifest.json'))


if __name__ == '__main__':
    main()
