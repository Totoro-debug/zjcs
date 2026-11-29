"""Import the current room graph and exercise the actual saved route flow."""
import argparse
import json
from pathlib import Path
import re
import shutil

from official_apk import ROOT
from prepare_current_battle_hud import identity, work_directory


def prepare(work):
    work = work_directory(work); folder = work / 'current-dungeon-route'; project = work / 'movement-effects-unity'
    receipt = folder / 'room-source-manifest.json'; proof = json.loads(receipt.read_bytes())
    static = json.loads((folder / 'resources-source-manifest.json').read_bytes())
    shared = {r['guid']: r for r in static['outputs']}
    outputs = {r['path']: r for r in proof['outputs']}; aliases = {}; compiled = []; compiled_runtime = []
    for row in proof['outputs']:
        source = ROOT / row['staged']['path']
        if identity(source) != row['staged']:
            raise ValueError('Current staged room changed')
        if row['path'].endswith('.meta'):
            continue
        target = project / Path(row['path']).relative_to('unity')
        meta_row = outputs.get(row['path'] + '.meta')
        if meta_row:
            meta = ROOT / meta_row['staged']['path']; token, = re.findall(r'^guid: ([a-f0-9]{32})$', meta.read_text(), re.M)
            if token in shared:
                original = ROOT / shared[token]['output']['path']
                if source.read_bytes() != original.read_bytes():
                    raise ValueError('A shared current room GUID has different bytes')
                target = project / 'Assets/CurrentDungeonNativeAssets' / original.relative_to(folder / 'resources-staged')
                if not target.is_file() or target.read_bytes() != source.read_bytes():
                    raise ValueError('Validate the shared current native dependency first')
                aliases[row['path']] = target.relative_to(project).as_posix()
            else:
                target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(source, target); shutil.copyfile(meta, Path(str(target)+'.meta'))
        else:
            target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(source, target)
            if row['path'].startswith('unity/Assets/Game/Runtime/Presentation/World/'):
                consumer = project / 'Assets/CurrentDungeonImageConsumers' / source.name
                if not consumer.is_file():
                    raise ValueError('Locate the actual isolated world consumer first')
                shutil.copyfile(source, consumer)
                compiled_runtime.append(dict(source=identity(source), compiled=identity(consumer)))
        compiled.append(identity(target))
    dependencies = []
    for suffix in ('', '.meta'):
        retired = project / ('Assets/Game/Resources/Dungeons/UI/884_156692/DailyDungeonBigMapRoomItem.prefab' + suffix)
        if retired.resolve().is_relative_to(project.resolve()) and retired.is_file():
            retired.unlink()
    for record in proof['dependencies'].values():
        path = 'unity/Assets/Official/Dungeons/Room/' + record['output']
        dependencies.append(dict(path=aliases.get(path, str(Path(path).relative_to('unity')).replace('\\','/')),
            kind=record['type'], guid=record['guid']))
    original = json.loads((ROOT / proof['source']['path']).read_bytes())
    fixture = dict(dependencies=dependencies, transforms=sum(next(iter(doc)) in ('Transform','RectTransform') for doc in original['documents'].values()),
        raw_images=len(proof['native_serialization_headers']))
    (work / 'dungeon-room-assets-fixture.json').write_text(json.dumps(fixture, indent=2), encoding='utf-8')
    editor_source = ROOT / 'scripts/fixtures/current_dungeon_room_assets_validation.cs'
    shutil.copyfile(editor_source, project / 'Assets/Editor/CurrentDungeonRoomAssetsValidation.cs')
    runner = ROOT / 'scripts/fixtures/current_dungeon_runtime_flow_validation.cs'
    text = runner.read_text('utf-8-sig').replace('CurrentDungeonRuntimeFlowRunner','CurrentDungeonRoomFlowRunner')
    text = text.replace('        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");',
        '        Require(Resources.Load<GameObject>("Dungeons/UI/884_156692/DailyDungeonBigMapRoomItem")==null,"superseded room resource is unavailable");\n'
        '        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");')
    anchor = '        var target=root.GetComponentsInChildren<Button>(true)'
    if text.count(anchor) != 1:
        raise ValueError('Review actual room flow checks')
    text = text.replace(anchor, '        var nativeRooms=root.GetComponentsInChildren<Zjcs.Official.WorldUI.WorldDailyDungeonRoomItem>(true);\n'
        '        Require(nativeRooms.Length>0,"actual native room instances");\n'
        '        foreach(var view in nativeRooms) { Require(view.SelectContentObj,"native valid-and-choosing content binding");\n'
        '            Require(view.SelectContentObj.activeSelf==!view.IsEmptyRoom,"original valid-and-choosing state");\n'
        '            Require(view.RoomRoadDatas.Length==3&&view.RoomRoadDatas.All(road=>road.Object&&road.Image&&road.Animation),"native room road serialization"); }\n' + anchor)
    preview_source = ROOT / 'scripts/fixtures/current_dungeon_room_preview.cs'
    anchor = '        root.SetActive(false);Object.Destroy(root);'
    if text.count(anchor) != 1:
        raise ValueError('Review actual native room render check')
    text = text.replace(anchor, '        var selectedView=root.GetComponentsInChildren<Zjcs.Official.WorldUI.WorldDailyDungeonRoomItem>(true).First(view=>view.gameObject.name=="Room_"+selected);\n'
        '        root.SetActive(false);RenderRoomPreview(selectedView.gameObject,camera,texture,work);Object.Destroy(root);')
    anchor = '    static void Capture(Camera camera,RenderTexture target,string work,string name)'
    text = text.replace(anchor, preview_source.read_text('utf-8-sig') + '\n' + anchor)
    compiled_runner = project / 'Assets/CurrentDungeonImageConsumers/CurrentDungeonRoomFlowRunner.cs'
    compiled_runner.write_text(text, encoding='utf-8')
    wrapper = project / 'Assets/Editor/CurrentDungeonRuntimeFlowValidation.cs'
    text = wrapper.read_text('utf-8-sig').replace('CurrentDungeonRuntimeFlowValidation','CurrentDungeonRoomFlowValidation')
    text = text.replace('CurrentDungeonRuntimeFlowRunner','CurrentDungeonRoomFlowRunner').replace('dungeon-runtime-flow','dungeon-room-flow')
    anchor = '        EditorSceneManager.NewScene('
    if text.count(anchor) != 1:
        raise ValueError('Review current room import check entry')
    text = text.replace(anchor, '        CurrentDungeonRoomAssetsValidation.Check();\n' + anchor)
    (project / 'Assets/Editor/CurrentDungeonRoomFlowValidation.cs').write_text(text, encoding='utf-8')
    (folder / 'room-validation-inputs.json').write_text(json.dumps(dict(source=identity(receipt), generator=identity(Path(__file__).resolve()),
        runner=identity(runner), editor=identity(editor_source), preview=identity(preview_source), compiled_runner=identity(compiled_runner),
        aliases=aliases, outputs=compiled, compiled_runtime=compiled_runtime), indent=2)+'\n', encoding='utf-8')
    print('Prepared current native room validation:',len(dependencies),'dependencies;',len(aliases),'identical shared resources reused.',flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--work', required=True, type=Path)
    prepare(parser.parse_args().work.resolve())
