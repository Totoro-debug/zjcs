"""Validate the staged current grade through the actual saved route UI flow."""
import argparse
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from prepare_current_battle_hud import identity, work_directory


def prepare(work):
    work = work_directory(work); folder = work / 'current-dungeon-route'
    project = work / 'movement-effects-unity'
    receipt = folder / 'grade-source-manifest.json'; proof = json.loads(receipt.read_bytes())
    compiled_runtime = []
    for row in proof['outputs']:
        source = ROOT / row['staged']['path']
        if identity(source) != row['staged']:
            raise ValueError('Current grade staged payload changed')
        target = project / Path(row['path']).relative_to('unity')
        target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(source, target)
        if row['path'].startswith('unity/Assets/Game/Runtime/Presentation/World/'):
            compiled = project / 'Assets/CurrentDungeonImageConsumers' / source.name
            if not compiled.is_file():
                raise ValueError('Locate the actual isolated world consumer first')
            shutil.copyfile(source, compiled)
            compiled_runtime.append(dict(source=identity(source), compiled=identity(compiled)))
    for row in proof['retire']:
        retired = project / Path(row['path']).relative_to('unity')
        if retired.resolve().is_relative_to(project.resolve()) and retired.is_file():
            retired.unlink()
    source = ROOT / 'scripts/fixtures/current_dungeon_runtime_flow_validation.cs'
    text = source.read_text('utf-8-sig').replace('CurrentDungeonRuntimeFlowRunner', 'CurrentDungeonGradeFlowRunner')
    anchor = '        var target=root.GetComponentsInChildren<Button>(true)'
    if text.count(anchor) != 1:
        raise ValueError('Review actual route grade checks')
    text = text.replace(anchor, '        var gradeViews=root.GetComponentsInChildren<Zjcs.Official.WorldUI.WorldDailyDungeonGradeItem>(true);\n'
        '        Require(gradeViews.Length>0,"actual route creates native grade widgets");\n'
        '        foreach(var view in gradeViews) { Require(view.GetComponents<Zjcs.Official.WorldUI.WorldDailyDungeonGradeItem>().Length==1,"reuse native grade component");\n'
        '            Require(view.Image&&view.Image.sprite&&view.FillImage&&view.FillImage.sprite&&view.GradeText&&!string.IsNullOrEmpty(view.GradeText.Text),"actual native grade references and title"); }\n' + anchor)
    anchor = '        root.SetActive(false);Object.Destroy(root);'
    if text.count(anchor) != 1:
        raise ValueError('Review grade render setup')
    text = text.replace(anchor, '        root.SetActive(false);RenderGradePreview(canvas.transform,camera,texture,work);Object.Destroy(root);')
    extra = ROOT / 'scripts/fixtures/current_dungeon_grade_preview.cs'
    snippet = extra.read_text('utf-8-sig')
    anchor = '    static void Capture(Camera camera,RenderTexture target,string work,string name)'
    if text.count(anchor) != 1:
        raise ValueError('Review actual flow screenshot helper')
    text = text.replace(anchor, snippet + '\n' + anchor)
    consumer = project / 'Assets/CurrentDungeonImageConsumers/CurrentDungeonGradeFlowRunner.cs'
    consumer.write_text(text, encoding='utf-8')
    wrapper = project / 'Assets/Editor/CurrentDungeonRuntimeFlowValidation.cs'
    editor = wrapper.read_text('utf-8-sig').replace('CurrentDungeonRuntimeFlowValidation','CurrentDungeonGradeFlowValidation')
    editor = editor.replace('CurrentDungeonRuntimeFlowRunner','CurrentDungeonGradeFlowRunner').replace('dungeon-runtime-flow','dungeon-grade-flow')
    (project / 'Assets/Editor/CurrentDungeonGradeFlowValidation.cs').write_text(editor, encoding='utf-8')
    (folder / 'grade-validation-inputs.json').write_text(json.dumps(dict(source=identity(receipt),
        generator=identity(Path(__file__).resolve()), runner=identity(source), preview=identity(extra),
        compiled_runner=identity(consumer), compiled_runtime=compiled_runtime), indent=2)+'\n', encoding='utf-8')
    print('Prepared current native grade and actual route flow validation.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--work', required=True, type=Path)
    prepare(parser.parse_args().work.resolve())
