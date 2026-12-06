"""Prepare the existing demon item detail with its real binding in a private project."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from official_apk import ROOT
from validation_assemblies import stage_runtime_modules
ROOTS=('Assets/Official/Combat/DemonResult/Resources/Combat/DemonResult/catalog.asset',
 'Assets/Game/Resources/Partners/OfficialPartnerAssetCatalog.asset',
 'Assets/Game/Resources/Partners/OfficialPartnerFriendshipWindowAssetCatalog.asset',
 'Assets/Game/Resources/Home/OfflineHomeHudAssets.asset')
ASSEMBLIES=('Zjcs.Official.BattleResultUI','Zjcs.Official.ItemDetailUI','Zjcs.Offline.PartnersUI',
 'Zjcs.Offline.ProfessionUI','Zjcs.Offline.Progression','Zjcs.Official.WorldUI',
 'Zjcs.Offline.HomeHudUI','Zjcs.Presentation.World')
SOURCES=('Assets/Game/Runtime/Presentation/Home/OfficialDemonResultAssets.cs',
         'Assets/Game/Runtime/Presentation/Home/OfflineDemonResultItemBindings.cs')
def sha(value):return hashlib.sha256(value).hexdigest()
def prepare(work):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve()
    marker=json.loads((work/'.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    project=work/'focused-unity';assert not (project/'Temp/UnityLockfile').exists()
    plan=json.loads((work/'demon-result-item-detail-plan.json').read_bytes())
    stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',ASSEMBLIES)
    support={}
    # The blur helper shares an assembly with unrelated map code. Preserve the
    # committed pair instead of taking concurrent, partially edited sources.
    for relative in ('Assets/Game/Runtime/Presentation/World/Mainline/Map13OfflinePlayerConditionEvaluator.cs',
                     'Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.Data.cs'):
        raw=subprocess.check_output(['git','show','HEAD:unity/'+relative],cwd=ROOT)
        (project/relative).write_bytes(raw);support['unity/'+relative]=sha(raw)
    index={}
    for line in (work/'current-guid-index-recovered.txt').read_text(encoding='utf8').splitlines():
        match=re.match(r'(.+\.meta):guid: ([0-9a-f]{32})$',line)
        if match:index[match.group(2)]=Path(match.group(1)[:-5])
    inputs={};external=set();pending=[Path(x) for x in ROOTS];seen=set()
    while pending:
        path=pending.pop()
        if path in seen or path.suffix.lower()=='.cs':continue
        seen.add(path);source=ROOT/'unity'/path
        if not source.is_file():raise FileNotFoundError(source)
        data=source.read_bytes();inputs['unity/'+path.as_posix()]=sha(data)
        if 'unity/'+path.as_posix()==plan['output']['path']:
            data=(work/'demon-result-item-detail-candidate.prefab').read_bytes();assert sha(data)==plan['output']['sha256']
        dest=project/path;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
        meta=Path(str(path)+'.meta')
        if (ROOT/'unity'/meta).is_file() and meta not in seen:pending.append(meta)
        if path.suffix.lower() in ('.asset','.prefab','.mat','.controller','.anim','.playable'):
            for key in re.findall(rb'\bguid:\s*([0-9a-f]{32})',data):
                token=key.decode()
                if token in index and (ROOT/'unity'/index[token]).is_file():pending.append(index[token])
                elif not token.startswith('0000000000000000'):external.add(token)
    folder=project/'Assets/CurrentDemonResultBindings';folder.mkdir(exist_ok=True)
    for name in SOURCES:
        source=ROOT/'unity'/name;dest=folder/source.name
        shutil.copyfile(source,dest);shutil.copyfile(Path(str(source)+'.meta'),Path(str(dest)+'.meta'))
        inputs['unity/'+name]=sha(source.read_bytes())
    stub='using UnityEngine; namespace Zjcs.Presentation.Home { public sealed class HomeFeatureRuntime : MonoBehaviour { public object Profile => null; public long ItemCount(int id) => 0; } }\n'
    (folder/'ControlledHomeFeatureRuntime.cs').write_text(stub,encoding='utf8',newline='\n')
    refs=['Unity.ugui','UnityEngine.UI','Unity.TextMeshPro',*ASSEMBLIES,'Zjcs.Official.ProfessionUI',
          'Zjcs.Official.World.NativeLabelUI','Zjcs.Combat.Official','Zjcs.Official.HomeAwardUI']
    (folder/'Zjcs.CurrentDemonResultBindings.asmdef').write_text(json.dumps(dict(name='Zjcs.CurrentDemonResultBindings',references=refs),indent=2)+'\n',encoding='utf8',newline='\n')
    fixture=(ROOT/'scripts/fixtures/current_demon_result_item_detail_validation.cs').read_bytes()
    folder=project/'Assets/CurrentDemonResultItemDetailValidation';folder.mkdir(exist_ok=True)
    (folder/'CurrentDemonItemDetailValidation.cs').write_bytes(fixture)
    refs.append('Zjcs.CurrentDemonResultBindings')
    (folder/'Zjcs.CurrentDemonItemDetailValidation.asmdef').write_text(json.dumps(dict(name='Zjcs.CurrentDemonItemDetailValidation',references=refs,includePlatforms=['Editor']),indent=2)+'\n',encoding='utf8',newline='\n')
    record=dict(inputs=inputs,external_guids=sorted(external),fixture_sha256=sha(fixture),
        controlled_home_stub_sha256=sha(stub.encode()),committed_support=support,candidate_sha256=plan['output']['sha256'])
    (work/'demon-result-item-detail-overlay.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Prepared original demon item binding with controlled empty inventory.',flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);prepare(parser.parse_args().work)
