"""Verify retained cultivation inputs and execute current official arithmetic on them."""
import hashlib
import json
import re

from prepare_skill_pack_growth_reference import write_reference
from prepare_battle_damage_reference import ROOT, CONFIG, identity
from validation_workspace import validation_directory
from verify_first_promotion_skill_sources import verify_recorded_history


def main():
    scope = verify_recorded_history()
    proof_path = ROOT / 'assets/reference/battle-rules/first-promotion-growth-source-manifest.json'
    proof = json.loads(proof_path.read_bytes())
    for record in proof['input']:
        assert identity(ROOT / record['path']) == record, ('Retained growth input changed', record['path'])
    defaults_path = ROOT / 'assets/reference/battle-rules/prop-defaults-source-manifest.json'
    defaults_proof = json.loads(defaults_path.read_bytes())
    defaults_file = ROOT / defaults_proof['output']
    raw = defaults_file.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == defaults_proof['output_sha256'], 'Retained defaults changed'
    text = raw.decode('utf8')
    table_ids = list(map(int, re.findall(r'classId == (\d+)', text)))
    values = re.findall(r'AddMissing\(properties, new\[\] \{ ([\d, ]+) \}, (-?\d+)L\)', text)
    assert len(table_ids) == defaults_proof['row_count'] and len(values) == 1, 'Review the retained defaults format'
    property_ids = [int(value.strip()) for value in values[0][0].split(',')]
    defaults = [dict(ClassId=value, DefaultValue=int(values[0][1]), PropTypes=property_ids) for value in table_ids]
    config = json.loads((CONFIG / 'skill-rules.json').read_bytes())
    rules = json.loads((CONFIG / 'rules.json').read_bytes())
    entities = [row for row in config['tables']['entity_prop'] if row['EntityId'] in scope['configured_entity_ids']]
    skills = [row for row in rules['skill'] if row['ClassId'] in scope['skill_item_ids']]
    wanted_groups = {row['GroupLevelPropId'] for row in entities} | {row['PassiveGroupLevelPropId'] for row in skills}
    groups = [row for row in config['tables']['entity_prop_group_level'] if row['GroupId'] in wanted_groups]
    wanted = {row['LevelPropId'] for row in groups} | {row['RankPropId'] for row in entities}
    wanted.update(row[key] for row in skills for key in ('PassiveRankPropId', 'PassiveRankFactorId'))
    wanted.discard(0)
    data = dict(props={str(key): config['props'][str(key)] for key in wanted}, entities=entities,
                skills=skills, groups=groups, defaults=defaults, configured_entity_ids=scope['configured_entity_ids'],
                ranks=sorted({row['Rank'] for row in rules['skill_rank'] if row['Rank'] > 0}))
    write_reference(validation_directory(), data, dict(configuration_manifest=proof['historical_configuration_manifest'],
        retained_growth=identity(proof_path), retained_defaults=identity(defaults_path), defaults=identity(defaults_file)))
    print('Prepared retained numeric inputs for all 104 skills; current official arithmetic, historical data identities.')


if __name__ == '__main__':
    main()
