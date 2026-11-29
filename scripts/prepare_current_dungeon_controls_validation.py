"""Prepare native control imports, actual tab transitions and layout rendering."""
import argparse
import json
from pathlib import Path
import re
import shutil
from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory


def prepare(work,kind='controls',*,folder_name=None):
    if kind not in ('controls','difficulty-tabs','arena-rating','reward-slot','award-row','item-icon','item-award','player-row','claim','result-window','shared-confirm'):raise ValueError('Select a reviewed native control family')
    title={'controls':'Controls','difficulty-tabs':'DifficultyTabs','arena-rating':'ArenaRating','reward-slot':'RewardSlot','award-row':'AwardRow','item-icon':'ItemIcon','item-award':'ItemAward','player-row':'PlayerRow','claim':'Claim','result-window':'ResultWindow','shared-confirm':'SharedConfirm'}[kind];slug=kind.replace('-','_')
    work=work_directory(work);folder=work/(folder_name or 'current-dungeon-'+kind);project=work/'movement-effects-unity'
    (work/('dungeon-'+kind+'-result.json')).write_text(json.dumps(dict(passed=False,pending=True))+'\n',encoding='utf-8')
    receipt=folder/'source-manifest.json';proof=json.loads(receipt.read_bytes());rows={r['path']:r for r in proof['outputs']}
    canonical={};aliases={};isolated={};compiled=[]
    for name in ('window-validation-inputs.json','room-validation-inputs.json'):
        isolated.update(json.loads((work/'current-dungeon-route'/name).read_bytes()).get('aliases',{}))
    for manifest in (ROOT/'assets/reference/dungeon-ui').glob('current-*-source-manifest.json'):
        document=json.loads(manifest.read_bytes())
        for row in document.get('installed_outputs',[]):
            if row['path'].endswith('.meta') and (ROOT/row['path'][:-5]).is_file():
                tokens=re.findall(r'^guid: ([a-f0-9]{32})$',(ROOT/row['path']).read_text(),re.M)
                if tokens:canonical[tokens[0]]=row['path'][:-5]
    clone_guids={}
    if kind in ('result-window','shared-confirm'):
        for meta in (project/'Assets').rglob('*.meta'):
            target=Path(str(meta)[:-5])
            if not target.is_file():continue
            tokens=re.findall(r'^guid: ([a-f0-9]{32})$',meta.read_text('utf-8-sig'),re.M)
            if tokens:clone_guids.setdefault(tokens[0],[]).append(target)
    for row in proof['outputs']:
        source=ROOT/row['staged']['path']
        if identity(source)!=row['staged']:raise ValueError('Current staged control changed')
        if row['path'].endswith('.meta'):continue
        meta=ROOT/rows[row['path']+'.meta']['staged']['path'];token,=re.findall(r'^guid: ([a-f0-9]{32})$',meta.read_text(),re.M)
        own_target=project/Path(row['path']).relative_to('unity')
        clone_matches=[p for p in clone_guids.get(token,[]) if p!=own_target]
        if kind in ('result-window','shared-confirm') and token not in canonical and clone_matches:
            if len(clone_matches)!=1 or clone_matches[0].read_bytes()!=source.read_bytes():raise ValueError('Review the isolated shared dependency GUID: '+row['path'])
            target=clone_matches[0];aliases[row['path']]=target.relative_to(project).as_posix()
        elif token in canonical and canonical[token]!=row['path']:
            original=ROOT/canonical[token]
            if original.read_bytes()!=source.read_bytes():raise ValueError('Shared current control dependency differs')
            target=project/isolated.get(canonical[token],original.relative_to(ROOT/'unity').as_posix())
            if not target.is_file() or target.read_bytes()!=source.read_bytes():raise ValueError('Import current shared control dependency first')
            aliases[row['path']]=target.relative_to(project).as_posix()
        else:
            target=project/Path(row['path']).relative_to('unity');target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,target);shutil.copyfile(meta,Path(str(target)+'.meta'))
        if kind=='shared-confirm'and target.suffix.lower()=='.wav':
            # Earlier isolated native aliases used Unity's default compressed
            # importer. Exercise the actual current lossless importer as well
            # as the already-identical WAV and GUID.
            shutil.copyfile(meta,Path(str(target)+'.meta'))
        compiled.append(identity(target))
    source=ROOT/proof['language_font']['path'];target=project/Path(proof['language_font']['path']).relative_to('unity')
    if identity(source)!=proof['language_font']:raise ValueError('Current native language font changed')
    shutil.copyfile(source,target);compiled.append(identity(target));runtime=[]
    for name in ('WorldTabItem','WorldTabAnimatorTransition','WorldTabGroup','WorldTabTransition','WorldLayoutElementClamper'):
        source=ROOT/'unity/Assets/Game/Runtime/Official/WorldUI'/(name+'.cs');target=project/source.relative_to(ROOT/'unity')
        shutil.copyfile(source,target);shutil.copyfile(Path(str(source)+'.meta'),Path(str(target)+'.meta'))
        runtime.append(dict(source=identity(source),compiled=identity(target)))
    reference=None
    controller_compatibility=None
    binding_proof=None
    if kind=='shared-confirm':
        from prepare_current_shared_confirm_controller import verify
        controller_compatibility=verify()
        for name in ('WorldConfirmDialog.cs','WorldConfirmDialog.cs.meta','WorldConfirmTextArgs.cs','WorldConfirmTextArgs.cs.meta'):
            source=ROOT/'unity/Assets/Game/Runtime/Official/WorldUI'/name;target=project/source.relative_to(ROOT/'unity')
            shutil.copyfile(source,target);runtime.append(dict(source=identity(source),compiled=identity(target)))
    if kind=='result-window':
        from prepare_current_dungeon_result_window_validation import copy_runtime
        runtime.extend(copy_runtime(project))
    if kind=='claim':
        from prepare_current_dungeon_claim_controller import verify
        controller_compatibility=verify()
        for source in (ROOT/'unity/Assets/Game/Runtime/Official/DungeonSettlementUI').rglob('*'):
            if not source.is_file():continue
            target=project/source.relative_to(ROOT/'unity');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
            runtime.append(dict(source=identity(source),compiled=identity(target)))
        for assembly in list((project/'Assets/CurrentDungeonImageConsumers').glob('*.asmdef'))+list((project/'Assets/Editor').glob('*.asmdef')):
            data=json.loads(assembly.read_bytes());data['references']=sorted(set(data['references'])|{'Zjcs.Official.DungeonSettlementUI','Zjcs.Official.PartnerDetailUI'})
            assembly.write_bytes((json.dumps(data,indent=2)+'\n').encode());compiled.append(identity(assembly))
    if kind=='award-row':
        original=ROOT/'unity/Assets/Game/Runtime/Official/BattleResultUI'
        for source in original.rglob('*'):
            if not source.is_file():continue
            target=project/source.relative_to(ROOT/'unity');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
            runtime.append(dict(source=identity(source),compiled=identity(target)))
        assemblies=list((project/'Assets/CurrentDungeonImageConsumers').glob('*.asmdef'))+list((project/'Assets/Editor').glob('*.asmdef'))
        for assembly in assemblies:
            data=json.loads(assembly.read_bytes());data['references']=sorted(set(data['references'])|{'Zjcs.Official.BattleResultUI'})
            assembly.write_bytes((json.dumps(data,indent=2)+'\n').encode());compiled.append(identity(assembly))
    if kind=='player-row':
        copies=(
            ('Presentation/Home/DailyDungeonResultPlayerRowAdapter.Native.cs','Assets/CurrentDungeonImageConsumers/DailyDungeonResultPlayerRowAdapter.cs'),
            ('Presentation/Home/OfficialDungeonResultChestView.cs','Assets/CurrentDungeonImageConsumers/OfficialDungeonResultChestView.cs'),
            ('Presentation/Home/DailyDungeonAwardAutoScroll.cs','Assets/CurrentDungeonImageConsumers/DailyDungeonAwardAutoScroll.cs'),
            ('Official/ProfessionUI/AnimationSoundPlayer.cs','Assets/Game/Runtime/Official/ProfessionUI/AnimationSoundPlayer.cs'),
            ('Official/TeamUI/TeamPlayerIconMeHpSliderNormal.cs','Assets/Game/Runtime/Official/TeamUI/TeamPlayerIconMeHpSliderNormal.cs'),
            ('Official/WorldUI/WorldStateSwitcher.cs','Assets/Game/Runtime/Official/WorldUI/WorldStateSwitcher.cs'),
        )
        for relative,output in copies:
            source=ROOT/'unity/Assets/Game/Runtime'/relative;target=project/output;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
            meta=ROOT/'unity/Assets/Game/Runtime/Presentation/Home/DailyDungeonResultPlayerRowAdapter.cs.meta' if relative.endswith('.Native.cs') else Path(str(source)+'.meta')
            shutil.copyfile(meta,Path(str(target)+'.meta'));runtime.append(dict(source=identity(source),compiled=identity(target)))
        dependencies=('Zjcs.Official.TeamUI','Zjcs.Official.BattleResultUI','Zjcs.Official.ProfessionUI','Zjcs.Official.PartnerDetailUI','Zjcs.Offline.PartnersUI')
        for assembly in list((project/'Assets/CurrentDungeonImageConsumers').glob('*.asmdef'))+list((project/'Assets/Editor').glob('*.asmdef')):
            data=json.loads(assembly.read_bytes());data['references']=sorted(set(data['references'])|set(dependencies))
            assembly.write_bytes((json.dumps(data,indent=2)+'\n').encode());compiled.append(identity(assembly))
    if kind=='item-award':
        original=ROOT/'unity/Assets/Game/Runtime/Official/HomeAwardUI'
        for source in original.rglob('*'):
            if not source.is_file():continue
            target=project/source.relative_to(ROOT/'unity');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
            runtime.append(dict(source=identity(source),compiled=identity(target)))
        assemblies=list((project/'Assets/CurrentDungeonImageConsumers').glob('*.asmdef'))+list((project/'Assets/Editor').glob('*.asmdef'))
        for assembly in assemblies:
            data=json.loads(assembly.read_bytes());data['references']=sorted(set(data['references'])|{'Zjcs.Official.HomeAwardUI'})
            assembly.write_bytes((json.dumps(data,indent=2)+'\n').encode());compiled.append(identity(assembly))
        for relative,target_relative in (
            ('Presentation/Home/DailyDungeonResultItemIconAdapter.Visuals.cs','Assets/CurrentDungeonImageConsumers/DailyDungeonResultItemIconAdapter.cs'),
            ('Presentation/Home/DailyDungeonUiBindingModule.cs','Assets/CurrentDungeonImageConsumers/DailyDungeonUiBindingModule.cs'),
        ):
            source=ROOT/'unity/Assets/Game/Runtime'/relative;target=project/target_relative;shutil.copyfile(source,target)
            runtime.append(dict(source=identity(source),compiled=identity(target)))
    if kind=='item-icon':
        source=ROOT/'unity/Assets/Game/Runtime/Presentation/Home/DailyDungeonResultItemIconAdapter.Visuals.cs'
        target=project/'Assets/CurrentDungeonImageConsumers/DailyDungeonResultItemIconAdapter.cs'
        shutil.copyfile(source,target)
        shutil.copyfile(ROOT/'unity/Assets/Game/Runtime/Presentation/Home/DailyDungeonResultItemIconAdapter.cs.meta',Path(str(target)+'.meta'))
        runtime.append(dict(source=identity(source),compiled=identity(target)))
        for name in ('WorldItemProgress','WorldStateSwitcher'):
            source=ROOT/'unity/Assets/Game/Runtime/Official/WorldUI'/(name+'.cs');target=project/source.relative_to(ROOT/'unity')
            shutil.copyfile(source,target);shutil.copyfile(Path(str(source)+'.meta'),Path(str(target)+'.meta'))
            runtime.append(dict(source=identity(source),compiled=identity(target)))
    if kind=='reward-slot':
        source=ROOT/'unity/Assets/Game/Runtime/Presentation/Home/DailyDungeonResultAwardSlotAdapter.cs';target=project/'Assets/CurrentDungeonImageConsumers'/source.name
        shutil.copyfile(source,target);shutil.copyfile(Path(str(source)+'.meta'),Path(str(target)+'.meta'))
        runtime.append(dict(source=identity(source),compiled=identity(target)))
    if kind in ('reward-slot','award-row','item-icon','item-award','player-row'):
        binding_path=folder/'bindings-source-manifest.json';binding=json.loads(binding_path.read_bytes());binding_proof=identity(binding_path)
        source=ROOT/binding['output']['staged']['path'];target=project/Path(binding['output']['path']).relative_to('unity')
        if identity(source)!=binding['output']['staged']:raise ValueError('Current award-slot bindings changed')
        shutil.copyfile(source,target);compiled.append(identity(target))
    if kind=='arena-rating':
        source=ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/ArenaOpponentCombatRatingInfo.cs';target=project/source.relative_to(ROOT/'unity')
        shutil.copyfile(source,target);shutil.copyfile(Path(str(source)+'.meta'),Path(str(target)+'.meta'))
        runtime.append(dict(source=identity(source),compiled=identity(target)))
    if kind=='difficulty-tabs':
        for name in ('TipDotDailyDungeonAchievementConditionNode','TipDotDailyDungeonCanUnlockDifficultyConditionNode','TipDotDailyDungeonFreeCountCondtionNode'):
            source=ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI'/(name+'.cs');target=project/source.relative_to(ROOT/'unity')
            shutil.copyfile(source,target);shutil.copyfile(Path(str(source)+'.meta'),Path(str(target)+'.meta'))
            runtime.append(dict(source=identity(source),compiled=identity(target)))
        from official_source import OfficialSource
        source_config=OfficialSource();original_code=source_config.prepared_path/'official-code';reference_directory=project/'Assets/CurrentDungeonTipReference';reference_directory.mkdir(exist_ok=True)
        reference=[]
        names=('TipDotDailyDungeonAchievementConditionNode','TipDotDailyDungeonCanUnlockDifficultyConditionNode','TipDotDailyDungeonFreeCountCondtionNode')
        for name in names:
            source=original_code/'client-source'/(name+'.cs');source_config.verify_code_files([source]);target=reference_directory/(name+'.cs');shutil.copyfile(source,target)
            reference.append(dict(source=identity(source),compiled=identity(target),operation='Unmodified current original client source.'))
        for name in ('DailyDungeonDifficulty','TopRangeType','BattleResultGradeType','MapRegionStatus','FunctionType'):
            source=original_code/'common-source/Common'/(name+'.cs');source_config.verify_code_files([source]);target=reference_directory/(name+'.cs')
            text=source.read_text('utf-8-sig').replace('\r\n','\n')
            if not text.startswith('namespace Common;'):raise ValueError('Review current reference enum namespace')
            target.write_bytes(('namespace Common\n{\n'+text[len('namespace Common;'):]+'\n}\n').encode())
            reference.append(dict(source=identity(source),compiled=identity(target),operation='Block namespace syntax for the installed Unity C# compiler; enum members unchanged.'))
        source=ROOT/'scripts/fixtures/current_dungeon_tip_reference_support.cs';target=reference_directory/'ReferenceSupport.cs';shutil.copyfile(source,target);reference.append(dict(source=identity(source),compiled=identity(target)))
        assembly=reference_directory/'CurrentDungeonTipReference.asmdef';assembly.write_bytes((json.dumps(dict(name='CurrentDungeonTipReference',references=[],noEngineReferences=True,includePlatforms=['Editor'],autoReferenced=False),indent=2)+'\n').encode());compiled.append(identity(assembly))
        differential=project/'Assets/CurrentDungeonTipDifferentialEditor';differential.mkdir(exist_ok=True)
        source=ROOT/'scripts/fixtures/current_dungeon_tip_nodes_validation.cs';target=differential/'CurrentDungeonTipNodesValidation.cs';shutil.copyfile(source,target);reference.append(dict(source=identity(source),compiled=identity(target)))
        assembly=differential/'CurrentDungeonTipDifferentialEditor.asmdef'
        assembly.write_bytes((json.dumps(dict(name='CurrentDungeonTipDifferentialEditor',references=['CurrentDungeonTipReference','Zjcs.Official.ProfessionUI'],includePlatforms=['Editor'],autoReferenced=False),indent=2)+'\n').encode());compiled.append(identity(assembly))
        for assembly in (project/'Assets/Editor').glob('*.asmdef'):
            data=json.loads(assembly.read_bytes());data['references']=sorted((set(data['references'])-{'CurrentDungeonTipReference'})|{'CurrentDungeonTipDifferentialEditor'})
            assembly.write_bytes((json.dumps(data,indent=2)+'\n').encode());compiled.append(identity(assembly))
    fixture=dict(prefabs=[dict(name=r['name'],transforms=r['transforms']) for r in proof['prefabs']]);host_context=None
    if kind=='difficulty-tabs':
        parent_path,=(work/'current-dungeon-native').glob('**/DailyDungeonDialog.json');parent=json.loads(parent_path.read_bytes());docs=parent['documents']
        transforms={int(k):r['RectTransform'] for k,r in docs.items() if 'RectTransform' in r}
        go,=sorted(int(k) for k,r in docs.items() if 'GameObject' in r and r['GameObject']['m_Name']=='DailyDungeonDialogDifficultyTabGroupItem_15 (1)')
        child,=[r for r in transforms.values() if r['m_GameObject']['fileID']==go];group=transforms[child['m_Father']['fileID']];container=transforms[group['m_Father']['fileID']]
        def component(owner,name):
            row,=[r for r in parent['scripts'] if r['type']==name and docs[str(r['nativeFileID'])]['MonoBehaviour']['m_GameObject']['fileID']==owner]
            return docs[str(row['nativeFileID'])]['MonoBehaviour']
        preferred=component(container['m_GameObject']['fileID'],'LayoutElement');layout=component(group['m_GameObject']['fileID'],'HorizontalLayoutGroup');padding=layout['m_Padding'];count=len(group['m_Children'])
        size=[(group['m_AnchorMax'][a]-group['m_AnchorMin'][a])*preferred['m_Preferred'+label]+group['m_SizeDelta'][a] for a,label in [('x','Width'),('y','Height')]]
        width=(size[0]-padding['m_Left']-padding['m_Right']-layout['m_Spacing']*(count-1))/count
        height=size[1]-padding['m_Top']-padding['m_Bottom']
        if not all(layout[k]==1 for k in ('m_ChildControlWidth','m_ChildControlHeight','m_ChildForceExpandWidth','m_ChildForceExpandHeight')) or min(width,height)<=0:raise ValueError('Review the current native difficulty-tab host layout')
        fixture['hosts']=[dict(name='DailyDungeonDialogDifficultyTabGroupItem_15',width=width,height=height)]
        host_context=dict(source=identity(parent_path),container_layout=preferred,group_layout=layout,children=count,child_size=[width,height])
    (work/('dungeon-'+kind+'-fixture.json')).write_text(json.dumps(fixture,indent=2)+'\n',encoding='utf-8')
    editor=ROOT/('scripts/fixtures/current_dungeon_'+slug+'_assets_validation.cs');shutil.copyfile(editor,project/('Assets/Editor/CurrentDungeon'+title+'AssetsValidation.cs'))
    runner=ROOT/('scripts/fixtures/current_dungeon_'+slug+'_validation.cs');target=project/('Assets/CurrentDungeonImageConsumers/CurrentDungeon'+title+'Runner.cs');shutil.copyfile(runner,target)
    wrapper=project/'Assets/Editor/CurrentDungeonWindowFlowValidation.cs'
    text=wrapper.read_text('utf-8-sig').replace('CurrentDungeonWindowFlowValidation','CurrentDungeon'+title+'Validation').replace('CurrentDungeonWindowFlowRunner','CurrentDungeon'+title+'Runner')
    text=text.replace('CurrentDungeonWindowAssetsValidation','CurrentDungeon'+title+'AssetsValidation').replace('dungeon-window-flow','dungeon-'+kind)
    (project/('Assets/Editor/CurrentDungeon'+title+'Validation.cs')).write_text(text,encoding='utf-8')
    (folder/'validation-inputs.json').write_text(json.dumps(dict(source=identity(receipt),generator=identity(Path(__file__).resolve()),editor=identity(editor),runner=identity(runner),
        compiled_runner=identity(target),runtime=runtime,outputs=compiled,aliases=aliases,reference=reference,controller_compatibility=controller_compatibility,native_host_context=host_context,bindings=binding_proof,
        consumers=[identity(ROOT/'unity/Assets/Game/Runtime/Presentation/Home'/name) for name in (('DailyDungeonResultPanelAdapter.cs','HomeHudView.NpcAdventureBattle.cs') if kind=='award-row' else ('DailyDungeonUiBindingModule.cs','DailyDungeonResultItemIconAdapter.cs','DailyDungeonResultPlayerRowAdapter.cs','DailyDungeonResultPanelAdapter.cs','HomeHudView.NpcAdventureBattle.cs','HomeHudView.Dungeons.cs'))] if kind in ('award-row','item-icon','item-award','player-row') else []),indent=2)+'\n',encoding='utf-8')
    print('Prepared current native controls:',len(fixture['prefabs']),'prefabs;',len(compiled),'dependencies.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    parser.add_argument('--kind',choices=('controls','difficulty-tabs','arena-rating','reward-slot','award-row','item-icon','item-award','player-row','claim','result-window'),default='controls');args=parser.parse_args();prepare(args.work.resolve(),args.kind)
