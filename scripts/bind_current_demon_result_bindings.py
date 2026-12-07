"""Bind existing demon-result data to the selected current official inputs."""
import argparse
import json
from pathlib import Path
import struct
import subprocess

import xxhash
from current_component_schemas import CurrentSchemas
from official_apk import Apk, ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from official_tables import Constructors
from refresh_current_home_tip_source_objects import encode, sha

HISTORY = 'assets/reference/demon-result-native-source-manifest.json'
RECEIPT = 'assets/reference/current-demon-result-bindings-source-manifest.json'
TARGET = 'unity/Assets/Official/Combat/DemonResult/bindings.json'
LANGUAGE = ('wwisebnk_assets_launch_config_binary_language_zh_cn_text_g_bytes.rawfile',
            'wwisebnk_assets_config_binary_language_zh_cn_text_g_bytes.rawfile')


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'demon-result-bindings-source-proof'
    assert not folder.exists() and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        path = Path(path).as_posix()
        assert path not in dirty, ('Concurrent edit', path)
        data = (ROOT / path).read_bytes()
        inputs[path] = sha(data)
        return data

    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692'
    before, meta = read(TARGET), read(TARGET + '.meta')
    assert sha(before) == history['installed_output_sha256'][TARGET]
    assert sha(meta) == history['installed_output_sha256'][TARGET + '.meta']
    old = json.loads(before)
    assert old['manifest'] == history['manifest'] and old['schema'] == 1
    assert set(old) == {'schema', 'manifest', 'item', 'end_delays', 'item_detail', 'attachments', 'images', 'texts', 'colors'}
    source = OfficialSource()
    assert source.version == '911_156995'
    code = source.prepared_path / 'official-code'
    code_receipt = json.loads(read((source.prepared_path / 'code-manifest.json').relative_to(ROOT)))
    assert code_receipt['manifest'] == source.version and code_receipt['apk_sha256'] == source.apk_sha256
    assert sha(read((code / 'global-metadata.dat').relative_to(ROOT))) == code_receipt['metadata_sha256']
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, record in code_receipt['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT))) == record['decoded_sha256']
    constructors, schemas = Constructors(code), CurrentSchemas(managed)
    native, languages = {}, []
    with Apk() as apk:
        assert apk.version == source.version

        def table(name, kind, bundle='config_luban'):
            obj = apk.asset(bundle, '/' + name + '.g.bytes')
            data = obj.read().m_Script.encode('utf8', 'surrogateescape')
            native[name] = dict(source=apk.provenance(obj), payload_sha256=sha(data), bytes=len(data), constructor=kind)
            return constructors.table(data, kind)

        item, = [row for row in table('item', 'TbItemInfo') if row['ClassId'] == 41021]
        assert item == old['item'] and item['ItemType'] == 108 and not item['CanUse']
        assert not item['ShowUseDetail'] and not item['RecycleReward'] and not item['IconEffect'] and item['CanOverlap']
        settings = table('game_settings', 'TbGameSettings')
        settings = settings[0] if isinstance(settings, list) else settings
        assert old['end_delays'] == dict(normal=settings['GameEndDelayTime'], round_limit=settings['GameEndOverRoundDelayTime'])
        detail = old['item_detail']
        assert detail['item_id'] == item['ClassId'] and detail['show_player_item_count'] == item['ShowPlayerItemCount']
        assert not any(row['ClassId'] == item['ClassId'] for row in table('item_count_limit', 'TbItemCountLimitInfo'))
        assert str(item['ClassId']) not in settings['OutputAdditionSetting']['ItemOutputGroupTypeDict']
        columns = {'quick_buy': ('TbQuickBuyInfo', 'ItemId'), 'item_source': ('TbItemSourceInfo', 'Id'),
                   'item_source_redirect': ('TbItemSourceRedirectInfo', 'SourceItemId'),
                   'item_merge': ('TbItemMergeInfo', 'ProductId'), 'cooking': ('TbCookingInfo', 'Id'),
                   'shop_goods': ('TbShopGoodsInfo', 'ItemId'), 'trading_post_item': ('TbTradingPostItemInfo', 'ClassId'),
                   'treasure': ('TbTreasureInfo', 'ClassId')}
        analysis = detail['source_analysis']
        assert analysis['direct_columns'] == {name: field for name, (_, field) in columns.items()}
        assert not analysis['has_sources'] and not detail['is_count_limit'] and not detail['show_use_detail']
        assert not detail['has_output_addition_group']
        for name, (kind, field) in columns.items():
            assert not any(row[field] == item['ClassId'] for row in table(name, kind)), name
        assert str(item['ItemType']) not in settings['SkillTypes'] and item['ItemType'] not in settings['SkillPieceTypes']
        assert item['ItemType'] not in (305, 306)
        rules = {row['Id'] for row in table('reward_rule', 'TbRewardRuleInfo') if item['ClassId'] in (row['IdList'] or [])}
        assert sorted(rules) == analysis['reward_rule_ids']
        for name, kind, field in (('stage', 'TbStageInfo', 'Awards'), ('chest', 'TbChestInfo', 'RewardRules')):
            assert not any(rules.intersection(row[field] or []) for row in table(name, kind)), name
        for row in table('random_reward', 'TbRandomRewardInfo'):
            selector = row['RandomItemRangeSelector']
            assert item['ClassId'] not in (row['IdList'] or []) and item['ItemType'] not in (row['ItemTypes'] or [])
            assert not selector or selector['_type'] in ('RandomItemRangeProfessionSkillSelector', 'RandomItemRangeTreasureGachaSelector')
            assert row['IdList'] or row['ItemTypes'] or selector
        locations = table('item_map_location', 'TbItemMapLocationInfo', 'config_luban_map')
        assert not any(row['ItemId'] == item['ClassId'] for row in locations)
        map_source = native['item_map_location']
        current_map = dict(source=map_source['source'], payload_sha256=map_source['payload_sha256'],
                           count=len(locations), matching_count=0)

        for name, field, lists in (('ItemAwardIconManagerConfig', 'DefAwardPrefab', ('TypeAwardList', 'PrefabAwardList')),
                                   ('ItemIconManagerConfig', 'DefPrefab', ('IdList', 'IdPrefabList'))):
            obj = apk.asset('scriptableconfig_modules_itemicon', '/' + name + '.asset')
            fields = schemas.read(obj)
            assert not fields[lists[0]] and not fields[lists[1]]
            assert fields[field] == history['dynamic']['factories'][name]['fields'][field]
            if name == 'ItemIconManagerConfig':
                assert item['ItemType'] not in fields['TypeList']
            native[name] = dict(source=apk.provenance(obj), sha256=sha(obj.get_raw_data()), selected=fields[field])
        obj = apk.asset('scriptableconfig_modules_itemicon', '/ItemIconAttachmentConfig.asset')
        fields = schemas.read(obj)
        selected = [dict(type=row['Type'], guid=row['GuidProxy']['mAssetGuid']) for row in fields['Templates']
                    if row['Type'] in (1, 13)]
        assert sorted(selected, key=lambda row: row['type']) == sorted(old['attachments'], key=lambda row: row['type'])
        native['attachments'] = dict(source=apk.provenance(obj), sha256=sha(obj.get_raw_data()), selected=selected)
        obj = apk.asset('scriptableconfig_modules_systemsetting', '/GlobalColors.asset')
        colors = schemas.read(obj)
        assert all(colors[key] == value for key, value in old['colors'].items())
        normal, = [row for row in colors['QualityColorConfig']['TextColorLists'] if row['ThemeColorType'] == 0]
        color = normal['TextColors'][normal['TypeList'].index(item['Quality'])]
        assert color == detail['quality_text_color'] and not color['EnableGradient']
        native['colors'] = dict(source=apk.provenance(obj), sha256=sha(obj.get_raw_data()))
        manifest = source.manifest_bytes('DefaultPackage', apk.archive)
        assets = read_asset_manifest(manifest)
        for row in old['images']:
            matches = [asset for asset in assets if asset['path'] == 'Assets/Image/' + row['path'] + '.png'
                       or asset['address'] == 'Assets/Image/' + row['path']]
            asset, = matches
            assert asset['guid'] == row['guid']
        native['asset_manifest_sha256'] = sha(manifest)
        translated = {}
        for name in LANGUAGE:
            bundle = apk.reader.read('WwiseBnk', name)
            data = bundle.data
            count = struct.unpack_from('<i', data)[0]
            start = 4 + count * 12
            for index in range(count):
                identity, offset = struct.unpack_from('<Qi', data, 4 + index * 12)
                position = start + offset
                assert offset >= 0 and position + 2 <= len(data)
                length = struct.unpack_from('<H', data, position)[0]
                assert position + 2 + length <= len(data)
                translated[identity] = data[position + 2:position + 2 + length].decode('utf8')
            languages.append(dict(name=name, source=dict(bundle.provenance), sha256=sha(data), bytes=len(data)))
    for row in old['texts']:
        assert translated[xxhash.xxh64_intdigest(row['key'].encode('utf8'))] == row['text'], row['key']
    paths = [code / folder / (name + '.cs') for name, content in constructors.sources.items() if content
             for folder in ('common-source/Common', 'common-source/Common.LubanGen')
             if (code / folder / (name + '.cs')).is_file()]
    for path, digest in source.verify_code_files(sorted(set(paths))).items():
        assert sha(read(path)) == digest
    # The embedded map provenance describes the historical extraction and is
    # retained verbatim; the receipt records the current equivalent source.
    assert before.count(b'884_156692') == 3
    marker = b'"manifest": "884_156692"'
    assert before.count(marker) == 3
    payload = before.replace(marker, b'"manifest": "911_156995"', 1)
    current = json.loads(payload)
    current['manifest'] = old['manifest']
    assert current == old
    for path in ('official-source.json', 'scripts/official_apk.py', 'scripts/official_source.py',
                 'scripts/official_tables.py', 'scripts/official_metadata.py', 'scripts/current_component_schemas.py',
                 'scripts/prepare_demon_result_native.py', Path(__file__).relative_to(ROOT),
                 'unity/Assets/Game/Runtime/Presentation/Home/OfflineDemonResultItemBindings.cs'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    folder.mkdir()
    (folder / 'bindings.json').write_bytes(payload)
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                native_inputs=native, current_map_locations=current_map, language_inputs=languages,
                schemas=schemas.records, format_changed=False,
                outputs=[dict(path=TARGET, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta))],
                operation='Bind existing result data to current official tables, source branches, colors, attachment identities and language. Preserve the historical embedded provenance and existing format while updating the top-level source version.')
    (folder / 'plan.json').write_bytes(encode(plan))
    print('Staged current demon result data with unchanged format and behavior.')


def install(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'demon-result-bindings-source-proof'
    plan = json.loads((folder / 'plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in plan['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    row, = plan['outputs']
    payload = (folder / 'bindings.json').read_bytes()
    assert sha(payload) == row['sha256'] and sha((ROOT / TARGET).read_bytes()) == row['previous_sha256']
    assert sha((ROOT / (TARGET + '.meta')).read_bytes()) == row['meta_sha256']
    (ROOT / TARGET).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes(encode(plan))
    print('Installed current demon result source provenance.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    (stage if args.mode == 'stage' else install)(args.work)
