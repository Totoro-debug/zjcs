"""Run the original native treasure set against an isolated durable player without loading the city."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import ROOT
from prepare_pet_score_chest_preview import original_method
from validation_workspace import require_temporary_unity_project


def prepare(project, work, element=False):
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
    helper_text=helper.read_text('utf8')
    extra=[]
    if element:
        from treasure_element_list_oracle import oracle
        from npc_travel_language import language
        from official_source import OfficialSource
        selected=OfficialSource()
        element_helper=ROOT/'scripts/fixtures/treasure_element_list_validation.cs'
        helper_text=helper_text.replace('Debug.Log("TREASURE_PANEL_SET_IMPORT_PASSED");',
            'CheckOriginalElementComparers();Debug.Log("TREASURE_PANEL_ELEMENT_IMPORT_PASSED");')
        helper_text=helper_text.replace('commonBindings.Dispose();pieces.Dispose();',
            'yield return CheckElementList(profile,rules,tips,slots,icons,config,canvas,stage,attachments,pieces,commonBindings,hud,sound,services,itemContext,save);\n        commonBindings.Dispose();pieces.Dispose();')
        text=text.replace('TREASURE_PANEL_SET_NATIVE_PASSED','TREASURE_PANEL_ELEMENT_NATIVE_PASSED')
        (fixture/'TreasureElementListChecks.cs').write_bytes(element_helper.read_bytes())
        (fixture/'TreasureElementListReference.cs').write_text(oracle(),'utf8',newline='\n')
        from prepare_pet_item_detail_native import enum_names
        code=selected.prepared_path/'official-code/common-source/Common'
        keys={'treasure_common_unactivate','ui_ItemIcon_not_got','ui_ItemIcon_centerHint_canMerge'}
        for enum in ('Quality','PropType'):
            for name in enum_names(code/(enum+'.cs')).values():
                keys.update((enum+'.'+name,enum+'.'+name+'_For_Treasure'))
        texts,proof=language(keys,selected)
        rows=json.loads((ROOT/'unity/Assets/Game/Resources/Treasure/treasure-detail.json').read_bytes())['Texts']
        combined={row['Key']:row['Value'] for row in rows};combined.update(texts)
        (work/'element-language.json').write_text(json.dumps(combined,ensure_ascii=False),'utf8')
        (work/'element-language-source.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),'utf8')
        extra=[element_helper,ROOT/'scripts/treasure_element_list_oracle.py',fixture/'TreasureElementListChecks.cs',fixture/'TreasureElementListReference.cs']
    else:
        for name in ('TreasureElementListChecks.cs','TreasureElementListReference.cs'):
            target=fixture/name
            if target.exists():target.unlink()
    (fixture / 'TreasurePromoteNativeValidation.cs').write_text(text, 'utf8', newline='\n')
    (fixture / 'TreasurePanelRowsChecks.cs').write_text(helper_text,'utf8',newline='\n')
    assembly = fixture / 'TreasurePromoteNativeValidation.asmdef'
    definition = json.loads(assembly.read_bytes())
    definition['references'] = list(dict.fromkeys(definition['references'] + ['Zjcs.Official.TreasurePanelUI', 'Zjcs.Official.ItemFilterListUI','Zjcs.Official.TreasurePanelData','Zjcs.Official.PartnersUI']))
    assembly.write_text(json.dumps(definition, indent=2) + '\n', 'utf8', newline='\n')
    receipt = json.loads((ROOT / 'assets/reference/treasure-panel-native-source-manifest.json').read_bytes())
    (work / 'set-native.json').write_text(json.dumps(dict(audio=receipt['audio'])), 'utf8')
    (work / 'set-fixture-inputs.json').write_text(json.dumps({path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in [Path(__file__), base, helper, window, assembly, fixture / 'TreasurePromoteNativeValidation.cs', fixture / 'TreasurePanelRowsChecks.cs']+extra}, indent=2), 'utf8')
    print('Prepared actual native treasure set with isolated durable role:', work, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--element',action='store_true')
    args = parser.parse_args()
    prepare(args.project, args.work,args.element)
