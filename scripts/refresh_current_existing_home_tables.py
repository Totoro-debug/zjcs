"""Refresh only installed home table rows and fields from the selected official source."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from official_source import ROOT, OfficialSource
from official_tables import Constructors


PROFILES = {
    'experience-rules': {'tables.level_exp': ('level_exp', ('Id',)),
        'tables.level_bless': ('level_bless', ('Rank', 'BlessLevel')),
        'tables.system_level_limit': ('system_level_limit', ('SubRank', 'PlayerLevel', 'PlayerBlessLevel')),
        'tables.astrological_season_config': ('astrological_season_config', ('Season',))},
    'output-addition-rules': {'rows': ('output_addition', ('ClassId',))},
    'player-status': {'statuses': ('status_effect', ('ClassId',)),
        'scopes': ('status_effect_scope', ('Id',)), 'entries': ('entry', ('Id',))},
    'no-bless-properties': {'limits': ('system_level_limit', ('SubRank', 'PlayerLevel', 'PlayerBlessLevel')),
        'resonances': ('equip_resonance', ('Level',)),
        'seasons': ('astrological_season_config', ('Season',))},
    'function-menu-rules': {'tables.wiki': ('wiki', ('Type', 'Region')),
        'tables.activity_recommend': ('activity_recommend', ('ActivityEntryType', 'Id')),
        'tables.activity_entry': ('activity_entry', ('ActivityType', 'Id')),
        'tables.game_settings': ('game_settings', None)},
}
TARGETS = {'function-menu-rules': 'unity/Assets/Official/Home/UI/FunctionMenu/home-function-menu-rules.json'}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def project(old, current, selected_fields=False, nullable_string_fields=()):
    """Keep installed field selection; preserve JSON types without guessing new fields."""
    if isinstance(old, dict):
        assert isinstance(current, dict), 'Object field changed type'
        current = {str(k): v for k, v in current.items()}
        assert selected_fields or set(old) == set(current), 'Nested object fields changed'
        result = {}
        for key, value in old.items():
            if key in nullable_string_fields:
                assert (value is None or isinstance(value, str)) and (current[key] is None or isinstance(current[key], str))
                result[key] = current[key]
            else:
                result[key] = project(value, current[key])
        return result
    if isinstance(old, list):
        assert isinstance(current, list), 'Array field changed type'
        # These arrays are native field values, not independently selected table rows.
        # Require every current element to match an existing element's schema.
        assert old or not current, 'New array element schema requires separate review'
        result = []
        for value in current:
            for template in old:
                try:
                    result.append(project(template, value))
                    break
                except (AssertionError, KeyError, TypeError):
                    continue
            else:
                raise ValueError('Array element format changed')
        return result
    assert type(old) is type(current), ('Scalar field type changed', type(old), type(current))
    return current


def refresh(work, profiles):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    constructors = Constructors(code)
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
        re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    wanted = {row[0] for profile in profiles for row in PROFILES[profile].values()}
    if any(profile in ('experience-rules', 'output-addition-rules') for profile in profiles):
        wanted.add('game_settings')
    tables, provenance, inputs = {}, {}, {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for bundle in ('defaultpackage_assets_config_luban.bundle',
                'defaultpackage_assets_config_luban_astrologicaldestiny.bundle'):
            for obj in apk.objects(bundle):
                if obj.type.name != 'TextAsset':
                    continue
                name = obj.read().m_Name.rsplit('/', 1)[-1].removesuffix('.g')
                if name not in wanted:
                    continue
                assert name not in tables
                raw = obj.read().m_Script.encode('utf-8', 'surrogateescape')
                tables[name] = constructors.table(raw, mapping[name])
                provenance[name] = dict(source=apk.provenance(obj), sha256=sha(raw), constructor=mapping[name])
                print('Read current table:', name, flush=True)
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    assert set(tables) == wanted, wanted - set(tables)
    consumer_formats = {}
    if 'player-status' in profiles:
        # The native pooled-string decoder can emit null for a declared string.
        # The existing consumer preserves these entry fields as JObject tokens.
        entry_source = constructors.source('EntryInfo')
        for field in ('Icon', 'Bg'):
            assert re.search(r'public readonly string ' + field + r';', entry_source)
        name = 'unity/Assets/Game/Runtime/Offline/HomePlayerHealthUI/OfflineHomeStatusConfiguration.cs'
        consumer = (ROOT / name).read_bytes()
        assert b'Entries = source["entries"].Cast<JObject>()' in consumer
        inputs[name] = sha(consumer)
        consumer_formats['entry'] = dict(nullable_string_fields=['Icon', 'Bg'],
            native_type='Common.EntryInfo', consumer=name,
            operation='Native string null and empty string are values of the same declared field type; preserve the actual current value.')
    if 'function-menu-rules' in profiles:
        activity_source = constructors.source('ActivityEntryInfo')
        assert re.search(r'public readonly string EntryPrefabPath;', activity_source)
        consumer_formats['activity_entry'] = dict(nullable_string_fields=['EntryPrefabPath'],
            native_type='Common.ActivityEntryInfo',
            operation='Preserve the current pooled string value, including null, in the existing string field projection.')
    paths = []
    for name in constructors.sources:
        path = code / 'common-source/Common' / (name + '.cs')
        if not path.is_file():
            path = code / 'common-source/Common.LubanGen' / (name + '.cs')
        assert path.is_file(), name
        paths.append(path)
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    source.verify_code_files(paths)
    for name in ('official-source.json', 'scripts/official_tables.py', 'scripts/current_native_apk.py'):
        inputs[name] = sha((ROOT / name).read_bytes())
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    staged = []
    for profile in profiles:
        target = TARGETS.get(profile, 'unity/Assets/Game/Resources/Home/' + profile + '.json')
        receipt = 'assets/reference/current-home-' + profile + '-source-manifest.json'
        assert target not in dirty and target + '.meta' not in dirty
        assert not (ROOT / receipt).exists()
        raw = (ROOT / target).read_bytes()
        old = json.loads(raw)
        assert old['manifest'] != source.version
        current = json.loads(raw)
        selection = {}
        try:
            for field, (table, keys) in PROFILES[profile].items():
                previous, selected = old, current
                parts = field.split('.')
                for part in parts[:-1]:
                    previous, selected = previous[part], selected[part]
                rows = previous[parts[-1]]
                if keys is None:
                    selected[parts[-1]] = project(rows, tables[table], selected_fields=True)
                    selection[field] = dict(table=table, fields=list(rows))
                    continue
                index = {tuple(row[k] for k in keys): row for row in tables[table]}
                assert len(index) == len(tables[table]), table
                selected[parts[-1]] = [project(row, index[tuple(row[k] for k in keys)], selected_fields=True,
                    nullable_string_fields=consumer_formats.get(table, {}).get('nullable_string_fields', ())) for row in rows]
                selection[field] = dict(table=table, keys=list(keys), ids=[[row[k] for k in keys] for row in rows])
            if profile == 'experience-rules':
                current['playerExpItemId'] = project(old['playerExpItemId'], tables['game_settings']['PlayerExpItemId'])
                current['firstBlessRank'] = project(old['firstBlessRank'], tables['game_settings']['BlessLevelSettings']['FirstBlessRank'])
            if profile == 'output-addition-rules':
                current['settings'] = project(old['settings'], tables['game_settings']['OutputAdditionSetting'], selected_fields=True)
        except (AssertionError, KeyError, TypeError, ValueError) as error:
            (work / (profile + '-pending.json')).write_text(json.dumps(dict(reason=str(error),
                current_tables={name: tables[name] for name in {r[0] for r in PROFILES[profile].values()}}),
                ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            print('Needs separate format/selection review:', profile, repr(error), flush=True)
            continue
        current['manifest'] = source.version
        comparable = dict(current, manifest=old['manifest'])
        equal = json.dumps(old, sort_keys=True) == json.dumps(comparable, sort_keys=True)
        if equal:
            assert raw.count(old['manifest'].encode()) == 1
            payload = raw.replace(old['manifest'].encode(), source.version.encode())
        else:
            payload = (json.dumps(current, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n').encode()
        assert json.loads(payload) == current
        proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
            configuration=provenance, selection=selection, values_unchanged=equal, consumer_formats=consumer_formats,
            generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
            outputs=[dict(path=target, previous_sha256=sha(raw), sha256=sha(payload),
                meta_sha256=sha((ROOT / (target + '.meta')).read_bytes()))],
            operation='Decode current official tables with authenticated current constructors. Select only installed table row identities in their existing order and their existing JSON field projection; missing rows, fields or changed JSON types remain pending. Retain source-native array values and current values of selected fields. Preserve Unity metadata. Same resource format: no runtime validation. Runtime code provenance is separate; do not add unused rows or resources.')
        (work / (profile + '-preimage.json')).write_bytes(raw)
        staged.append((target, receipt, raw, payload, proof))
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    for target, receipt, raw, payload, proof in staged:
        assert (ROOT / target).read_bytes() == raw and not (ROOT / receipt).exists()
        assert sha((ROOT / (target + '.meta')).read_bytes()) == proof['outputs'][0]['meta_sha256']
    for target, receipt, raw, payload, proof in staged:
        (ROOT / target).write_bytes(payload)
        (ROOT / receipt).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print('Replaced selected current home tables:', target, 'values unchanged:', proof['values_unchanged'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--profile', choices=PROFILES, action='append', required=True)
    args = parser.parse_args()
    refresh(args.work, args.profile)
