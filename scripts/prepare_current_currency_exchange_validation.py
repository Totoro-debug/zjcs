"""Prepare the existing demon result panel and its real reward binding in a private project."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from official_apk import ROOT
from validation_assemblies import stage_runtime_modules
from prepare_home_currency_windows_validation import stage_fixture
from prepare_focused_home_currency_unity import ASSEMBLIES, SEEDS, walk_guids
ROOTS=SEEDS+('Assets/Official/Home/UI/CurrencyWindows/PayMoneyChangeDialog.prefab',
 'Assets/Official/Home/UI/CurrencyWindows/ShopQuickBuyDialog.prefab')
SOURCES=()
def sha(value):return hashlib.sha256(value).hexdigest()
def prepare(work):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve()
    marker=json.loads((work/'.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    project=work/'focused-unity';assert not (project/'Temp/UnityLockfile').exists()
    plan=json.loads((work/'currency-exchange-plan.json').read_bytes())
    stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',ASSEMBLIES)
    support={}
    # The blur helper shares an assembly with unrelated map code. Preserve the
    # committed pair instead of taking concurrent, partially edited sources.
    for relative in ('Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineHudModule.Tasks.cs',
                     'Assets/Game/Runtime/Presentation/World/Mainline/Map13OfflinePlayerConditionEvaluator.cs',
                     'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.Data.cs'):
        raw=subprocess.check_output(['git','show','HEAD:unity/'+relative],cwd=ROOT)
        (project/relative).write_bytes(raw);support['unity/'+relative]=sha(raw)
    index={}
    for line in (work/'current-guid-index-recovered.txt').read_text(encoding='utf8').splitlines():
        match=re.match(r'(.+\.meta):guid: ([0-9a-f]{32})$',line)
        if match:index[match.group(2)]=Path(match.group(1)[:-5])
    inputs={};external=set();pending=[Path(x) for x in ROOTS];seen=set()
    proof=json.loads((ROOT/'assets/reference/home-currency-windows-native-source-manifest.json').read_bytes())
    for key in walk_guids(proof):
        if key in index and (ROOT/'unity'/index[key]).is_file():pending.append(index[key])
    while pending:
        path=pending.pop()
        if path in seen or path.suffix.lower()=='.cs':continue
        seen.add(path);source=ROOT/'unity'/path
        if not source.is_file():raise FileNotFoundError(source)
        data=source.read_bytes();inputs['unity/'+path.as_posix()]=sha(data)
        if 'unity/'+path.as_posix()==plan['output']['path']:
            data=(work/'currency-exchange-candidate.prefab').read_bytes();assert sha(data)==plan['output']['sha256']
        dest=project/path;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
        meta=Path(str(path)+'.meta')
        if (ROOT/'unity'/meta).is_file() and meta not in seen:pending.append(meta)
        if path.suffix.lower() in ('.asset','.prefab','.mat','.controller','.anim','.playable'):
            for key in re.findall(rb'\bguid:\s*([0-9a-f]{32})',data):
                token=key.decode()
                if token in index and (ROOT/'unity'/index[token]).is_file():pending.append(index[token])
                elif not token.startswith('0000000000000000'):external.add(token)
    # Confirmation font is changed in another chat; use the committed LFS payload
    # in the isolated project and record its exact content identity.
    font='Assets/Official/Dungeons/Confirmation/LanguageFont.asset'
    pointer=subprocess.check_output(['git','show','HEAD:unity/'+font],cwd=ROOT)
    match=re.fullmatch(rb'version https://git-lfs.github.com/spec/v1\noid sha256:([0-9a-f]{64})\nsize ([0-9]+)\n',pointer);assert match
    digest=match.group(1).decode();blob=ROOT/'.git/lfs/objects'/digest[:2]/digest[2:4]/digest
    raw=blob.read_bytes();assert sha(raw)==digest and len(raw)==int(match.group(2))
    (project/font).write_bytes(raw);inputs['unity/'+font]=digest
    fixture_dir=work/'currency-exchange-fixture-data';fixture_dir.mkdir(exist_ok=True)
    shutil.copyfile(ROOT/'assets/reference/home-currency-windows-native-source-manifest.json',fixture_dir/'home-currency-windows-native-source-manifest.json')
    stage_fixture(fixture_dir,project)
    folder=project/'Assets/HomeCurrencyWindowsNativeValidation'
    extension=(ROOT/'scripts/fixtures/current_currency_exchange_validation.cs').read_bytes()
    (folder/'CurrentCurrencyExchangeValidation.cs').write_bytes(extension)
    fixture=(folder/'HomeCurrencyWindowsNativeValidation.cs').read_bytes()
    stub=''
    record=dict(inputs=inputs,external_guids=sorted(external),fixture_sha256=sha(fixture),extension_sha256=sha(extension),
        controlled_home_stub_sha256=sha(stub.encode()),committed_support=support,candidate_sha256=plan['output']['sha256'])
    (work/'currency-exchange-overlay.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Prepared original currency exchange and isolated profile bindings.',flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);prepare(parser.parse_args().work)
