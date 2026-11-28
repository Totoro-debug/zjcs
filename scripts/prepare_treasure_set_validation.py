"""Run the original native treasure set against an isolated durable player without loading the city."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import ROOT
from prepare_pet_score_chest_preview import original_method
from validation_workspace import require_temporary_unity_project


def prepare(project, work):
    project = require_temporary_unity_project(project)
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    base = ROOT / 'scripts/fixtures/treasure_icons_native_validation.cs'
    helper = ROOT / 'scripts/fixtures/treasure_set_native_validation.cs'
    window = ROOT / 'scripts/fixtures/treasure_promote_native_validation.cs'
    text = base.read_text('utf8')
    text = text.replace('public static class TreasureIconsNativeValidation', 'public static partial class TreasurePanelRowsNativeValidation')
    text = text.replace('TreasureIconsNativeValidation', 'TreasurePanelRowsNativeValidation')
    text = text.replace('ZJCS_TREASURE_ICONS_', 'ZJCS_TREASURE_PROMOTE_').replace('TREASURE_ICONS_NATIVE_PASSED', 'TREASURE_PANEL_SET_NATIVE_PASSED')
    text = text.replace('ValidationGameView.Portrait();', '''PlayerSettings.runInBackground=true;DockGameViewWithoutFocus();
        typeof(Zjcs.Editor.Home.HomeAcceptanceLauncher).GetMethod("ConfigurePortraitGameView",BindingFlags.Static|BindingFlags.NonPublic).Invoke(null,new object[]{675,1463});''')
    text = text.replace('var steps = Steps();', 'var stack=new Stack<IEnumerator>();stack.Push(Steps());')
    text = text.replace('while (true)', 'while (stack.Count>0)', 1)
    text = text.replace('try { next = steps.MoveNext(); }', 'var steps=stack.Peek();try { next = steps.MoveNext(); }')
    text = text.replace('if (!next) break;\n                yield return steps.Current;',
        'if(!next){stack.Pop();continue;}if(steps.Current is IEnumerator nested)stack.Push(nested);else yield return steps.Current;')
    text = text.replace('EditorApplication.update += () =>\n        {', 'EditorApplication.update += () =>\n        {\n            if(SessionState.GetBool(Active,false))EditorApplication.QueuePlayerLoopUpdate();')
    for signature in ('private sealed class ItemInfo:', 'private sealed class Context:', 'private static IEnumerator Steps()'):
        body = original_method(text, signature)
        text = text.replace(body, '')
    dock = original_method(window.read_text('utf8'), 'private static void DockGameViewWithoutFocus()')
    text = 'using System.Reflection;\n' + text
    text = text[:text.rfind('}')] + dock + '\n}\n'
    fixture = project / 'Assets/Editor/TreasurePromoteNativeValidation'
    (fixture / 'TreasurePromoteNativeValidation.cs').write_text(text, 'utf8', newline='\n')
    (fixture / 'TreasurePanelRowsChecks.cs').write_bytes(helper.read_bytes())
    assembly = fixture / 'TreasurePromoteNativeValidation.asmdef'
    definition = json.loads(assembly.read_bytes())
    definition['references'] = list(dict.fromkeys(definition['references'] + ['Zjcs.Official.TreasurePanelUI', 'Zjcs.Official.ItemFilterListUI']))
    assembly.write_text(json.dumps(definition, indent=2) + '\n', 'utf8', newline='\n')
    receipt = json.loads((ROOT / 'assets/reference/treasure-panel-native-source-manifest.json').read_bytes())
    (work / 'set-native.json').write_text(json.dumps(dict(audio=receipt['audio'])), 'utf8')
    (work / 'set-fixture-inputs.json').write_text(json.dumps({path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (Path(__file__), base, helper, window, assembly, fixture / 'TreasurePromoteNativeValidation.cs', fixture / 'TreasurePanelRowsChecks.cs')}, indent=2), 'utf8')
    print('Prepared actual native treasure set with isolated durable role:', work, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    prepare(args.project, args.work)
