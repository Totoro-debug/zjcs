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
ROOTS=('Assets/StreamingAssets/PartnerNpcShared/Config/Binary/level_prop.g.bytes',
 'Assets/Official/Combat/ArenaResult/Resources/Combat/ArenaResult/catalog.asset',
 'Assets/Official/Partners/Appearance/Resources/Partners/appearance-resources.asset',
 'Assets/Official/DailyChallenges/UI/Rank/Resources/DailyChallenges/Rank/PartAssets.asset',
 'Assets/Game/Resources/Partners/OfficialPartnerNpcRuntimeCatalog.asset',
 'Assets/Game/Resources/Partners/OfficialPartnerNpcIconImages.asset',
 'Assets/Official/Partners/Appearance/Resources/Partners/appearance-asset-manager-config.asset',
 'Assets/Official/Combat/SceneCharacterAppearance/Resources/Combat/SceneAppearance/AppearanceAnimNameCombineRule.asset',
 'Assets/Game/Resources/Character/OfficialCharacterAssetCatalog.asset',
 'Assets/Game/Resources/Partners/OfficialPartnerPlayerPortraitResources.asset',
 'Assets/Official/Combat/SceneCharacterAppearance/Resources/Combat/SceneAppearance/skin-defaults.json',
 'Assets/Official/Combat/SceneCharacterAppearance/Resources/Combat/SceneAppearance/appearance-tables.json',
 'Assets/Game/Resources/Partners/OfficialPartnerAssetCatalog.asset',
 'Assets/Game/Resources/Partners/OfficialPartnerFriendshipWindowAssetCatalog.asset',
 'Assets/Game/Resources/Home/OfflineHomeHudAssets.asset')
ASSEMBLIES=('Zjcs.Official.BattleResultUI','Zjcs.Official.ItemDetailUI','Zjcs.Offline.PartnersUI',
 'Zjcs.Offline.ProfessionUI','Zjcs.Offline.Progression','Zjcs.Official.WorldUI',
 'Zjcs.Offline.HomeHudUI','Zjcs.Presentation.World')
SOURCES=('Assets/Game/Runtime/Presentation/Home/OfficialArenaResultAssets.cs',)
def sha(value):return hashlib.sha256(value).hexdigest()
def prepare(work):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve()
    marker=json.loads((work/'.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    project=work/'focused-unity';assert not (project/'Temp/UnityLockfile').exists()
    plan=json.loads((work/'arena-result-panel-plan.json').read_bytes())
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
            data=(work/'arena-result-panel-candidate.prefab').read_bytes();assert sha(data)==plan['output']['sha256']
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
    stub='using UnityEngine; namespace Zjcs.Presentation.Home { public sealed class HomeFeatureRuntime : MonoBehaviour { public object Profile => new object(); public long ItemCount(int id) => 0; } }\n'
    (folder/'ControlledHomeFeatureRuntime.cs').write_text(stub,encoding='utf8',newline='\n')
    refs=['Unity.ugui','UnityEngine.UI','Unity.TextMeshPro',*ASSEMBLIES,'Zjcs.Official.ProfessionUI',
          'Zjcs.Official.World.NativeLabelUI','Zjcs.Combat.Official','Zjcs.Official.HomeAwardUI',
          'Zjcs.Offline.State','Unity.RenderPipelines.Universal.Runtime','Unity.RenderPipelines.Core.Runtime']
    (folder/'Zjcs.CurrentDemonResultBindings.asmdef').write_text(json.dumps(dict(name='Zjcs.CurrentDemonResultBindings',references=refs),indent=2)+'\n',encoding='utf8',newline='\n')
    fixture=(ROOT/'scripts/fixtures/current_arena_result_panel_validation.cs').read_bytes()
    folder=project/'Assets/CurrentArenaResultPanelValidation';folder.mkdir(exist_ok=True)
    (folder/'CurrentArenaResultPanelValidation.cs').write_bytes(fixture)
    refs.append('Zjcs.CurrentDemonResultBindings')
    (folder/'Zjcs.CurrentArenaResultPanelValidation.asmdef').write_text(json.dumps(dict(name='Zjcs.CurrentArenaResultPanelValidation',references=refs,includePlatforms=['Editor']),indent=2)+'\n',encoding='utf8',newline='\n')
    record=dict(inputs=inputs,external_guids=sorted(external),fixture_sha256=sha(fixture),
        controlled_home_stub_sha256=sha(stub.encode()),committed_support=support,candidate_sha256=plan['output']['sha256'])
    (work/'arena-result-panel-overlay.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Prepared original arena result panel and actor bindings.',flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);prepare(parser.parse_args().work)
