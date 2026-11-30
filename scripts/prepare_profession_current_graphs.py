"""Convert current shared profession statuses and their companion healing entities."""
import json
from pathlib import Path

from current_battle_native_skill_graphs import verified_noise_mask_binding
from current_battle_native_status_graphs import build_current_status_graphs
from official_source import OfficialSource, ROOT
from prepare_battle_scene_appearance_runtime import identity, write_changed


def main():
    cache_name = 'native-conversion'
    shaders = verified_noise_mask_binding(OfficialSource().prepared_path / cache_name)
    entities = [11570, 11571, 11572, 24239, 24489, 25042, 25108, 25115, 25116, 24391]
    paths = {key: f'Prefabs/EcEntity/Fight/FightSkill/{11570 if key in (11571, 11572) else key}/{key}.prefab'
             for key in entities}
    build_current_status_graphs(family='ProfessionGraphs', catalog_name='profession-current-graphs',
        cache_name=cache_name, entities=entities, entity_paths=paths, generator=Path(__file__),
        source_wrappers=[('BattleStatusPlayables', 'MyFightStatus', False),
                         ('BattleGridItemEntities', 'MyFightStatusShieldPersistent', True),
                         ('BattleGridItemEntities', 'MyFightStatusRoundStart', False),
                         ('BattleGridItemEntities', 'MyFightStatusDamageProcess', True),
                         ('BattleGridItemEntities', 'MyFightStatusHitSkill', True),
                         ('BattleGridItemEntities', 'MyFightStatusMoveRange', True),
                         ('BattleGridItemEntities', 'MyFightStatusRoundEnd', True)],
        external_assets=shaders)
    data = ROOT / 'unity/Assets/Game/Resources/Combat/profession-current-graphs.json'
    receipt = ROOT / 'assets/reference/battle-animation/profession-current-graphs-source-manifest.json'
    catalog = json.loads(data.read_bytes())
    auxiliary = [row for row in catalog['graphs'] if row['id'] in (11570, 11571, 11572)]
    catalog['graphs'] = [row for row in catalog['graphs'] if row['id'] not in (11570, 11571, 11572)]
    write_changed(data, json.dumps(catalog, indent=2) + '\n')
    proof = json.loads(receipt.read_bytes())
    proof['auxiliary_entities'] = auxiliary
    proof['outputs'] = [identity(data) if row['path'] == data.relative_to(ROOT).as_posix() else row
                        for row in proof['outputs']]
    write_changed(receipt, json.dumps(proof, ensure_ascii=False, indent=2) + '\n')


if __name__ == '__main__':
    main()
