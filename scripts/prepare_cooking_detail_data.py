"""Project current original item metadata, scope entries and cooking rule tips."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import uuid

from official_source import ROOT, OfficialSource
from official_apk import Apk
from official_tables import Constructors
from prepare_pet_item_detail_native import enum_names
from npc_travel_language import language
from prepare_pet_score_chest_preview import original_method

DEST = ROOT / 'unity/Assets/Game/Resources/Cooking/cooking-detail-current.json'
RECEIPT = ROOT / 'assets/reference/cooking-detail-data-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build(reference_work=None):
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    constructors = Constructors(code)
    parsers = {name.rsplit('/', 1)[-1]: kind for kind, name in
        re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    inputs, proofs, tables = {}, {}, {}
    cooking_path = ROOT / 'unity/Assets/StreamingAssets/Cooking/cooking.json'
    cooking = json.loads(cooking_path.read_bytes())
    current = ROOT / 'assets/reference/current-cooking-data-source-manifest.json'
    prior = json.loads(current.read_bytes())
    outputs = prior['outputs']
    if isinstance(outputs, list):
        outputs = {row['path']: row['sha256'] for row in outputs}
    if cooking['manifest'] != source.version or outputs[cooking_path.relative_to(ROOT).as_posix()] != sha(cooking_path.read_bytes()):
        raise ValueError('Use the verified current cooking item closure')
    inputs.update({path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in (cooking_path, current)})
    with Apk.current() as apk:
        for name in ('game_settings', 'item', 'rule_tip', 'status_effect_scope', 'auction_goods', 'item_count_limit', 'entry', 'prop_cfg'):
            obj = apk.asset('config_luban', '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            tables[name] = constructors.table(raw, parsers[name])
            proofs[name] = dict(source=apk.provenance(obj), payload_sha256=sha(raw), constructor=parsers[name])
    settings = tables['game_settings']
    common = code / 'common-source/Common'
    types, qualities, props = (enum_names(common / (name + '.cs')) for name in ('ItemType', 'Quality', 'PropType'))
    wanted = {row['id'] for row in cooking['items']}
    items = [row for row in tables['item'] if row['ClassId'] in wanted]
    if {row['ClassId'] for row in items} != wanted:
        raise ValueError('Restore every original cooking detail item')
    count_limits = {row['ClassId']: row for row in tables['item_count_limit']}
    auction = {row['ClassId'] for row in tables['auction_goods']}
    keys = {'ui_common_comma', 'ui_cooking_use_formula', 'ui_cooking_use', '{0}', 'ui_common_prop_plus', 'ui_space_before_value', 'ui_common_contrast_1'}
    definitions = []
    for row in items:
        number = row['ClassId']
        description = ('item_desc_skillpiece' if row['ItemType'] in settings['SkillPieceTypes'] else
            'treasure_piece_desc' if types[row['ItemType']] == 'TreasurePiece' else f'item_{number}_desc')
        item = dict(Id=number, NameKey=f'item_{number}_name', DescriptionKey=description,
            FunctionDescriptionKey=f'item_{number}_func_desc', TypeKey='ItemType.' + types[row['ItemType']],
            ShowUseDetail=row['ShowUseDetail'], ShowPlayerItemCount=row['ShowPlayerItemCount'],
            CanSplit=bool(row['RecycleReward']), IsAuctionable=number in auction,
            IsCountLimit=number in count_limits, MaxCount=count_limits.get(number, {}).get('MaxCount', 0),
            HasOutputAdditionGroup=number in (settings['OutputAdditionSetting']['ItemOutputGroupTypeDict'] or {}))
        definitions.append(item)
        keys.update(item[name] for name in ('NameKey', 'DescriptionKey', 'FunctionDescriptionKey', 'TypeKey'))
        keys.add('Quality.' + qualities[row['Quality']])
    effects_path = ROOT / 'unity/Assets/Game/Resources/Cooking/cooking-effects-current.json'
    effects_proof = ROOT / 'assets/reference/current-cooking-effect-data-source-manifest.json'
    effect_record = json.loads(effects_proof.read_bytes())
    if effect_record['outputs'][effects_path.relative_to(ROOT).as_posix()] != sha(effects_path.read_bytes()):
        raise ValueError('Use verified current cooking effect scopes')
    effects = json.loads(effects_path.read_bytes())
    scope_ids = {row['Id'] for row in effects['Scopes']}
    scopes = [dict(Id=row['Id'], EntryId=row['EntryId']) for row in tables['status_effect_scope'] if row['Id'] in scope_ids]
    entries = {settings['CookingBuffCommonEntryId']} | {row['EntryId'] for row in scopes}
    entry_rows = [row for row in tables['entry'] if row['Id'] in entries]
    if {row['Id'] for row in entry_rows} != entries or {row['Id'] for row in scopes} != scope_ids:
        raise ValueError('Restore all original cooking scope entries')
    for entry in entries:
        keys.update((f'entry_{entry}_name', f'entry_{entry}_desc'))
    keys.update('status_effect_scope_name_' + str(number) for number in scope_ids)
    rules = [row for row in tables['rule_tip'] if row['RuleKey'] == 'CookingPropEffectFullRule']
    if not rules or sum(row['Order'] == 0 for row in rules) != 1:
        raise ValueError('Restore the original cooking full-effect rule group')
    keys.update('rule_tip_' + row['RuleKey'] + '_' + str(row['Order']) for row in rules)
    prop_names = {number: name for number, name in props.items()}
    # The detail controller requests the configured raw property type, including
    # percentages, rather than the description module's base-property name.
    numeric_path = effects_path.with_name('cooking-skill-properties-current.json')
    if effect_record['outputs'][numeric_path.relative_to(ROOT).as_posix()] != sha(numeric_path.read_bytes()):
        raise ValueError('Use the verified current cooking skill property input')
    numeric = json.loads(numeric_path.read_bytes())
    used_props = {int(key) for row in numeric['tables']['entity_prop'] for key in row['PropFactors']}
    used_props.update(number for row in effects['Recipes'] for number in row['Effect']['PropTypes'])
    migrated_props = ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/ProfessionPropertyType.cs'
    migrated_text = migrated_props.read_text('utf-8-sig')
    for number in used_props:
        if not re.search(r'\b' + prop_names[number] + r'\s*=\s*' + str(number) + r'\b', migrated_text):
            raise ValueError('Reconcile the shared current property identity: ' + prop_names[number])
        keys.add('PropType.' + prop_names[number])
    texts, origins = language(keys - {'{0}'}, source)
    inputs.update(origins)
    required = {row['NameKey'] for row in definitions} | {'ui_common_comma', 'ui_common_contrast_1'}
    required.update('rule_tip_' + row['RuleKey'] + '_' + str(row['Order']) for row in rules)
    required.update('PropType.' + prop_names[number] for number in used_props)
    if required - texts.keys():
        raise ValueError('Restore current cooking detail language: ' + repr(required - texts.keys()))
    texts['{0}'] = '{0}'
    pending = {key for value in texts.values() for key in re.findall(r'\{([^{}]+)\}', value)
        if not key.isdigit() and key != 'c'} - texts.keys()
    while pending:
        more, origins = language(pending, source)
        if pending - more.keys():
            raise ValueError('Restore current cooking detail aliases: ' + repr(pending - more.keys()))
        inputs.update(origins)
        texts.update(more)
        pending = {key for value in more.values() for key in re.findall(r'\{([^{}]+)\}', value)
            if not key.isdigit() and key != 'c'} - texts.keys()
    consumed = [common / (name + '.cs') for name in ('ItemType', 'Quality', 'PropType', 'RuleTipInfoParser', 'LanguageUtils')]
    for name in constructors.sources:
        path = constructors.source_root / (name + '.cs')
        consumed.append(path if path.is_file() else constructors.source_root.parent / 'Common.LubanGen' / (name + '.cs'))
    inputs.update(source.verify_code_files(consumed))
    for path in (Path(__file__), effects_path, effects_proof, numeric_path, migrated_props):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    language_source = (common / 'LanguageUtils.cs').read_text('utf-8-sig')
    methods = {signature: sha(original_method(language_source, signature).encode()) for signature in (
        'public static string GetCookingVaildShowScopesName(', 'public static string GetStatusEffectVaildShowScopesName(',
        'public static void SetItemFuncDesc(', 'public static string GetPropTypeNameKey(')}
    payload = dict(Manifest=source.version, Items=definitions, Scopes=scopes, Entries=entry_rows,
        CookingBuffCommonEntryId=settings['CookingBuffCommonEntryId'], Rules=rules,
        Texts=[dict(Key=key, Value=value) for key, value in sorted(texts.items())])
    raw = (json.dumps(payload, ensure_ascii=False, separators=(',', ':')) + '\n').encode()
    meta = ('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:cooking-detail-current').hex + '\n').encode()
    outputs = {DEST: raw, Path(str(DEST) + '.meta'): meta}
    # Property formatting uses the same shared native binding as other role
    # windows. Include every current definition, not a treasure-only subset.
    property_path = DEST.with_name('cooking-property-ui-current.json')
    property_payload = dict(prop_cfg=tables['prop_cfg'], entry=[dict(Id=row['Id'], Icon=row['Icon']) for row in tables['entry']])
    outputs[property_path] = (json.dumps(property_payload, ensure_ascii=False, separators=(',', ':')) + '\n').encode()
    outputs[Path(str(property_path) + '.meta')] = ('fileFormatVersion: 2\nguid: '
        + uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:cooking-property-ui-current').hex + '\n').encode()
    record = dict(manifest=source.version, inputs=inputs, tables=proofs, methods=methods,
        absent_text_keys=sorted(keys - texts.keys()),
        outputs={path.relative_to(ROOT).as_posix(): sha(value) for path, value in outputs.items()},
        scope='Original cooking item detail metadata, complete shared property-format definitions, scope entry identities, rule tips and raw-property text; source navigation and gameplay transactions remain with their actual owners.')
    outputs[RECEIPT] = (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode()
    if reference_work is not None:
        work = reference_work.resolve()
        if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
            raise ValueError('Use an owned detail reference workspace')
        (work / 'cooking-detail-reference-inputs.json').write_text(json.dumps(dict(Items=items,
            SkillPieceTypes=settings['SkillPieceTypes']), ensure_ascii=False), encoding='utf8')
    return outputs


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--reference-work', type=Path)
    args = parser.parse_args()
    prior = json.loads(RECEIPT.read_bytes()).get('outputs', {}) if RECEIPT.exists() else {}
    for path, raw in build(args.reference_work).items():
        if args.check:
            if not path.exists() or path.read_bytes() != raw:
                raise ValueError('Cooking detail data differs: ' + str(path))
        else:
            if path != RECEIPT and path.exists() and path.read_bytes() != raw and sha(path.read_bytes()) != prior.get(path.relative_to(ROOT).as_posix()):
                raise ValueError('Preserve another cooking detail data edit: ' + str(path))
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
    print('Verified original cooking detail metadata and rule language', flush=True)
