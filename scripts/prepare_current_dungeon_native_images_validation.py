"""Overlay exact current-image pointer changes in the owned isolated Unity project."""
import argparse
from collections import Counter
import json
from pathlib import Path
import shutil
import uuid

from official_apk import ROOT
from prepare_current_battle_hud import identity, work_directory
from prepare_current_dungeon_native_images import POINTER, matching_configuration, SOURCE


def prepare(work):
    work = work_directory(work)
    project = work / 'source/unity'
    if not (work / 'committed-source-snapshot.json').is_file():
        raise ValueError('Use the owned existing isolated snapshot')
    folder = work / 'current-dungeon-native-images'
    source_path = folder / 'source-manifest.json'
    source = json.loads(source_path.read_bytes())
    catalog=json.loads((ROOT/source['image_catalog']['path']).read_bytes())
    current = {row['current_guid']: row['current'] for row in source['mappings'].values()}
    # The earlier selector fixture used the same native metadata at generic
    # paths. Restore this clone to the actual retained production consumers.
    for name in ('NpcAdventureSelectNpcDialog', 'NpcAdventureSelectNpcItem'):
        for suffix in ('', '.meta'):
            (project / ('Assets/Game/Resources/Dungeons/UI/' + name + '.prefab' + suffix)).unlink(missing_ok=True)
    fixture = dict(prefabs=[], retiredPaths=[])
    compiled = []
    for row in source['outputs']:
        path = ROOT / row['staged']['path']
        previous=ROOT/row['path']
        if identity(path) != row['staged'] or (identity(previous) if previous.is_file() else None) != row['previous']:
            raise ValueError('Native image consumer changed independently: ' + row['path'])
        if row.get('entry_image_output'):
            target=project/Path(row['path']).relative_to('unity');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
            compiled.append(identity(target));continue
        original = (ROOT / row['path']).read_bytes()
        if row['path'].endswith('.json'):
            expected,_=matching_configuration(original,catalog)
            if path.read_bytes()!=expected:raise ValueError('Unexpected matching-panel image configuration change')
            target=project/Path(row['path']).relative_to('unity');shutil.copyfile(path,target)
            compiled.append(identity(target));continue
        mapping = source['mappings']
        expected = POINTER.sub(lambda match: match[1] + mapping[match[2].decode()]['current_guid'].encode() + match[3]
            if match[2].decode() in mapping else match[0], original)
        if path.read_bytes() != expected:
            raise ValueError('Native consumer changed beyond the exact current Sprite substitutions')
        target = project / Path(row['path']).relative_to('unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        shutil.copyfile(ROOT / (row['path'] + '.meta'), Path(str(target) + '.meta'))
        counts = Counter(match[2].decode() for match in POINTER.finditer(path.read_bytes()) if match[2].decode() in current)
        baseline = project / 'Assets/CurrentDungeonNativeImagesValidation/Baseline' / (str(len(compiled)) + '.prefab')
        baseline.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / row['path'], baseline)
        if not Path(str(baseline)+'.meta').exists():
            Path(str(baseline)+'.meta').write_text('fileFormatVersion: 2\nguid: '+uuid.uuid4().hex+'\n',encoding='utf-8')
        fixture['prefabs'].append(dict(path=row['path'].removeprefix('unity/'), baseline=baseline.relative_to(project).as_posix(), sprites=[
            dict(guid=guid, path=current[guid]['path'].removeprefix('unity/'), count=count)
            for guid, count in sorted(counts.items())]))
        compiled.append(identity(target))
    for row in source['mappings'].values():
        for key in ('previous', 'metadata'):
            relative = row[key]['path'].removeprefix('unity/')
            target = project / relative
            target.unlink(missing_ok=True)
            fixture['retiredPaths'].append(relative)
    fixture_path = work / 'dungeon-native-images-fixture.json'
    fixture_path.write_text(json.dumps(fixture, indent=2) + '\n', encoding='utf-8')
    validation = project / 'Assets/CurrentDungeonNativeImagesValidation'
    editor = validation / 'Editor'
    editor.mkdir(parents=True, exist_ok=True)
    editor_fixture = ROOT / 'scripts/fixtures/current_dungeon_native_images_validation.cs'
    static_target = editor / 'CurrentDungeonNativeImagesValidation.cs'
    shutil.copyfile(editor_fixture, static_target)
    runtime_fixture = ROOT / 'scripts/fixtures/current_dungeon_probability_flow_validation.cs'
    runtime = runtime_fixture.read_text('utf-8-sig').replace('CurrentDungeonProbabilityFlow', 'CurrentDungeonNativeImagesFlow')
    runtime = runtime.replace('current-dungeon-probability-detail.png', 'current-native-images-dungeon-detail.png')
    anchor = '        Object.Destroy(home.gameObject); yield return null;'
    if runtime.count(anchor) != 1:
        raise ValueError('Review the changed actual Home validation template')
    extra = '''        yield return Resources.UnloadUnusedAssets();System.GC.Collect();
        Invoke(home.Hud, "OpenTravelNotes");
        yield return new WaitForSeconds(1);
        Require(Field<GameObject>(home.Hud,"travelNotesRoot"),"actual retained travel entry");
        yield return new WaitForEndOfFrame();
        var travelPixels=ScreenCapture.CaptureScreenshotAsTexture();
        File.WriteAllBytes(Path.Combine(work,"current-native-images-travel.png"),travelPixels.EncodeToPNG());Object.Destroy(travelPixels);
        Invoke(home.Hud,"CloseDungeonPages");yield return null;
        var show=home.Hud.GetType().GetMethod("ShowNpcAdventureBattleResult",BindingFlags.Instance|BindingFlags.NonPublic);
        var empty=Array.CreateInstance(show.GetParameters()[2].ParameterType.GetGenericArguments()[0],0);
        show.Invoke(home.Hud,new object[]{home.NpcAdventure.FirstNode,true,empty,(Action)(()=>{})});
        yield return new WaitForSeconds(1);
        Require(Field<GameObject>(home.Hud,"npcAdventureResultRoot"),"actual retained NPC result");
        yield return new WaitForEndOfFrame();
        var resultPixels=ScreenCapture.CaptureScreenshotAsTexture();
        File.WriteAllBytes(Path.Combine(work,"current-native-images-npc-result.png"),resultPixels.EncodeToPNG());Object.Destroy(resultPixels);
        Invoke(home.Hud,"CloseNpcAdventureBattleResult");yield return null;
'''
    runtime = runtime.replace(anchor, extra + anchor).replace('CURRENT_DUNGEON_PROBABILITY_FLOW_PASSED', 'CURRENT_DUNGEON_NATIVE_IMAGES_FLOW_PASSED')
    runtime_target = validation / 'CurrentDungeonNativeImagesFlowRunner.cs'
    runtime_target.write_text(runtime, encoding='utf-8')
    assembly_template = project / 'Assets/CurrentDungeonProbabilityValidation/CurrentDungeonProbabilityValidation.asmdef'
    definition = json.loads(assembly_template.read_bytes())
    definition['name'] = 'CurrentDungeonNativeImagesValidation'
    (validation / 'CurrentDungeonNativeImagesValidation.asmdef').write_text(json.dumps(definition, indent=2), encoding='utf-8')
    (editor / 'CurrentDungeonNativeImagesValidation.Editor.asmdef').write_text(json.dumps(dict(
        name='CurrentDungeonNativeImagesValidation.Editor',references=['CurrentDungeonNativeImagesValidation'],includePlatforms=['Editor'])),encoding='utf-8')
    editor_template = project / 'Assets/CurrentDungeonProbabilityValidation/Editor/CurrentDungeonProbabilityFlowValidation.cs'
    text = editor_template.read_text('utf-8-sig').replace('CurrentDungeonProbabilityFlow','CurrentDungeonNativeImagesFlow').replace('dungeon-probability-flow','dungeon-native-images-flow')
    text = text.replace('        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION","1");',
        '        CurrentDungeonNativeImagesValidation.Check();\n        EditorUtility.UnloadUnusedAssetsImmediate();System.GC.Collect();\n        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION","1");')
    flow_editor = editor / 'CurrentDungeonNativeImagesFlowValidation.cs'
    flow_editor.write_text(text, encoding='utf-8')
    for path in (validation, *validation.rglob('*')):
        if path.suffix != '.meta' and not Path(str(path) + '.meta').exists():
            Path(str(path) + '.meta').write_text('fileFormatVersion: 2\nguid: ' + uuid.uuid4().hex + '\n' +
                ('folderAsset: yes\n' if path.is_dir() else ''), encoding='utf-8')
    record = dict(generator=identity(Path(__file__).resolve()),source=identity(source_path),fixture=identity(fixture_path),
        static_fixture=identity(editor_fixture),static_compiled=identity(static_target),runtime_template=identity(runtime_fixture),
        runtime_compiled=identity(runtime_target),editor_template=identity(editor_template),editor=identity(flow_editor),compiled=compiled)
    (folder / 'validation-inputs.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
    print('Prepared exact retained native image pointer import and actual Home rendering checks.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    prepare(parser.parse_args().work.resolve())
