"""Bind the existing mainline nation-shop catalog to the selected current tables."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from official_apk import Apk, ROOT
from official_source import OfficialSource
from official_tables import Constructors

CATALOG = 'unity/Assets/Game/Resources/Commerce/nation-shops.json'
LOADER = 'unity/Assets/Game/Runtime/Offline/Commerce/OfficialNationShopCatalog.cs'
HISTORY = 'assets/reference/official-map/mainline-nation-shop-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-nation-shop-source-manifest.json'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'current-nation-shop-catalog-stage'
    assert not folder.exists() and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}
    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw
    history = json.loads(read(HISTORY))
    raw, meta, loader = read(CATALOG), read(CATALOG + '.meta'), read(LOADER)
    assert history['manifest'] == '871_156598' and history['output']['sha256'] == sha(raw)
    old = json.loads(raw)
    assert old['manifest'] == '871_156598' and set(old) == {'manifest', 'groups', 'levels', 'shops', 'goods'}
    source = OfficialSource()
    assert source.version == '911_156995'
    constructors = Constructors(source.prepared_path / 'official-code')
    tables, table_sources = {}, {}
    with Apk.current() as apk:
        for name, kind in (('map_nation_shop', 'TbMapNationShopInfo'), ('shop_level_group', 'TbShopLevelGroupInfo'),
                           ('shop', 'TbShopInfo'), ('shop_goods', 'TbShopGoodsInfo')):
            obj = apk.asset('config_luban', '/' + name + '.g.bytes')
            data = obj.read().m_Script.encode('utf8', 'surrogateescape')
            tables[name] = constructors.table(data, kind)
            table_sources[name] = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                                       payload_sha256=sha(data), constructor=kind)
    group_ids = {r['groupId'] for r in old['groups']}
    current_groups = {r['Id'] for r in tables['map_nation_shop']}
    assert group_ids <= current_groups and len(group_ids) == len(old['groups'])
    levels = {(r['Id'], r['Level']): r for r in tables['shop_level_group']}
    for row in old['levels']:
        current = levels[(row['groupId'], row['level'])]
        assert (row['shopId'], row['experienceBoundary']) == (current['ShopId'], current['ExpBoundary'])
    for row in old['groups']:
        currencies = {int(item) for level in old['levels'] if level['groupId'] == row['groupId']
                      for item in levels[(level['groupId'], level['level'])]['Currencies']}
        assert currencies == {row['currencyItemId']}
    shops = {r['Id']: r for r in tables['shop']}
    for row in old['shops']:
        current = shops[row['id']]
        assert (row['refreshLimit'], row['refreshCycleType'], row['fixedGoods']) == (
            current['RefreshCountsLimit'], current['RefreshCycleType'], current['FixedGoodsList'])
    goods = {r['Id']: r for r in tables['shop_goods']}
    fields = dict(itemId='ItemId', itemCount='Count', currencyItemId='Currency', price='OriginalPrice',
                  inventory='Inventory', totalBuyLimit='TotalBuyCountLimit', refreshCycleType='RefreshCycleType',
                  supportsMultiple='SupportBuyMultiCount')
    for row in old['goods']:
        current = goods[row['id']]
        assert current['Condition'] is None and current['BuyCondition'] is None
        assert all(row[key] == current[field] for key, field in fields.items())
        assert row['id'] in shops[row['shopId']]['FixedGoodsList']
    for name, value in constructors.sources.items():
        if not value:
            continue
        paths = [(source.prepared_path / 'official-code' / directory / (name + '.cs')).relative_to(ROOT).as_posix()
                 for directory in ('common-source/Common', 'common-source/Common.LubanGen')]
        found = [path for path in paths if (ROOT / path).is_file()]
        assert found
        for path in found:
            read(path)
    for path in ('official-source.json', (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix(),
                 'scripts/bind_current_nation_shop_catalog.py', 'scripts/official_apk.py', 'scripts/official_tables.py'):
        read(path)
    assert raw.count(b'871_156598') == 1 and loader.count(b'871_156598') == 1
    payload = raw.replace(b'871_156598', b'911_156995')
    new_loader = loader.replace(b'871_156598', b'911_156995')
    for path, data in ((CATALOG, payload), (LOADER, new_loader)):
        target = folder / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    outputs = [dict(path=path, previous_sha256=sha(previous), sha256=sha(current))
               for path, previous, current in ((CATALOG, raw, payload), (LOADER, loader, new_loader))]
    assert all(sha((ROOT / path).read_bytes()) == digest for path, digest in inputs.items())
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                 tables=table_sources, outputs=outputs, catalog_meta_sha256=sha(meta), format_changed=False,
                 operation='Bind only the existing nation shop groups, levels, shops and goods to identical current table values. Preserve JSON format, all goods identities and Unity metadata; update the source version and loader gate.')
    (folder / 'plan.json').write_bytes((json.dumps(proof, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode())
    print('Staged identical current nation-shop data:', len(old['groups']), len(old['levels']), len(old['shops']), len(old['goods']))


def install(work):
    folder = work.resolve() / 'current-nation-shop-catalog-stage'
    proof = json.loads((folder / 'plan.json').read_bytes())
    assert proof['manifest'] == '911_156995' and not proof['format_changed'] and not (ROOT / RECEIPT).exists()
    for path, digest in proof['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Input changed', path)
    for row in proof['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((folder / 'staged' / row['path']).read_bytes()) == row['sha256']
    for row in proof['outputs']:
        (ROOT / row['path']).write_bytes((folder / 'staged' / row['path']).read_bytes())
    (ROOT / RECEIPT).write_bytes((folder / 'plan.json').read_bytes())
    print('Installed identical current nation-shop data')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else stage)(args.work)
