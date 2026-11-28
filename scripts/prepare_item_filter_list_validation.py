"""Compile the actual layered list and reuse the existing filter/sort interaction fixture."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_source import ROOT
from validation_workspace import require_temporary_unity_project
from prepare_pet_score_chest_preview import original_method


def prepare(project,work):
    project=require_temporary_unity_project(project);work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Use an owned validation workspace')
    wanted={}
    for name in ('item-filter-list','treasure-panel-controls','multi-loop-scroll'):
        receipt=json.loads((ROOT/'assets/reference'/f'{name}-source-manifest.json').read_bytes())
        for group in ('outputs','reused','shared_core'):wanted.update(receipt.get(group,{}))
    for name in ('unity/Assets/Game/Resources/Treasure/NativePanelRows/OfflineTreasurePanelAssets.asset',
        'unity/Assets/Game/Runtime/Official/PartnersUI/Zjcs.Official.PartnersUI.asmdef'):
        for suffix in ('','.meta'):
            path=ROOT/(name+suffix);wanted[name+suffix]=hashlib.sha256(path.read_bytes()).hexdigest()
    for name,expected in wanted.items():
        if not name.startswith('unity/'):continue
        source=ROOT/name;target=project/name[6:];raw=source.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('Changed source: '+name)
        target.parent.mkdir(parents=True,exist_ok=True)
        if not target.exists() or target.read_bytes()!=raw:shutil.copyfile(source,target)
        if hashlib.sha256(target.read_bytes()).hexdigest()!=expected:raise ValueError('Staged source changed: '+name)
    base=ROOT/'scripts/fixtures/partner_ui_helper_validation.cs'
    helper=ROOT/'scripts/fixtures/item_filter_list_validation.cs'
    window=ROOT/'scripts/fixtures/treasure_promote_native_validation.cs'
    text=base.read_text('utf8').replace('PartnerUiHelperValidation','ItemFilterListValidation').replace('PartnerUiHelperRunner','ItemFilterListRunner')
    text='using System.Linq;\n'+text
    text=text.replace('public sealed class ItemFilterListRunner','public sealed partial class ItemFilterListRunner')
    text=text.replace('using Zjcs.Official.PartnersUI;','using Zjcs.Official.PartnersUI;\nusing Zjcs.Official.TreasurePanelUI;')
    text=text.replace('CollectSortGroup','TreasureSortGroup').replace('CollectSortType','TreasureSortType')
    text=text.replace('TreasureSortType.Friendship','TreasureSortType.Quality').replace('TreasureSortType.ActivateTime','TreasureSortType.Prop')
    text=text.replace('Friendship:','Quality:').replace('ActivateTime:','Prop:')
    text=text.replace('"PartnerHelpers"','"ItemFilterLists"')
    text=text.replace('PARTNER_UI_HELPERS_PASSED:','ITEM_FILTER_LIST_PASSED:')
    text=text.replace('SessionState.SetBool("ItemFilterLists", true);','''
        string project=Environment.GetEnvironmentVariable("ZJCS_ITEM_FILTER_PROJECT");
        if(string.IsNullOrEmpty(project)||Path.GetFullPath(Application.dataPath)!=Path.Combine(Path.GetFullPath(project),"Assets"))throw new InvalidOperationException("Use the explicit independent source project.");
        PlayerSettings.runInBackground=true;DockGameViewWithoutFocus();
        SessionState.SetFloat("ItemFilterLists.Deadline",(float)EditorApplication.timeSinceStartup+600);
        SessionState.SetBool("ItemFilterLists", true);''')
    point=text.index('    public static void Finish(')
    dock=original_method(window.read_text('utf8'),'private static void DockGameViewWithoutFocus()')
    text=text[:point]+dock+'''
    [InitializeOnLoadMethod] private static void TickHook(){EditorApplication.update-=Tick;EditorApplication.update+=Tick;}
    private static void Tick(){if(!SessionState.GetBool("ItemFilterLists",false))return;EditorApplication.QueuePlayerLoopUpdate();
        if(EditorApplication.timeSinceStartup>SessionState.GetFloat("ItemFilterLists.Deadline",float.MaxValue))Finish(new TimeoutException("Original layered-list validation timed out."));}
'''+text[point:]
    text=text.replace('else Debug.Log("ITEM_FILTER_LIST_PASSED:', '''else {File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"result.json"),"{\\"success\\":true,\\"checks\\":"+ItemFilterListRunner.CheckCount+"}");Debug.Log("ITEM_FILTER_LIST_PASSED:''')
    text=text.replace('sequence lifecycle");','sequence lifecycle");}')
    start=original_method(text,'private IEnumerator Start()')
    text=text.replace(start,'''private IEnumerator Start()
    {
        var stack=new Stack<IEnumerator>();stack.Push(Check());
        while(stack.Count>0){var step=stack.Peek();bool next;try{next=step.MoveNext();}catch(Exception error){ItemFilterListValidation.Finish(error);yield break;}
            if(!next){stack.Pop();continue;}if(step.Current is IEnumerator nested)stack.Push(nested);else yield return step.Current;}
        ItemFilterListValidation.Finish(failures==0?null:new Exception("Unexpected Unity errors: "+failures));
    }''')
    text=text.replace('Application.logMessageReceived -= Log;','yield return CheckLayeredLists();\n        Application.logMessageReceived -= Log;')
    text=text.replace('private void Log(string message, string stack, LogType type) { if',
        'private void Log(string message, string stack, LogType type) { if(expectedExceptions>0&&type==LogType.Exception&&message.Contains("item-list-probe")){expectedExceptions--;return;} if')
    text=text.replace('private static void Require(bool pass, string message) { if',
        'public static int CheckCount=>layeredChecks;\n    private static void Require(bool pass, string message) { layeredChecks++; if')
    fixture=project/'Assets/Editor/ItemFilterListValidation';fixture.mkdir(parents=True,exist_ok=True)
    (fixture/'ItemFilterListValidation.cs').write_text(text,'utf8',newline='\n')
    shutil.copyfile(helper,fixture/'ItemFilterListChecks.cs')
    (fixture/'ItemFilterListValidation.asmdef').write_text(json.dumps(dict(name='ItemFilterListValidation',includePlatforms=['Editor'],references=[
        'Zjcs.Editor','Zjcs.Official.WorldUI','Zjcs.Official.PartnersUI','Zjcs.Official.ProfessionUI','Zjcs.Official.ItemFilterListUI','Zjcs.Official.TreasurePanelUI','Zjcs.Offline.TreasureUI','Unity.ugui','Unity.TextMeshPro']),indent=2)+'\n','utf8',newline='\n')
    (work/'source-inputs.json').write_text(json.dumps(dict(source=wanted,fixture={path.relative_to(ROOT).as_posix():hashlib.sha256(path.read_bytes()).hexdigest() for path in (Path(__file__),base,helper,window)},
        generated_sha256=hashlib.sha256(text.encode()).hexdigest()),indent=2)+'\n','utf8',newline='\n')
    print('Prepared original layered-list and shared-filter verification:',work,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--project',type=Path,required=True);parser.add_argument('--work',type=Path,required=True)
    args=parser.parse_args();prepare(args.project,args.work)
