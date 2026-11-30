"""Convert the original Dark Star Arrival listener and its three random gains."""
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
    build_current_status_graphs(family='SageDarkStarGraphs',catalog_name='sage-dark-star-current-status-graphs',
        cache_name='native-conversion',entities=[24396,24398,24399,25120],generator=Path(__file__),
        source_wrappers=[('BattleStatusPlayables','MyFightStatus',False)],script_bindings=mapped,
        shader_prefix='SageDarkStarGraph_',external_assets=verified_noise_mask_binding(cache,
            reference_receipt='assets/reference/battle-animation/conqueror-current-graphs-source-manifest.json'))


if __name__ == '__main__':
    main()
