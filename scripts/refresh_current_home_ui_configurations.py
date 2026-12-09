"""Refresh the existing mixed text/native-field projections used by home windows."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from npc_travel_language import language
from official_source import ROOT, OfficialSource
from official_tables import Constructors


PROFILES = {
    'repair': ('unity/Assets/Official/Home/UI/Repair/home-repair-texts.json',
        'assets/reference/current-home-repair-ui-configuration-source-manifest.json'),
    'hangup': ('unity/Assets/Official/Home/UI/HangUpWindows/home-hangup-window-texts.json',
        'assets/reference/current-home-hangup-ui-configuration-source-manifest.json'),
    'awards': ('unity/Assets/Game/Resources/Home/home-award-queue-data.json',
        'assets/reference/current-home-award-queue-data-source-manifest.json'),
    'cart': ('unity/Assets/Official/Home/UI/CartWindows/cart-windows-data.json',
        'assets/reference/current-home-cart-ui-configuration-source-manifest.json'),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(json.loads(json.dumps(value, allow_nan=False)), sort_keys=True, allow_nan=False, separators=(',', ':'))


def refresh(work, profile):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    target, receipt = PROFILES[profile]
    assert not (ROOT / receipt).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert target not in dirty and target + '.meta' not in dirty
    before = (ROOT / target).read_bytes()
    old = json.loads(before)
    source = OfficialSource()
    assert old['manifest'] != source.version
    keys = {row['key'] for row in old['texts']}
    assert len(keys) == len(old['texts'])
    texts, language_sources = language(keys, source)
    retained_optional_texts = {}
    if profile == 'cart' and keys - set(texts) == {'item_4011_desc'}:
        # Existing adapter explicitly uses an empty optional description.
        history_path = ROOT / 'assets/reference/home-cart-windows-native-source-manifest.json'
        history = json.loads(history_path.read_bytes())
        assert 'item_4011_desc' in history['absent_text_keys']
        assert next(r['text'] for r in old['texts'] if r['key'] == 'item_4011_desc') == ''
        retained_optional_texts['item_4011_desc'] = ''
        texts.update(retained_optional_texts)
    assert set(texts) == keys, ('Existing text key absent from current source', keys - set(texts))
    assert all(row['manifest'] == source.version for row in language_sources.values())
    wanted = {'repair': {'furniture', 'hang_up'}, 'hangup': {'rule_tip'}, 'awards': {'item'},
        'cart': {'rule_tip', 'furniture_skin', 'home_skin_weather_override_prefab'}}[profile]
    constructors = Constructors(source.prepared_path / 'official-code')
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
        re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    inputs, tables, origins, native = {}, {}, {}, {}
    if retained_optional_texts:
        inputs[history_path.relative_to(ROOT).as_posix()] = sha(history_path.read_bytes())
    schemas = None
    if profile not in ('hangup', 'cart'):
        code_path = source.prepared_path / 'code-manifest.json'
        code_raw = code_path.read_bytes()
        code = json.loads(code_raw)
        assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
        inputs[code_path.relative_to(ROOT).as_posix()] = sha(code_raw)
        managed = source.prepared_path / 'native-conversion/inputs/Managed'
        for name, row in code['assemblies'].items():
            path = managed / name
            assert sha(path.read_bytes()) == row['decoded_sha256']
            inputs[path.relative_to(ROOT).as_posix()] = row['decoded_sha256']
        schemas = CurrentSchemas(managed)
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for obj in apk.objects('defaultpackage_assets_config_luban.bundle'):
            if obj.type.name != 'TextAsset':
                continue
            name = obj.read().m_Name.rsplit('/', 1)[-1].removesuffix('.g')
            if name not in wanted:
                continue
            assert name not in tables
            raw = obj.read().m_Script.encode('utf-8', 'surrogateescape')
            tables[name] = constructors.table(raw, mapping[name])
            origins[name] = dict(source=apk.provenance(obj), sha256=sha(raw), constructor=mapping[name])
        assert set(tables) == wanted
        if profile not in ('hangup', 'cart'):
            bundle, name = ('defaultpackage_assets_scriptableconfig_modules_home.bundle', 'HomeSettings') if profile == 'repair' else (
                'defaultpackage_assets_scriptableconfig_modules_systemsetting.bundle', 'GlobalColors')
            obj, = [obj for obj in apk.objects(bundle) if obj.type.name == 'MonoBehaviour'
                and obj.read(check_read=False).m_Name == name]
            fields = schemas.read(obj)
            native = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), fields=fields)
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    current = dict(old, manifest=source.version,
        texts=[dict(row, text=texts[row['key']]) for row in old['texts']])
    selection = {}
    if profile == 'repair':
        classifications = {row['TypeNameKey']: row for row in native['fields']['mFurnitureClassifications']}
        current['classifications'] = [classifications[row['TypeNameKey']] for row in old['classifications']]
        furniture = {row['ClassId']: row for row in tables['furniture']}
        current['furniture'] = [dict(type=furniture[row['itemId']]['FurnitureType'], itemId=row['itemId']) for row in old['furniture']]
        hangups = {row['Id']: row for row in tables['hang_up']}
        assert all(hangups[row['id']]['NeedRecordData'] for row in old['recordedHangUps'])
        current['recordedHangUps'] = [dict(id=row['id'], furniture=hangups[row['id']]['BindFurniture']) for row in old['recordedHangUps']]
        selection = dict(classifications=[row['TypeNameKey'] for row in old['classifications']],
            furniture_ids=[row['itemId'] for row in old['furniture']], hangup_ids=[row['id'] for row in old['recordedHangUps']])
    elif profile == 'hangup':
        rows = [row for row in tables['rule_tip'] if row['RuleKey'] == old['blessingRule']['Key']]
        assert rows and len({row['Order'] for row in rows}) == len(rows)
        rule_key = old['blessingRule']['Key']
        current['blessingRule'] = dict(Key=rule_key, TitleKey='rule_tip_' + rule_key + '_0',
            TipKeys=['rule_tip_' + rule_key + '_' + str(row['Order']) for row in sorted(rows, key=lambda row: row['Order']) if row['Order'] != 0])
        selection = dict(rule_key=rule_key, rule_orders=[row['Order'] for row in rows])
    elif profile == 'cart':
        assert set(old) == {'manifest', 'texts', 'cartRule', 'equipPreviews', 'skin4266'}
        assert old['equipPreviews'] == []  # Runtime evaluates current reward rules.
        rows = sorted((r for r in tables['rule_tip'] if r['RuleKey'] == old['cartRule']['Key']), key=lambda r: r['Order'])
        assert rows and sum(r['Order'] == 0 for r in rows) == 1
        assert len({r['Order'] for r in rows}) == len(rows)
        rule_key = old['cartRule']['Key']
        current['cartRule'] = dict(Key=rule_key, TitleKey='rule_tip_' + rule_key + '_0',
            TipKeys=['rule_tip_' + rule_key + '_' + str(r['Order']) for r in rows if r['Order'] != 0])
        item_id = old['skin4266']['skinItemId']
        skin, = [r for r in tables['furniture_skin'] if r['SkinItemId'] == item_id]
        weather, = [r for r in tables['home_skin_weather_override_prefab'] if r['SkinId'] == item_id]
        current['skin4266'] = dict(skinItemId=skin['SkinItemId'], furnitureType=skin['FurnitureType'],
            weatherSkinId=weather['WeatherSkinId'], order=skin['Order'], prefabName=skin['PrefabName'],
            weatherPrefabName=weather['PrefabName'], itemNameKey='item_' + str(item_id) + '_name',
            itemDescKey='item_' + str(item_id) + '_desc')
        selection = dict(rule_key=rule_key, rule_orders=[r['Order'] for r in rows], skin_item_id=item_id)
        selection['retained_optional_texts'] = retained_optional_texts
    else:
        items = {row['ClassId']: row for row in tables['item']}
        current['item'] = {key: items[old['item']['ClassId']][key] for key in old['item']}
        # Current GlobalColors removed the unused ChatMentionColor field. Keep
        # the complete current object projection while requiring the fields
        # consumed by OfflineHomeBedAwards to remain exactly equal.
        for key in ('Green', 'White', 'TextColorConfig'):
            assert canonical(native['fields'][key]) == canonical(old['global_colors'][key]), key
        current['global_colors'] = native['fields']
        selection = dict(item_id=old['item']['ClassId'], item_fields=list(old['item']),
            global_color_fields=list(old['global_colors']), removed_current_fields=sorted(set(old['global_colors']) - set(native['fields'])),
            consumer_fields=['Green', 'White', 'TextColorConfig'])
    for key in old:
        if key not in ('manifest', 'texts') and canonical(current[key]) != canonical(old[key]) and not (profile == 'awards' and key == 'global_colors'):
            (work / (profile + '-changed-fields.json')).write_text(json.dumps(current, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            raise ValueError('Review changed home UI field projection: ' + key)
    source_files = []
    for name in constructors.sources:
        path = source.prepared_path / 'official-code/common-source/Common' / (name + '.cs')
        if not path.is_file():
            path = source.prepared_path / 'official-code/common-source/Common.LubanGen' / (name + '.cs')
        source_files.append(path)
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    source.verify_code_files(source_files)
    for name in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
            'scripts/official_tables.py', 'scripts/npc_travel_language.py'):
        inputs[name] = sha((ROOT / name).read_bytes())
    changed_texts = [key for key in keys if dict((row['key'], row['text']) for row in old['texts'])[key] != texts[key]]
    changed_structure = profile == 'awards' and canonical(current['global_colors']) != canonical(old['global_colors'])
    if not changed_texts and not changed_structure:
        assert before.count(old['manifest'].encode()) == 1
        payload = before.replace(old['manifest'].encode(), source.version.encode())
    else:
        payload = (json.dumps(current, ensure_ascii=False, indent=2) + '\n').encode()
        if b'\r\n' in before:
            payload = payload.replace(b'\n', b'\r\n')
    assert canonical(json.loads(payload)) == canonical(current)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    assert (ROOT / target).read_bytes() == before
    meta = (ROOT / (target + '.meta')).read_bytes()
    if profile != 'cart':
        (work / (profile + '-preimage.json')).write_bytes(before)
    (ROOT / target).write_bytes(payload)
    (ROOT / receipt).write_text(json.dumps(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=[dict(path=target, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta))],
        native_tables=origins, native_configuration=native, schemas=schemas.records if schemas else {},
        selection=selection, language_inputs=language_sources, changed_texts=changed_texts,
        changed_fields=['global_colors'] if changed_structure else [], format_change=changed_structure,
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        operation='Refresh only installed home window text keys and existing native field/table projections using current authenticated inputs. Require exact typed equality of nontext fields except the explicitly recorded current GlobalColors structure change; its three consumed fields must remain exactly equal. Preserve selected row ordering, paths and Unity metadata. No unused resource conversion. Same-format replacements need no runtime validation; a recorded format change requires a separate run through the affected consumer. Window prefabs and runtime implementations retain separate provenance.'),
        ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Updated existing current home UI configuration:', profile, 'texts:', len(keys), 'changed text values:', len(changed_texts), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--profile', choices=PROFILES, required=True)
    args = parser.parse_args()
    refresh(args.work, args.profile)
