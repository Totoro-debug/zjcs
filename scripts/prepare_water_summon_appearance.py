"""Install the fixed-source Water Spirit actor and its original appearance/lifecycle."""
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from prepare_battle_skill_actor import build
from prepare_sage_rock_summon_appearance import verify_combat_tables


def main():
    source = OfficialSource()
    build(3184, cache=source.prepared_path / 'water-summon',
          destination=ROOT / 'unity/Assets/Official/Combat/WaterSummonActor',
          resource_root='Combat/NativeMonsters/SkillActors/WaterSpirit',
          receipt_prefix='water-summon', generator=Path(__file__),
          combat_tables=verify_combat_tables(3184,
              'unity/Assets/Game/Resources/Combat/SkillRules/10071.json'), reuse_verified_shader=False,
          reuse_verified_playable_shader=False, isolate_animator_guids=True,
          inheritance_rule_pack='unity/Assets/Game/Resources/Combat/SkillRules/10071.json',
          entity_paths={'3184': 'Assets/Config/EC/FightMonster_part1.g.bytes'})


if __name__ == '__main__':
    main()
