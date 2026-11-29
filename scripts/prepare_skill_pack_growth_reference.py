"""Execute the selected official growth methods for a verified scoped skill pack."""
import argparse
import hashlib
import json

import prepare_battle_arc_growth_reference as growth
import prepare_battle_damage_reference as original
from official_source import OfficialSource
from prepare_profession_skill_rule_pack import build
from validation_workspace import validation_directory


def write_reference(work, data, provenance):
    source = OfficialSource()
    original.CURRENT = source.prepared_path
    original.SOURCE = source.prepared_path / 'official-code/common-source/Common'
    original.USED.clear()
    reference = growth.generate().replace('public static class Reference {', 'public static partial class Reference {')
    from prepare_first_promotion_growth_reference import PASSIVE
    reference += PASSIVE
    code_identity = source.verify_code_files(sorted(original.USED))
    (work / 'first-promotion-growth-reference.cs').write_text(reference, encoding='utf8')
    (work / 'first-promotion-growth-input.json').write_text(json.dumps(data), encoding='utf8')
    (work / 'skill-pack-growth-source.json').write_text(json.dumps(dict(
        formula_manifest=source.version, **provenance, verified_code=code_identity,
        reference_sha256=hashlib.sha256(reference.encode()).hexdigest()), indent=2), encoding='utf8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--item', type=int, required=True)
    args = parser.parse_args()
    work = validation_directory()
    pack_path = original.ROOT / f'unity/Assets/Game/Resources/Combat/SkillRules/{args.item}.json'
    receipt_path = pack_path.with_name(pack_path.stem + '-source-manifest.json')
    receipt = json.loads(receipt_path.read_bytes())
    payload, rebuilt_receipt = build(args.item, receipt['source_spec']['path'])
    assert payload == pack_path.read_bytes(), 'Selected skill pack payload differs from official inputs'
    assert receipt == rebuilt_receipt, 'Selected skill pack source receipt differs from the current extraction'
    pack = json.loads(payload)
    assert pack.get('scope_numeric'), 'The oracle requires a scoped numeric pack'
    source = OfficialSource()
    assert pack['manifest'] == source.version, 'Use the configured current source'
    rules = json.loads((original.CONFIG / 'rules.json').read_bytes())
    skills = [row for row in rules['skill'] if row['ClassId'] == args.item]
    assert len(skills) == 1 and not skills[0]['PassivePropFactors'], 'Use an active skill without passive property factors'
    data = dict(props=pack['props'], groups=pack['tables']['entity_prop_group_level'],
                entities=pack['tables']['entity_prop'], defaults=[], skills=skills,
                configured_entity_ids=sorted(map(int, pack['entities'])),
                ranks=sorted({row['Rank'] for row in rules['skill_rank'] if row['Rank'] > 0}))
    # The pack's raw rows already carry the selected parser's explicit zero values
    # and defaults; do not apply a different version's defaults in the oracle.
    write_reference(work, data, dict(configuration_manifest=pack['manifest'], item_id=args.item,
                                     pack=original.identity(pack_path)))
    print('Prepared selected official growth methods for skill', args.item)


if __name__ == '__main__':
    main()
