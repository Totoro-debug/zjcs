"""Install the current demon result item-detail window after native interaction and lifecycle checks."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_apk import ROOT
from prepare_current_partner_native import documents
from stage_current_demon_result_item_detail_prefab import HISTORY, TARGET
from validation_assemblies import resolve_runtime_modules
from prepare_current_demon_result_item_detail_validation import ROOTS, ASSEMBLIES, SOURCES

RECEIPT='assets/reference/current-demon-result-item-detail-prefab-source-manifest.json'
FIXTURE='scripts/fixtures/current_demon_result_item_detail_validation.cs'



def sha(raw):return hashlib.sha256(raw).hexdigest()
def load(path):return json.loads(path.read_text(encoding='utf-8-sig'))


def install(work):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve()
    marker=load(work/'.zjcs-validation.json');assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    project=work/'focused-unity';assert not (project/'Temp/UnityLockfile').exists()
    plan=load(work/'demon-result-item-detail-plan.json');candidate=work/'demon-result-item-detail-candidate.prefab'
    assert plan['manifest']==current_version() and plan['format_changed'] and not plan['installed']
    assert plan['output']['path']==TARGET and sha(candidate.read_bytes())==plan['output']['sha256'] and not (ROOT/RECEIPT).exists()
    for path,digest in plan['inputs'].items():assert sha((ROOT/path).read_bytes())==digest,path
    assert sha((ROOT/TARGET).read_bytes())==plan['output']['previous_sha256']
    assert sha((ROOT/(TARGET+'.meta')).read_bytes())==plan['output']['meta_sha256']
    assert sha((project/Path(TARGET).relative_to('unity')).read_bytes())==plan['output']['sha256']
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    for path in (TARGET,HISTORY,FIXTURE):assert path not in dirty and path+'.meta' not in dirty,path
    overlay=load(work/'demon-result-item-detail-overlay.json')
    test=project/'Assets/CurrentDemonResultItemDetailValidation/CurrentDemonItemDetailValidation.cs'
    assert test.read_bytes()==(ROOT/FIXTURE).read_bytes() and overlay['fixture_sha256']==sha(test.read_bytes())
    for relative in SOURCES:
        source=ROOT/'unity'/relative;tested=project/'Assets/CurrentDemonResultBindings'/source.name
        name='unity/'+relative
        assert name not in dirty and tested.read_bytes().replace(b'\r\n',b'\n')==source.read_bytes().replace(b'\r\n',b'\n')
        assert sha(source.read_bytes())==overlay['inputs'][name]
        assert Path(str(tested)+'.meta').read_bytes()==Path(str(source)+'.meta').read_bytes()
    stub=project/'Assets/CurrentDemonResultBindings/ControlledHomeFeatureRuntime.cs'
    assert sha(stub.read_bytes())==overlay['controlled_home_stub_sha256']
    result=load(work/'demon-result-item-detail-unity-exit.json')
    assert result['exit_code']==0 and Path(result['project']).resolve()==project
    log=(work/'demon-result-item-detail-unity.log').read_text(encoding='utf8',errors='replace')
    assert 'CURRENT_DEMON_ITEM_DETAIL_PASSED:' in log and 'Shader error' not in log and 'error CS' not in log
    visual=load(work/'demon-result-item-detail-visual-inspection.json');assert visual['reviewed'] and len(visual['screenshots'])==2
    for path,digest in visual['screenshots'].items():
        path=Path(path);assert path.parent==work and sha(path.read_bytes())==digest
    index={}
    for line in (work/'current-guid-index-recovered.txt').read_text(encoding='utf8').splitlines():
        match=re.match(r'(.+\.meta):guid: ([0-9a-f]{32})$',line)
        if match:
            path=Path(match.group(1)[:-5])
            if (ROOT/'unity'/path).is_file():index[match.group(2)]=path
    def committed(path):
        name='unity/'+path.as_posix()
        return subprocess.check_output(['git','show','HEAD:'+name],cwd=ROOT) if name in dirty else (ROOT/name).read_bytes()
    pending=[Path(x) for x in ROOTS];seen=set();inputs={};external=set();dynamic=[]
    while pending:
        path=pending.pop()
        if path in seen or path.suffix.lower()=='.cs':continue
        seen.add(path);src=ROOT/'unity'/path;staged=project/path
        assert src.is_file() and staged.is_file(),str(path)
        original=committed(path);actual=staged.read_bytes()
        if 'unity/'+path.as_posix()==TARGET:assert sha(actual)==plan['output']['sha256']
        elif b'm_Name: FZY4K SDF - dynamic Atlas' in original:
            def without_dynamic_pixels(data):
                value=documents(data.decode('utf-8-sig'))
                for record in value.values():
                    for kind,fields in record.items():
                        if not isinstance(fields,dict):continue
                        fields.pop('_typelessdata',None)
                        if kind=='Texture2D':
                            for key in ('m_VTOnly','m_AlphaIsTransparency'):
                                assert fields.pop(key,0)==0
                            content_hash=fields.pop('m_ImageContentsHash',None)
                            assert content_hash in (None,{'serializedVersion':2,'Hash':0})
                def normalized(item):
                    if item is None:return ''
                    if isinstance(item,dict):return {key:normalized(val) for key,val in item.items()}
                    if isinstance(item,list):return [normalized(val) for val in item]
                    return item
                return normalized(value)
            assert without_dynamic_pixels(actual)==without_dynamic_pixels(original),str(path)
            dynamic.append(dict(path='unity/'+path.as_posix(),initial_sha256=sha(original),after_play_sha256=sha(actual)))
        elif path.as_posix()=='Assets/Game/Resources/Combat/FZY4K-Dynamic.asset':
            before,after=(documents(data.decode('utf-8-sig')) for data in (original,actual))
            old_font=before[11400000]['MonoBehaviour'];new_font=after[11400000]['MonoBehaviour']
            for key in ('m_GlyphTable','m_CharacterTable','m_UsedGlyphRects'):
                old_rows=old_font.pop(key);new_rows=new_font.pop(key)
                assert new_rows[:len(old_rows)]==old_rows,(path,key)
            old_font.pop('m_FreeGlyphRects');new_font.pop('m_FreeGlyphRects')
            for record in (before,after):
                for entry in record.values():
                    for fields in entry.values():
                        if isinstance(fields,dict):fields.pop('_typelessdata',None)
            assert before==after,str(path)
            dynamic.append(dict(path='unity/'+path.as_posix(),initial_sha256=sha(original),after_play_sha256=sha(actual)))
        else:assert actual.replace(b'\r\n',b'\n')==original.replace(b'\r\n',b'\n'),str(path)
        inputs['unity/'+path.as_posix()]=sha(original)
        meta=Path(str(path)+'.meta')
        if (ROOT/'unity'/meta).is_file() and meta not in seen:pending.append(meta)
        if path.suffix.lower() in ('.asset','.prefab','.mat','.controller','.anim','.playable'):
            for token in re.findall(rb'\bguid:\s*([0-9a-f]{32})',original):
                token=token.decode()
                if token in index:pending.append(index[token])
                elif not token.startswith('0000000000000000'):external.add(token)
    root=ROOT/'unity/Assets/Game/Runtime';modules,selected,external_assemblies=resolve_runtime_modules(root,ASSEMBLIES)
    tracked=set(subprocess.check_output(['git','ls-files','-z','--','unity/Assets/Game/Runtime'],cwd=ROOT).decode().split('\0'))
    runtime={};support_differences={};uncommitted_support={}
    for assembly in selected:
        folder=modules[assembly].parent;staged_folder=project/folder.relative_to(ROOT/'unity')
        for staged in staged_folder.rglob('*.cs'):
            src=ROOT/'unity'/staged.relative_to(project);parent=src.parent
            while parent!=folder and not list(parent.glob('*.asmdef')) and not list(parent.glob('*.asmref')):parent=parent.parent
            if parent!=folder:continue
            name=src.relative_to(ROOT).as_posix()
            if name not in tracked:
                assert name=='unity/Assets/Game/Runtime/Official/EquipmentUI/EquipmentIconAssets.cs',name
                snapshot=work/'demon-equipment-support.cs';assert staged.read_bytes()==snapshot.read_bytes()
                uncommitted_support[name]=sha(staged.read_bytes());continue
            original=committed(staged.relative_to(project));actual=staged.read_bytes()
            if actual.replace(b'\r\n',b'\n')!=original.replace(b'\r\n',b'\n'):
                # The only presentation-world method exercised is the unchanged
                # blur helper; the item test uses a controlled inventory port.
                assert name.startswith('unity/Assets/Game/Runtime/Presentation/World/') or name in (
                    'unity/Assets/Game/Runtime/Offline/Progression/OfflineCharacterProgressionService.cs',
                    'unity/Assets/Game/Runtime/Official/Combat/FightBattleExecutor.cs'),name
                assert not name.endswith('/OfficialDungeonPopupMask.cs'),name
                support_differences[name]=dict(tested_sha256=sha(actual),current_sha256=sha(original))
            runtime[name]=sha(actual)
    assert len(runtime)>100 and len(inputs)>100
    tools=('scripts/stage_current_demon_result_item_detail_prefab.py',
        'scripts/prepare_current_demon_result_item_detail_validation.py',
        'scripts/test_current_demon_result_item_detail_unity.ps1',
        'scripts/run_on_validation_desktop.py','scripts/install_current_demon_result_item_detail_prefab.py',FIXTURE)
    plan['historical_bundle_url']=load(work/'comparison.json')['downloads'][plan['historical_source']['bundle_hash']]['url']
    plan['installed']=True
    plan['validation']=dict(mode='Isolated Unity native Play Mode',visual_inspected=True,
        scope='Actual demon item-detail prefab and existing item binding: item 41021, text, icon, quality, count and mask close.',
        limits='Home owner is a controlled zero-inventory stub; the full result screen, profile persistence and Windows Player remain separate.',
        binding_sources={name:overlay['inputs']['unity/'+name] for name in SOURCES},controlled_home_stub_sha256=sha(stub.read_bytes()),
        fixture_sha256=sha(test.read_bytes()),asset_inputs=inputs,dynamic_font_atlases=dynamic,
        unmapped_external_guids=sorted(external),external_assemblies=sorted(external_assemblies),runtime_inputs=runtime,
        unrelated_support_code_differences=support_differences,uncommitted_support_code=uncommitted_support,
        tools={name:sha((ROOT/name).read_bytes()) for name in tools})
    backup=work/'demon-result-item-detail-original.prefab';assert not backup.exists();backup.write_bytes((ROOT/TARGET).read_bytes())
    assert sha(backup.read_bytes())==plan['output']['previous_sha256']
    (ROOT/TARGET).write_bytes(candidate.read_bytes())
    (ROOT/RECEIPT).write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Installed validated current home demon result item-detail window.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    install(parser.parse_args().work)
