"""Stage the production native UI importer in an owned island validation project."""
import argparse
import json
import shutil
from pathlib import Path

from official_apk import ROOT


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    project = work / 'world-unity'
    if not (project / 'Assets/Resources/StoryCameraValidation/island-stories.json').is_file():
        raise ValueError('Stage the isolated opening island entry first')
    source = ROOT / 'unity/Assets/Official/World/Map/10/UI'
    destination = project / source.relative_to(ROOT / 'unity')
    shutil.copytree(source, destination, dirs_exist_ok=True)
    for relative in ('Assets/Game/Shaders/OfficialUIColorShift.shader', 'Assets/Game/Shaders/OfficialUIMasked.shader',
                     'Assets/Game/Runtime/Presentation/World/Shaders/EffectAdditive.shader'):
        shader, target_shader = ROOT / 'unity' / relative, project / relative
        target_shader.parent.mkdir(parents=True, exist_ok=True)
        for suffix in ('', '.meta'):
            shutil.copy2(str(shader) + suffix, str(target_shader) + suffix)
    folder = project / 'Assets/Editor/Map10NativeUiImport'
    folder.mkdir(exist_ok=True)
    for path in (ROOT / 'unity/Assets/Game/Editor').glob('OfficialMap11UiTools*.cs'):
        shutil.copy2(path, folder / path.name)
    references = [json.loads(path.read_bytes())['name'] for path in (project / 'Assets/Game/Runtime').rglob('*.asmdef')
                  if 'Editor' not in path.parts]
    references.extend(('Unity.ugui', 'Unity.TextMeshPro', 'Unity.Newtonsoft.Json'))
    (folder / 'Map10NativeUiImport.asmdef').write_text(json.dumps(dict(name='Zjcs.Validation.Map10NativeUiImport',
        includePlatforms=['Editor'], references=sorted(set(references)))), encoding='utf8')
    # ImportAndValidate targets Map11 only; the building preview branch targets
    # Map12 only. Keep both unavailable in this island-only editor boundary.
    (folder / 'OtherMapEditorBoundary.cs').write_text('''using System;
using UnityEngine;
namespace Zjcs.Editor {
 public static class OfficialMap11Tools { public static void ImportAndValidate() { throw new InvalidOperationException("Not an island editor entry."); } }
 public static class OfficialMap12BuildingPreviewTools { public static void Bind(Func<string,Transform> find) { throw new InvalidOperationException("Not an island preview."); } }
}
''', encoding='utf8')
    (folder / 'CurrentMap10NativeUiImport.cs').write_text('''using System;
using UnityEditor;
using UnityEngine;
public static class CurrentMap10NativeUiImport {
 public static void Run() { try {
  Zjcs.Editor.OfficialMap11UiTools.ImportMap10();
  Debug.Log("MAP10_NATIVE_UI_IMPORT_PASSED");
  EditorApplication.Exit(0);
 } catch(Exception error) { Debug.LogException(error); EditorApplication.Exit(1); } }
}
''', encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
