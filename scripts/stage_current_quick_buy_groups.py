"""Stage current official group limits for the quick-buy entries already installed."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from official_tables import Constructors

WISH = 'unity/Assets/Game/Resources/Wishes/wishes-runtime.json'
HOME = 'unity/Assets/Official/Home/UI/CurrencyWindows/home-currency-windows-rules.json'
OUTPUT = 'unity/Assets/Game/Resources/QuickBuy/quick-buy-groups.json'


def sha(raw): return hashlib.sha256(raw).hexdigest()


def stage(work):
    work = work.resolve(); assert work.parent == (ROOT/'output/validation').resolve()
    marker = json.loads((work/'.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    dirty = set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    inputs = {}
    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT/path).read_bytes(); inputs[path] = sha(raw); return raw
    wish, home = json.loads(read(WISH)), json.loads(read(HOME))
    existing = {int(row['ItemId']) for row in wish['quickBuys']}
    existing.update(int(row['ItemId']) for row in home['tables']['quick_buy'])
    source = OfficialSource(); cache = source.prepared_path/'native-conversion'
    constructors = Constructors(source.prepared_path/'official-code')
    mapping = {name.rsplit('/',1)[-1]:kind for kind,name in
               re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)',constructors.source('Tables'))}
    with CurrentNativeApk(cache, source.version) as apk:
        union = apk.native_union_identity; assert sha(read(union['path'])) == union['sha256']
        asset, = [obj for obj in apk.objects('defaultpackage_assets_config_luban.bundle')
                  if obj.type.name == 'TextAsset' and obj.read().m_Name.rsplit('/',1)[-1] == 'quick_buy_limit_group.g']
        payload = asset.read().m_Script.encode('utf8','surrogateescape')
        data_path = (source.prepared_path/'official-data/quick_buy_limit_group.g.bytes').relative_to(ROOT).as_posix()
        assert payload == read(data_path)
        rows = constructors.table(payload, mapping['quick_buy_limit_group'])
        groups = [row for row in rows if row['NormalItemId'] in existing or row['EnhancedItemId'] in existing]
        provenance = apk.provenance(asset)
        native_hash = sha(asset.get_raw_data())
    code = source.prepared_path/'official-code'
    code_names = ('common-source/Common/QuickBuyLimitUtils.cs',
                  'common-source/Common/QuickBuyLimitGroupInfo.cs',
                  'common-source/Common/PlayerQuickBuyDataExt.cs',
                  'launch-source/Common/RegionCodeEnum.cs')
    verified = source.verify_code_files([code/name for name in code_names])
    for path,digest in verified.items(): assert sha(read(path)) == digest
    for name in ('scripts/stage_current_quick_buy_groups.py','scripts/official_tables.py',
                 'scripts/current_native_apk.py','scripts/official_apk.py'):
        read(name)
    for path,digest in inputs.items(): assert sha((ROOT/path).read_bytes()) == digest, path
    raw = (json.dumps(dict(manifest=source.version,groups=groups),ensure_ascii=False,indent=2)+'\n').encode('utf8')
    target = work/'quick-buy-stage/current-quick-buy-groups.json'; assert not target.exists(); target.write_bytes(raw)
    plan = dict(manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,
                source=provenance,source_object_sha256=native_hash,payload_sha256=sha(payload),
                constructor=mapping['quick_buy_limit_group'],selected_existing_item_ids=sorted(existing),
                groups=groups,output=dict(path=OUTPUT,sha256=sha(raw)),installed=False)
    (work/'quick-buy-stage/current-quick-buy-groups-plan.json').write_text(
        json.dumps(plan,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Staged',len(groups),'current quick-buy groups referenced by installed entries.',flush=True)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    stage(parser.parse_args().work)
