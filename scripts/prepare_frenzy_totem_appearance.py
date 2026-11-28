"""Install the fixed-source Frenzy Totem actor and its authored lifecycle."""
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from prepare_battle_skill_actor import build
from prepare_sage_rock_summon_appearance import verify_combat_tables


def main():
    rule_pack = 'unity/Assets/Game/Resources/Combat/SkillRules/10080.json'
    source = OfficialSource()
    build(3190, cache=source.prepared_path / 'frenzy-totem',
          destination=ROOT / 'unity/Assets/Official/Combat/FrenzyTotemActor',
          resource_root='Combat/NativeMonsters/SkillActors/FrenzyTotem',
          receipt_prefix='frenzy-totem', generator=Path(__file__),
          combat_tables=verify_combat_tables(3190, rule_pack),
          inheritance_rule_pack=rule_pack, reuse_verified_shader=False,
          reuse_verified_playable_shader=False, isolate_animator_guids=True, replace_common_entities=(3190,),
          entity_paths={'3190': 'Assets/Config/EC/FightMonster_part1.g.bytes'})


if __name__ == '__main__':
    main()
