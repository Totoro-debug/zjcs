"""Prepare current native effect import, scheduler/audio and GPU rendering checks."""
import argparse
import json
from pathlib import Path
import re
import shutil
from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory


def copy_current(source,target):
    source=Path(source);target=Path(target)
    if target.is_file()and source.read_bytes()==target.read_bytes():return
    target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)


def prepare(work):
    work=work_directory(work);folder=work/'current-dungeon-effects';project=work/'movement-effects-unity'
    (work/'dungeon-effects-result.json').write_text(json.dumps(dict(passed=False,pending=True))+'\n',encoding='utf-8')
    proof_path=folder/'source-manifest.json';proof=json.loads(proof_path.read_bytes());rows={r['path']:r for r in proof['outputs']}
    canonical={};isolated={};aliases={};compiled=[]
    for name in ('room-validation-inputs.json','window-validation-inputs.json'):
        isolated.update(json.loads((work/'current-dungeon-route'/name).read_bytes()).get('aliases',{}))
    for path in (ROOT/'assets/reference/dungeon-ui').glob('current-*-source-manifest.json'):
        data=json.loads(path.read_bytes())
        for row in data.get('installed_outputs',[]):
            if row['path'].endswith('.meta')and(ROOT/row['path'][:-5]).is_file():
                match=re.search(r'^guid: ([a-f0-9]{32})$',(ROOT/row['path']).read_text(),re.M)
                if match:canonical[match[1]]=row['path'][:-5]
    for row in proof['outputs']:
        if row['path'].endswith('.meta'):continue
        source=ROOT/row['staged']['path'];meta=ROOT/rows[row['path']+'.meta']['staged']['path']
        if identity(source)!=row['staged']:raise ValueError('Current staged effect changed')
        token,=re.findall(r'^guid: ([a-f0-9]{32})$',meta.read_text(),re.M)
        if token in canonical and canonical[token]!=row['path']:
            original=ROOT/canonical[token]
            if original.read_bytes()!=source.read_bytes():raise ValueError('Shared current effect dependency differs: '+row['path'])
            target=project/isolated.get(canonical[token],original.relative_to(ROOT/'unity').as_posix())
            if not target.is_file()or target.read_bytes()!=source.read_bytes():raise ValueError('Import exact current shared effect dependency first: '+str(target))
            aliases[row['path']]=target.relative_to(project).as_posix()
        else:
            target=project/Path(row['path']).relative_to('unity');target.parent.mkdir(parents=True,exist_ok=True);copy_current(source,target);copy_current(meta,Path(str(target)+'.meta'))
        compiled.append(identity(target))
    runtime=[]
    for relative in ('Official/StoryPlayables','Official/StoryAttachment','Official/StorySounds','Official/StoryFollowBone','Official/StoryPlayableManager','Offline/BattleNativePlayables','Presentation/Opening/OfficialCoffeeUIParticle'):
        directory=ROOT/'unity/Assets/Game/Runtime'/relative
        for source in directory.rglob('*'):
            if not source.is_file():continue
            target=project/source.relative_to(ROOT/'unity');target.parent.mkdir(parents=True,exist_ok=True);copy_current(source,target)
            runtime.append(dict(source=identity(source),compiled=identity(target)))
    source=ROOT/'unity/Assets/Game/Runtime/Presentation/Home/DailyDungeonEffectsCatalog.cs'
    target=project/'Assets/CurrentDungeonImageConsumers/DailyDungeonEffectsCatalog.cs'
    copy_current(source,target);copy_current(Path(str(source)+'.meta'),Path(str(target)+'.meta'))
    runtime.append(dict(source=identity(source),compiled=identity(target)))
    dependencies=['Zjcs.Official.StoryPlayables','Zjcs.Official.StorySounds','Zjcs.Official.StoryAttachment','Zjcs.Official.StoryFollowBone','Zjcs.Official.StoryPlayableManager','Zjcs.Offline.BattleNativePlayables','Zjcs.Offline.ProfessionUI']
    for assembly in list((project/'Assets/CurrentDungeonImageConsumers').glob('*.asmdef'))+list((project/'Assets/Editor').glob('*.asmdef')):
        data=json.loads(assembly.read_bytes());data['references']=sorted(set(data['references'])|set(dependencies));assembly.write_bytes((json.dumps(data,indent=2)+'\n').encode());compiled.append(identity(assembly))
    window_path=work/'current-dungeon-result-window-native/GameEndPanelDailyDungeon.json';window=json.loads(window_path.read_bytes())
    canvas,=[value['Canvas']for value in window['documents'].values()if'Canvas'in value]
    fixture=dict(manifest=proof['manifest'],prefabs=[],audio=[],canvas_channels=canvas['m_AdditionalShaderChannelsFlag'])
    for row in proof['prefabs']:
        data=json.loads((folder/'native'/(row['name']+'.json')).read_bytes())
        fixture['prefabs'].append(dict(name=row['name'],resource=row['resource'],documents=row['selection']['mapped_objects'],
            transforms=sum('Transform'in value or'RectTransform'in value for value in data['documents'].values()),fields=row['fields'],
            particles=sum('ParticleSystem'in value for value in data['documents'].values()),
            sounds=[data['documents'][str(item['nativeFileID'])]['MonoBehaviour']['SoundEvent']['WwiseObjectReference']for item in data['scripts']if item['type']=='MyPlayableSound']))
    for row in proof['audio'].values():
        wav='unity/Assets/Official/Dungeons/Effects/'+row['output']
        fixture['audio'].append(dict(event_id=row['event']['id'],name=row['event']['objectName'],pcm=row['pcm'],wav=rows[wav]['staged']['path']))
    fixture_path=work/'dungeon-effects-fixture.json';fixture_path.write_text(json.dumps(fixture,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    editor=ROOT/'scripts/fixtures/current_dungeon_effects_assets_validation.cs';runner=ROOT/'scripts/fixtures/current_dungeon_effects_validation.cs'
    copy_current(editor,project/'Assets/Editor/CurrentDungeonEffectsAssetsValidation.cs');target=project/'Assets/CurrentDungeonImageConsumers/CurrentDungeonEffectsRunner.cs';copy_current(runner,target)
    wrapper=project/'Assets/Editor/CurrentDungeonWindowFlowValidation.cs';text=wrapper.read_text('utf-8-sig').replace('CurrentDungeonWindowFlowValidation','CurrentDungeonEffectsValidation').replace('CurrentDungeonWindowFlowRunner','CurrentDungeonEffectsRunner')
    text=text.replace('CurrentDungeonWindowAssetsValidation','CurrentDungeonEffectsAssetsValidation').replace('dungeon-window-flow','dungeon-effects')
    wrapper_path=project/'Assets/Editor/CurrentDungeonEffectsValidation.cs';wrapper_path.write_text(text,encoding='utf-8')
    (folder/'validation-inputs.json').write_text(json.dumps(dict(source=identity(proof_path),generator=identity(Path(__file__).resolve()),editor=identity(editor),runner=identity(runner),compiled_runner=identity(target),
        wrapper=identity(wrapper_path),fixture=identity(fixture_path),runtime=runtime,outputs=compiled,aliases=aliases,
        native_canvas_context=dict(source=identity(window_path),additional_shader_channels=fixture['canvas_channels']),
        consumers=[identity(ROOT/'unity/Assets/Game/Runtime/Presentation/Home'/name)for name in ('DailyDungeonResultPlayerRowAdapter.cs','DailyDungeonEffectsCatalog.cs')]),indent=2)+'\n',encoding='utf-8')
    print('Prepared current settlement effects:',len(fixture['prefabs']),'prefabs;',len(fixture['audio']),'audio events;',len(compiled),'assets.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);prepare(parser.parse_args().work.resolve())
