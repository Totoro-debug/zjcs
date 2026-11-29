"""Import the exact current route window in the isolated real route flow."""
import argparse
import json
from pathlib import Path
import re
import shutil

from official_apk import ROOT
from prepare_current_battle_hud import identity, work_directory


def prepare(work):
    work = work_directory(work); folder = work / 'current-dungeon-route'; project = work / 'movement-effects-unity'
    receipt = folder / 'window-source-manifest.json'; proof = json.loads(receipt.read_bytes())
    static = json.loads((folder / 'resources-source-manifest.json').read_bytes())
    shared = {r['guid']:r for r in static['outputs']}
    room = json.loads((ROOT / 'assets/reference/dungeon-ui/current-room-source-manifest.json').read_bytes())
    installed = {}
    for row in room['installed_outputs']:
        if row['path'].endswith('.meta'):
            tokens = re.findall(r'^guid: ([a-f0-9]{32})$',(ROOT / row['path']).read_text(),re.M)
            if tokens: installed[tokens[0]] = row['path'][:-5]
    outputs = {r['path']:r for r in proof['outputs']}; compiled = []; aliases = {}; runtime = []
    for row in proof['outputs']:
        source = ROOT / row['staged']['path']
        if identity(source) != row['staged']: raise ValueError('Current staged window changed')
        if row['path'].endswith('.meta'): continue
        target = project / Path(row['path']).relative_to('unity')
        meta = ROOT / outputs[row['path'] + '.meta']['staged']['path']
        token, = re.findall(r'^guid: ([a-f0-9]{32})$', meta.read_text(), re.M)
        if token in shared:
            original = ROOT / shared[token]['output']['path']
            if source.read_bytes() != original.read_bytes(): raise ValueError('Shared current window dependency differs')
            target = project / 'Assets/CurrentDungeonNativeAssets' / original.relative_to(folder / 'resources-staged')
            if not target.is_file() or target.read_bytes() != source.read_bytes(): raise ValueError('Import shared current dependency first')
            aliases[row['path']] = target.relative_to(project).as_posix()
        elif token in installed:
            original = ROOT / installed[token]
            if source.read_bytes() != original.read_bytes(): raise ValueError('Shared installed room/window dependency differs')
            target = project / original.relative_to(ROOT / 'unity')
            if not target.is_file() or target.read_bytes() != source.read_bytes(): raise ValueError('Import shared installed room dependency first')
            aliases[row['path']] = target.relative_to(project).as_posix()
            duplicate = project / Path(row['path']).relative_to('unity')
            for item in (duplicate,Path(str(duplicate)+'.meta')):
                if item.is_file(): item.unlink()
        else:
            target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(source,target); shutil.copyfile(meta,Path(str(target)+'.meta'))
        compiled.append(identity(target))
    # The serialized presenter must point at the actual compiled isolated consumer.
    consumer = project / 'Assets/CurrentDungeonImageConsumers/OfficialDungeonRoutePresenter.cs'
    source = ROOT / 'unity/Assets/Game/Runtime/Presentation/World/OfficialDungeonRoutePresenter.cs'
    shutil.copyfile(source, consumer); shutil.copyfile(Path(str(source)+'.meta'),Path(str(consumer)+'.meta'))
    runtime.append(dict(source=identity(source),compiled=identity(consumer)))
    npc_source = ROOT / 'unity/Assets/Game/Runtime/Official/ActivityRankUI/NpcAppearance.cs'
    npc_target = project / 'Assets/CurrentDungeonWindowNpcSource/NpcAppearance.cs'
    npc_target.parent.mkdir(exist_ok=True)
    shutil.copyfile(npc_source,npc_target); shutil.copyfile(Path(str(npc_source)+'.meta'),Path(str(npc_target)+'.meta'))
    (npc_target.parent / 'CurrentDungeonWindowNpcSource.asmdef').write_text(json.dumps(dict(name='CurrentDungeonWindowNpcSource',
        references=['Unity.ugui','Zjcs.Official.ProfessionUI','Zjcs.Official.PartnerDetailUI'])),encoding='utf-8')
    runtime.append(dict(source=identity(npc_source),compiled=identity(npc_target)))
    safe_source = ROOT / 'unity/Assets/Game/Runtime/Official/WorldUI/WorldSafeArea.cs'
    safe_target = project / safe_source.relative_to(ROOT / 'unity');shutil.copyfile(safe_source,safe_target)
    runtime.append(dict(source=identity(safe_source),compiled=identity(safe_target)))
    for name in ('WorldGameCharacterHpUI.cs','WorldGameCharacterHpUI.cs.meta'):
        source = ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI' / name
        target = project / source.relative_to(ROOT / 'unity'); shutil.copyfile(source,target)
        runtime.append(dict(source=identity(source),compiled=identity(target)))
        obsolete = project / 'Assets/Game/Runtime/Official/WorldUI' / name
        if obsolete.is_file(): obsolete.unlink()
    binder_source = ROOT / 'unity/Assets/Game/Runtime/Presentation/World/OfficialDungeonUiBindingRuntime.cs'
    text = binder_source.read_text('utf-8-sig')
    before = '(prefabName == "DailyDungeonGradeItem" || prefabName == "DailyDungeonBigMapRoomItem")'
    if text.count(before) != 1: raise ValueError('Review current route source guard')
    text = text.replace(before,'(prefabName == "DailyDungeonGradeItem" || prefabName == "DailyDungeonBigMapRoomItem" || prefabName == "DailyDungeonBigMapDialog")')
    staged = folder / 'window-binder.cs'; staged.write_text(text,encoding='utf-8')
    target = project / 'Assets/CurrentDungeonImageConsumers/OfficialDungeonUiBindingRuntime.cs'; shutil.copyfile(staged,target)
    runtime.append(dict(source=identity(staged),compiled=identity(target)))
    bindings_path = ROOT / 'unity/Assets/StreamingAssets/Dungeons/UI/official-bindings.json'
    document = json.loads(bindings_path.read_bytes()); current = json.loads((folder / 'bindings.json').read_bytes())
    window, = [r for r in current['prefabs'] if r['name'] == 'DailyDungeonBigMapDialog']
    index, = [i for i,r in enumerate(document['prefabs']) if r['name'] == window['name']]
    document['prefabs'][index] = window
    staged_bindings = folder / 'window-bindings.json'; staged_bindings.write_text(json.dumps(document,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8')
    shutil.copyfile(staged_bindings,project / bindings_path.relative_to(ROOT / 'unity'))
    for suffix in ('','.meta'):
        retired = project / ('Assets/Game/Resources/Dungeons/UI/884_156692/DailyDungeonBigMapDialog.prefab'+suffix)
        if retired.is_file(): retired.unlink()
    editor = ROOT / 'scripts/fixtures/current_dungeon_window_assets_validation.cs'
    shutil.copyfile(editor,project / 'Assets/Editor/CurrentDungeonWindowAssetsValidation.cs')
    original = json.loads((ROOT / proof['source']['path']).read_bytes())
    fixture = dict(transforms=sum(next(iter(doc)) in ('Transform','RectTransform') for doc in original['documents'].values()),
        dependencies=[dict(path=aliases.get(row['path'],Path(row['path']).relative_to('unity').as_posix()),
            guid=re.findall(r'^guid: ([a-f0-9]{32})$',(ROOT / outputs[row['path']+'.meta']['staged']['path']).read_text(),re.M)[0])
            for row in proof['outputs'] if not row['path'].endswith('.meta')])
    (work / 'dungeon-window-assets-fixture.json').write_text(json.dumps(fixture,indent=2),encoding='utf-8')
    runner = ROOT / 'scripts/fixtures/current_dungeon_runtime_flow_validation.cs'
    text = runner.read_text('utf-8-sig').replace('CurrentDungeonRuntimeFlowRunner','CurrentDungeonWindowFlowRunner')
    text = text.replace('    public Action<string> Completed;',
        '    public Action<string> Completed;\n    int errors;\n'
        '    void OnEnable() => Application.logMessageReceived+=Observe;\n'
        '    void OnDisable() => Application.logMessageReceived-=Observe;\n'
        '    void Observe(string message,string stack,LogType type) { if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert) errors++; }')
    text = text.replace('        Completed?.Invoke(null);','        Completed?.Invoke(errors==0?null:"Runtime errors: "+errors);')
    text = text.replace('Dungeons/UI/884_156692/DailyDungeonBigMapDialog','Dungeons/UI/DailyDungeonBigMapDialog')
    anchor = '        root.transform.SetParent(canvas.transform,false);root.SetActive(true);'
    text = text.replace(anchor,anchor+'\n        root.GetComponent<Zjcs.Official.WorldUI.WorldPopupWindow>().Show();')
    text = text.replace('        yield return null;yield return null;\n        Canvas.ForceUpdateCanvases();',
        '        yield return new WaitForSeconds(.6f);\n        Canvas.ForceUpdateCanvases();',1)
    # Suppress actual sound output through the original scoped event host.
    text = text.replace('        bool clicked=false,closed=false;',
        '        foreach(var sound in root.GetComponentsInChildren<Zjcs.Official.ProfessionUI.ButtonSound>(true))\n'
        '            sound.ClickEvent.InstanceHost=new MutedSoundHost();\n'
        '        bool clicked=false,closed=false;')
    text = text.replace('    static void Require(',
        '    sealed class MutedSoundHost : Zjcs.Official.ProfessionUI.IProfessionSoundHost { public uint PostEvent(uint id,GameObject emitter) => 0; }\n'
        '    static void Require(')
    health_fixture = ROOT / 'scripts/fixtures/current_dungeon_health_validation.cs'
    text = text.replace('        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");',
        '        CheckHealthLifecycle();\n        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");')
    text = text.replace('    static void Capture(',health_fixture.read_text('utf-8-sig')+'\n    static void Capture(')
    text = text.replace('current-dungeon-route-select.png','current-dungeon-window-select.png').replace('current-dungeon-route-selected.png','current-dungeon-window-selected.png')
    anchor = '        Debug.Log("Actual available room viewport: "'
    text = text.replace(anchor,
        '        var minimum=camera.WorldToViewportPoint(corners[0]);var maximum=camera.WorldToViewportPoint(corners[2]);\n'
        '        Require(minimum.x>=0&&minimum.y>=0&&maximum.x<=1&&maximum.y<=1,"available native room stays inside the rendered viewport");\n'
        '        var safe=root.GetComponentInChildren<Zjcs.Official.WorldUI.WorldSafeArea>();\n'
        '        Require(safe&&Mathf.Approximately(((RectTransform)safe.transform).rect.width,1080)&&Mathf.Approximately(((RectTransform)safe.transform).rect.height,1920),"original per-axis root-canvas safe-area conversion");\n' + anchor)
    target = project / 'Assets/CurrentDungeonImageConsumers/CurrentDungeonWindowFlowRunner.cs'; target.write_text(text,encoding='utf-8')
    wrapper = project / 'Assets/Editor/CurrentDungeonRuntimeFlowValidation.cs'
    text = wrapper.read_text('utf-8-sig').replace('CurrentDungeonRuntimeFlowValidation','CurrentDungeonWindowFlowValidation')
    text = text.replace('CurrentDungeonRuntimeFlowRunner','CurrentDungeonWindowFlowRunner').replace('dungeon-runtime-flow','dungeon-window-flow')
    text = text.replace('        EditorSceneManager.NewScene(', '        CurrentDungeonWindowAssetsValidation.Check();\n        EditorSceneManager.NewScene(')
    (project / 'Assets/Editor/CurrentDungeonWindowFlowValidation.cs').write_text(text,encoding='utf-8')
    (folder / 'window-validation-inputs.json').write_text(json.dumps(dict(source=identity(receipt),generator=identity(Path(__file__).resolve()),
        editor=identity(editor),runner=identity(runner),compiled_runner=identity(target),runtime=runtime,outputs=compiled,aliases=aliases,
        staged_bindings=identity(staged_bindings),health_fixture=identity(health_fixture)),indent=2)+'\n',encoding='utf-8')
    print('Prepared current window validation:',len(compiled),'native assets;',len(aliases),'shared dependencies.',flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--work',required=True,type=Path)
    prepare(parser.parse_args().work.resolve())
