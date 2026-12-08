"""Project pinned cooking effect descriptions and their actual numeric inputs."""
import argparse
import copy
import hashlib
import json
import re
import uuid
from pathlib import Path

from npc_travel_language import language
from official_apk import Apk
from official_bundle_reader import OfficialBundleReader
from official_source import ROOT, OfficialSource
from official_tables import Constructors
from prepare_pet_item_detail_native import enum_names
from prepare_pet_score_chest_preview import original_method
from prepare_unity_character_catalog import decode_level_props

DEST = ROOT / 'unity/Assets/Game/Resources/Cooking'
RECEIPT = ROOT / 'assets/reference/current-cooking-effect-data-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n').encode()


def prepare(check=False, reference_work=None):
    source = OfficialSource()
    constructors = Constructors(source.prepared_path / 'official-code')
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
        re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    tables, table_proofs = {}, {}
    names = ('cooking', 'status_effect', 'status_effect_scope', 'entity_prop',
        'entity_prop_group_level', 'cooking_prop_effect_full', 'item', 'level_prop_default_value')
    with Apk.current() as apk:
        for name in names:
            obj = apk.asset('config_luban', '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            tables[name] = constructors.table(raw, mapping[name])
            table_proofs[name] = dict(source=apk.provenance(obj), payload_sha256=sha(raw),
                object_sha256=sha(obj.get_raw_data()), constructor=mapping[name])
    cooking = tables['cooking']
    items = {row['ClassId']: row for row in tables['item']}
    status_ids = {effect['StatusEffectId'] for row in cooking for effect in row['EffectInfos'].values()
        if effect['_type'] == 'CookingExtraInfoBuff'}
    statuses = [row for row in tables['status_effect'] if row['ClassId'] in status_ids]
    if {row['ClassId'] for row in statuses} != status_ids:
        raise ValueError('Resolve every original cooking status effect')
    scope_ids = {number for row in statuses for number in row['Scopes']}
    scopes = [row for row in tables['status_effect_scope'] if row['Id'] in scope_ids]
    if {row['Id'] for row in scopes} != scope_ids:
        raise ValueError('Resolve every original cooking scope')
    entity_ids = {number for row in statuses for number in row['FightStatusIds']}
    entities = [row for row in tables['entity_prop'] if row['EntityId'] in entity_ids]
    if {row['EntityId'] for row in entities} != entity_ids:
        raise ValueError('Resolve every original cooking fight property definition')
    group_ids = {row['GroupLevelPropId'] for row in entities if row['GroupLevelPropId'] > 0}
    groups = [row for row in tables['entity_prop_group_level'] if row['GroupId'] in group_ids]
    skill_properties = {row['RankPropId'] for row in entities if row['RankPropId'] > 0}
    skill_properties.update(row['LevelPropId'] for row in groups if row['LevelPropId'] > 0)
    permanent = []
    for row in cooking:
        effect = row['EffectInfos'].get(2)
        if effect is None:
            continue
        if effect['_type'] != 'CookingExtraInfoProp':
            raise ValueError('Retain the original permanent-effect identity')
        permanent.append(dict(Id=row['Id'], Rank=items[row['Id']]['Rank'],
            Effect=dict(PropId=effect['PropId'], PropTypes=effect['PropTypes'])))
    expected_permanent = {row['Id'] for row in cooking if any(effect['_type'] == 'CookingExtraInfoProp' for effect in row['EffectInfos'].values())}
    if {row['Id'] for row in permanent} != expected_permanent:
        raise ValueError('Permanent cooking projection lost an original effect')
    property_ids = {row['Effect']['PropId'] for row in permanent}
    with OfficialBundleReader(source) as reader:
        verified = reader.read('WwiseBnk', 'wwisebnk_assets_config_binary_level_prop_g_bytes.rawfile')
        properties = decode_level_props(verified.data, property_ids | skill_properties, include_zero=True)
        table_proofs['level_prop'] = dict(verified.provenance, payload_sha256=sha(verified.data))
    if {int(key) for key in properties} != property_ids | skill_properties:
        raise ValueError('Resolve every original cooking property class')
    raw_properties = copy.deepcopy(properties)
    defaults = {row['ClassId']: row for row in tables['level_prop_default_value']}
    if len(defaults) != len(tables['level_prop_default_value']):
        raise ValueError('Duplicate original property default class')
    # LevelPropParser inserts defaults after decoding, preserving explicit zeros
    # and the raw dictionary order. Materialize exactly that parser result.
    for key, group in properties.items():
        default = defaults.get(int(key))
        if default is not None:
            for row in group['rows'].values():
                for prop in default['PropTypes']:
                    row.setdefault(str(prop), default['DefaultValue'])
    code = source.prepared_path / 'official-code/common-source/Common'
    prop_names = enum_names(code / 'PropType.cs')
    prop_ids = {name: value for value, name in prop_names.items()}
    base_source = original_method((code / 'EnumExt.cs').read_text('utf-8-sig'), 'public static PropType ToBasePropType(')
    base_map = {prop_ids[left]: prop_ids[right] for left, right in re.findall(r'PropType\.(\w+) => PropType\.(\w+)', base_source)}
    used_props = {int(key) for row in entities for key in row['PropFactors']}
    used_props.update(prop for row in permanent for prop in row['Effect']['PropTypes'])
    base_props = {base_map.get(prop, prop) for prop in used_props}
    keys = {'cookingEffectType_recovery_desc', 'cookingEffectType_recovery_desc2', 'cookingEffectType_recovery_desc3',
        'cookingEffectType_buff_activeMode', 'cookingEffectType_buff_desc', 'cookingEffectType_buff_desc_playmode',
        'cookingEffectType_prop_desc', 'ui_status_effect_scope_all'}
    keys.update('PropType.' + prop_names[prop] for prop in base_props)
    keys.update('status_effect_scope_name_' + str(number) for number in scope_ids)
    texts, inputs = language(keys, source)
    if keys - texts.keys():
        raise ValueError('Resolve original cooking effect labels: ' + repr(keys - texts.keys()))
    pending = set().union(*(set(re.findall(r'\{([^{}]+)\}', value)) - {'c'} for value in texts.values()))
    pending = {key for key in pending if not key.isdigit()} - texts.keys()
    while pending:
        more, origins = language(pending, source)
        if pending - more.keys():
            raise ValueError('Resolve original cooking description aliases: ' + repr(pending - more.keys()))
        texts.update(more); inputs.update(origins)
        pending = set().union(*(set(re.findall(r'\{([^{}]+)\}', value)) - {'c'} for value in more.values()))
        pending = {key for key in pending if not key.isdigit()} - texts.keys()
    # The existing shared battle calculator adds its historical defaults. For
    # these exact classes every such entry must already be present and equal to
    # the current parser's result, so that path cannot alter this numeric input.
    shared_defaults = ROOT / 'unity/Assets/Game/Runtime/Official/Combat/FightOfficialLevelPropDefaults.cs'
    body = shared_defaults.read_text('utf-8-sig')
    class_match = re.search(r'if \((.*?)\)\s*AddMissing\(properties, new\[\] \{([^}]+)\}, (\d+)L\)', body, re.S)
    if not class_match:
        raise ValueError('Reconcile the common battle default-property owner')
    legacy_classes = {int(value) for value in re.findall(r'classId == (\d+)', class_match[1])}
    legacy_props = [int(value) for value in class_match[2].split(',')]
    legacy_value = int(class_match[3])
    for number in skill_properties & legacy_classes:
        current = defaults[number]
        if current['DefaultValue'] != legacy_value or current['PropTypes'] != legacy_props:
            raise ValueError('Migrate changed current skill defaults before binding cooking properties')
    numeric = dict(manifest=source.version, prop_names={str(key): value for key, value in prop_names.items()},
        tables=dict(entity_prop=entities, entity_prop_group_level=groups),
        props={str(key): properties[str(key)] for key in sorted(skill_properties)})
    tier_ids = {row['Id'] for row in permanent}
    tiers = [row for row in tables['cooking_prop_effect_full'] if row['CookingId'] in tier_ids]
    status_fields = ('ClassId', 'MaxActivateTimes', 'ActivateModeType', 'IsReduceOncePerPlay', 'Scopes', 'FightStatusIds')
    norank = {name: value for value, name in enum_names(code / 'SubRank.cs').items()}['Norank']
    effects = dict(Manifest=source.version, BuffSubRank=norank, Statuses=[{name: row[name] for name in status_fields} for row in statuses],
        Scopes=[dict(Id=row['Id'], ConditionJson=json.dumps(row['Condition'], ensure_ascii=False, separators=(',', ':')))
            for row in scopes], Recipes=permanent, Tiers=tiers,
        Properties=[dict(ClassId=key, Minimum=properties[str(key)]['min'], Maximum=properties[str(key)]['max'],
            Levels=[dict(Level=int(level), Values=[dict(Id=int(prop), Value=value) for prop, value in row.items()])
                for level, row in properties[str(key)]['rows'].items()]) for key in sorted(property_ids)],
        PropNames=[dict(Id=key, Name=prop_names[key]) for key in sorted(base_props)],
        Texts=[dict(Key=key, Value=value) for key, value in sorted(texts.items())])
    effect_raw, numeric_raw = encode(effects), encode(numeric)
    outputs = {DEST / 'cooking-effects-current.json': effect_raw, DEST / 'cooking-skill-properties-current.json': numeric_raw,
        DEST / 'cooking-effects-current-hashes.json': encode(dict(Manifest=source.version,
            EffectsSha256=sha(effect_raw), SkillPropertiesSha256=sha(numeric_raw)))}
    for path in list(outputs):
        token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-cooking-effects:' + path.relative_to(ROOT).as_posix()).hex
        outputs[Path(str(path) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + token + '\n').encode()
    folder_meta = Path(str(DEST) + '.meta')
    owned_outputs = json.loads(RECEIPT.read_bytes()).get('outputs', {}) if RECEIPT.exists() else {}
    if not folder_meta.exists() or folder_meta.relative_to(ROOT).as_posix() in owned_outputs:
        token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-cooking-effects:' + DEST.relative_to(ROOT).as_posix()).hex
        outputs[folder_meta] = ('fileFormatVersion: 2\nguid: ' + token + '\nfolderAsset: yes\n').encode()
    else:
        inputs[folder_meta.relative_to(ROOT).as_posix()] = sha(folder_meta.read_bytes())
    factory = ROOT / 'unity/Assets/Game/Runtime/Official/Combat/FightOfficialCombatCatalog.SkillPropertyInput.cs'
    factory_meta = Path(str(factory) + '.meta')
    token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:skill-property-input:' + factory.relative_to(ROOT).as_posix()).hex
    outputs[factory_meta] = ('fileFormatVersion: 2\nguid: ' + token + '\n').encode()
    code_paths = []
    for name in constructors.sources:
        path = constructors.source_root / (name + '.cs')
        if not path.exists():
            path = constructors.source_root.parent / 'Common.LubanGen' / (name + '.cs')
        code_paths.append(path)
    code_paths.extend(code / name for name in ('PropType.cs', 'EnumExt.cs', 'LevelPropParser.cs', 'LevelPropDefaultValueParser.cs', 'SubRank.cs', 'BattleFormulaHandler.cs'))
    inputs.update(source.verify_code_files(code_paths))
    for path in (Path(__file__), ROOT / 'scripts/prepare_unity_character_catalog.py', shared_defaults, factory,
                 ROOT / 'assets/reference/cooking-effect-rules-source-manifest.json'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    previous = json.loads(RECEIPT.read_bytes()).get('outputs', {}) if RECEIPT.exists() else {}
    for path, raw in outputs.items():
        if path.exists() and path.read_bytes() == raw:
            continue
        if check or path.exists() and sha(path.read_bytes()) != previous.get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve or reconcile current cooking effect data: ' + str(path))
        path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw)
    shared = ROOT / 'unity/Assets/Game/Runtime/Official/Combat/FightOfficialCombatCatalog.cs'
    runtime_methods = {signature: sha(original_method(shared.read_text('utf-8-sig'), signature).encode()) for signature in (
        'public IReadOnlyDictionary<int, long> CalculateSkillProps(', 'private static Dictionary<int, long> ScaleProps(',
        'private IReadOnlyDictionary<int, long> PropRows(', 'private void ParseSkillPropertyTables(')}
    runtime = ROOT / 'unity/Assets/Game/Runtime'
    bindings = [ROOT / 'scripts/test_cooking_effect_rules.ps1', ROOT / 'scripts/fixtures/cooking_effect_rules_validation.cs']
    for name in ('Offline/Progression/OfflineCookingEffectCatalog.cs', 'Offline/Progression/OfflineCharacterConfiguredPropSource.cs',
                 'Offline/Progression/Zjcs.Offline.Progression.asmdef', 'Offline/CookingUI/OfflineCookingDescriptions.cs'):
        bindings.extend((runtime / name, runtime / (name + '.meta')))
    record = dict(manifest=source.version, inputs=inputs, tables=table_proofs, runtime_methods=runtime_methods,
        runtime_bindings={path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in bindings},
        outputs={path.relative_to(ROOT).as_posix(): sha(raw) for path, raw in outputs.items()},
        projection=dict(statuses=sorted(status_ids), scopes=sorted(scope_ids), entities=sorted(entity_ids),
            permanent_recipes=[row['Id'] for row in permanent], property_classes=sorted(property_ids | skill_properties)),
        adaptations=['Exact current numeric property rows retain explicitly stored zeros and receive only original per-class defaults.',
            'Buff descriptions reuse the common battle skill-property calculator with their original fixed rank, level and subrank.',
            'Permanent-property tiers remain raw inputs; the shared original parser sets their end counts at runtime.',
            'Scope qualification and localized description formatting remain with the actual role/window owner.'])
    raw = (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode()
    if check:
        if RECEIPT.read_bytes() != raw:
            raise ValueError('Current cooking effect data provenance differs')
    else:
        RECEIPT.write_bytes(raw)
    if reference_work is not None:
        work = reference_work.resolve()
        if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
            raise ValueError('Use an owned cooking validation workspace')
        reference = dict(Cooking=cooking, Statuses=statuses, Scopes=scopes, Entities=entities, Groups=groups,
            Tiers=tiers, Items=[dict(ClassId=row['Id'], Rank=items[row['Id']]['Rank']) for row in cooking],
            Properties=raw_properties, Defaults=[row for row in tables['level_prop_default_value']
                if row['ClassId'] in property_ids | skill_properties], Texts=texts)
        (work / 'cooking-effect-reference-inputs.json').write_bytes(encode(reference))
    print('Verified current cooking effects:', len(statuses), 'statuses;', len(permanent), 'permanent recipes;', len(properties), 'property classes', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--reference-work', type=Path)
    args = parser.parse_args()
    prepare(args.check, args.reference_work)
