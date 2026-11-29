"""Run the original native treasure set against an isolated durable player without loading the city."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import ROOT
from prepare_pet_score_chest_preview import original_method
from validation_workspace import require_temporary_unity_project


def prepare(project, work, element=False, tab=False, window_import=False):
    if window_import:tab=True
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
    if element or tab:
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
        if tab:
            from prepare_current_partner_native import documents
            from prepare_partner_card_native import script_id
            tab_helper=ROOT/'scripts/fixtures/treasure_element_tab_validation.cs'
            native_path=selected.prepared_path/'home-treasure-ui-native/native-export/ExportedProject/Assets/Prefabs/UI/Treasure/TreasurePanel.prefab'
            native=documents(native_path.read_text('utf8'))
            controller,=[row['MonoBehaviour'] for row in native.values() if row.get('MonoBehaviour',{}).get('m_Script',{}).get('fileID')==script_id('','TreasureElementTab')]
            current=controller['m_GameObject']['fileID'];ancestors=[]
            while current:
                go=native[current]['GameObject'];rect=native[go['m_Component'][0]['component']['fileID']]['RectTransform']
                ancestors.append(dict(name=go['m_Name'],rect=rect));parent=rect['m_Father']['fileID']
                current=native[parent]['RectTransform']['m_GameObject']['fileID'] if parent else 0
            middle,=[row for row in ancestors if row['name']=='MiddleGo']
            (work/'element-parent-layout.json').write_text(json.dumps(dict(layout=middle['rect'],source=native_path.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(native_path.read_bytes()).hexdigest())), 'utf8')
            needle='commonBindings.Dispose();pieces.Dispose();'
            helper_text=helper_text.replace(needle,'yield return CheckElementTab(profile,rules,tips,slots,icons,config,canvas,attachments,pieces,commonBindings,hud,sound,services,itemContext,save,profiles,slot);\n        '+needle)
            helper_text=helper_text.replace('TREASURE_PANEL_ELEMENT_IMPORT_PASSED','TREASURE_PANEL_TAB_IMPORT_PASSED')
            helper_text=helper_text.replace('CheckOriginalElementComparers();Debug.Log', 'CheckOriginalElementTabImport();Debug.Log')
            text=text.replace('TREASURE_PANEL_ELEMENT_NATIVE_PASSED','TREASURE_PANEL_TAB_NATIVE_PASSED')
            (fixture/'TreasureElementTabChecks.cs').write_bytes(tab_helper.read_bytes())
            extra.extend((tab_helper,fixture/'TreasureElementTabChecks.cs'))
    else:
        for name in ('TreasureElementListChecks.cs','TreasureElementListReference.cs'):
            target=fixture/name
            if target.exists():target.unlink()
    if window_import:
        import_helper=ROOT/'scripts/fixtures/treasure_window_import_validation.cs'
        helper_text=helper_text.replace('CheckOriginalElementTabImport();Debug.Log','CheckOriginalElementTabImport();CheckOriginalWindowImport();Debug.Log')
        (fixture/'TreasureWindowImportChecks.cs').write_bytes(import_helper.read_bytes())
        extra.extend((import_helper,fixture/'TreasureWindowImportChecks.cs'))
    else:
        for suffix in ('','.meta'):
            target=fixture/('TreasureWindowImportChecks.cs'+suffix)
            if target.exists():target.unlink()
    (fixture / 'TreasurePromoteNativeValidation.cs').write_text(text, 'utf8', newline='\n')
    (fixture / 'TreasurePanelRowsChecks.cs').write_text(helper_text,'utf8',newline='\n')
    assembly = fixture / 'TreasurePromoteNativeValidation.asmdef'
    definition = json.loads(assembly.read_bytes())
    definition['references'] = list(dict.fromkeys(definition['references'] + ['Zjcs.Official.TreasurePanelUI', 'Zjcs.Official.ItemFilterListUI','Zjcs.Official.TreasurePanelData','Zjcs.Official.PartnersUI']))
    if tab:definition['references']=list(dict.fromkeys(definition['references']+['Zjcs.Official.TreasureSlotsUI','Zjcs.Official.BattlePlanUI','Zjcs.Official.BattlePlanRules']))
    assembly.write_text(json.dumps(definition, indent=2) + '\n', 'utf8', newline='\n')
    receipt = json.loads((ROOT / 'assets/reference/treasure-panel-native-source-manifest.json').read_bytes())
    if tab:
        element_receipt=json.loads((ROOT/'assets/reference/treasure-element-native-source-manifest.json').read_bytes())
        receipt['audio'].update(element_receipt['audio'])
    (work / 'set-native.json').write_text(json.dumps(dict(audio=receipt['audio'])), 'utf8')
    (work / 'set-fixture-inputs.json').write_text(json.dumps({path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in [Path(__file__), base, helper, window, assembly, fixture / 'TreasurePromoteNativeValidation.cs', fixture / 'TreasurePanelRowsChecks.cs']+extra}, indent=2), 'utf8')
    print('Prepared actual native treasure set with isolated durable role:', work, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--element',action='store_true')
    parser.add_argument('--tab',action='store_true')
    parser.add_argument('--window-import',action='store_true')
    args = parser.parse_args()
    prepare(args.project, args.work,args.element,args.tab,args.window_import)
