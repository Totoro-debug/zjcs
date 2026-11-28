"""Reuse the actual saved-player/native-window fixture for original treasure rows."""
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
    if work.parent != ROOT / 'output/validation':
        raise ValueError('Use an owned row validation workspace')
    base = ROOT / 'scripts/fixtures/treasure_promote_native_validation.cs'
    helper = ROOT / 'scripts/fixtures/treasure_panel_rows_native_validation.cs'
    text = base.read_text('utf8')
    method = original_method(text, 'private static IEnumerator Steps()')
    prefix = method[:method.index('var view=openView();')]
    prefix = prefix.replace('var config=new OfflineTreasureDetailConfiguration(detail.Configuration);', '''
        var rowAssets=Resources.Load<OfflineTreasureSlotsAssets>("Treasure/NativePanelRows/OfflineTreasurePanelAssets");
        var rowImages=Resources.Load<OfflineProfessionImageCatalog>("Treasure/NativePanelRows/OriginalPanelAttachmentImages");
        var rowAttachmentConfig=Resources.Load<ItemIconAttachmentConfig>("Treasure/NativePanelRows/OriginalPanelAttachmentConfig");
        var rowPayload=JObject.Parse(detail.Configuration.text);
        var rowTexts=new JArray(rowAssets.Texts.Select(row=>new JObject{["Key"]=row.Key,["Value"]=row.Value}));
        rowPayload["Texts"]=new JArray(((JArray)rowPayload["Texts"]).Concat(rowTexts).GroupBy(row=>(string)row["Key"]).Select(group=>group.Last()));
        var rowConfiguration=new TextAsset(rowPayload.ToString());
        var config=new OfflineTreasureDetailConfiguration(rowConfiguration);''')
    prefix = prefix.replace('detail.Images.Entries.Concat(assets.Images.Entries)',
        'detail.Images.Entries.Concat(assets.Images.Entries).Concat(rowImages.Entries)')
    prefix = prefix.replace('var attachments=Field<ItemIconAttachmentManager>(home.PartnerGiftBindings,"attachments");',
        'var attachments=new PanelAttachments(Field<ItemIconAttachmentManager>(home.PartnerGiftBindings,"attachments"),new OfflineProfessionImageResourceLoader(rowImages),rowAttachmentConfig);')
    prefix = prefix.replace('Func<OfflineTreasurePromoteWindowView,OfflineTreasurePromoteWindowContext> context=',
        'var rows=new RowServices{Icons=icons};\n        Func<OfflineTreasurePromoteWindowView,OfflineTreasurePromoteWindowContext> context=')
    prefix = prefix.replace('BindNativeTree=root=>{',
        'BindNativeTree=root=>{foreach(var actor in root.GetComponentsInChildren<MonoBehaviour>(true).OfType<Zjcs.Official.TreasurePanelUI.ITreasurePanelActor>())actor.Configure(rows);')
    replacement = prefix + '''var view=openView();view.Open(context(view),ordinary);
        yield return Ready(view);
        int missing=tables.Treasures.First(row=>icons.GetItemById(row.ClassId)==null).ClassId;
        yield return CheckRows(view,rows,itemContext,ordinary,peer,missing,rules.GetTreasure(ordinary).TreasurePieceId,saveRoot,current);
        yield return Close(view,windows);attachments.Dispose();Object.Destroy(rowConfiguration);settingSubscription.Dispose();icons.Dispose();
        Object.Destroy(sound.gameObject);Object.Destroy(audio);Object.Destroy(imageCatalog);Object.Destroy(home.gameObject);
        yield return null;home=null;fonts.Dispose();fonts=null;
        Require(failures==0&&errors==0,"No unexpected native-row, dependency or save errors.");
    }'''
    text = text.replace(method, replacement)
    text = text.replace('public static class TreasurePromoteNativeValidation', 'public static partial class TreasurePanelRowsNativeValidation')
    text = text.replace('TreasurePromoteNativeValidation', 'TreasurePanelRowsNativeValidation')
    text = text.replace('Zjcs.TreasurePromoteNative.Active', 'Zjcs.TreasurePanelRowsNative.Active')
    text = text.replace('TREASURE_PROMOTE_NATIVE_PASSED', 'TREASURE_PANEL_ROWS_NATIVE_PASSED')
    text = text.replace('public IProfessionItemIconContext Common;',
        'public Action<int,IWindowOperator,long,Action<GameObject>> Popup;\n        public IProfessionItemIconContext Common;')
    text = text.replace('=>throw new InvalidOperationException("The selection overlay must consume the icon click.");',
        '=>Popup(data is IProfessionItemData item?item.Id:((IProfessionItemInfo)(object)data).ClassId,owner,required,callback);')
    fixture = project / 'Assets/Editor/TreasurePromoteNativeValidation'
    (fixture / 'TreasurePromoteNativeValidation.cs').write_text(text, 'utf8', newline='\n')
    (fixture / 'TreasurePanelRowsChecks.cs').write_bytes(helper.read_bytes())
    definition = fixture / 'TreasurePromoteNativeValidation.asmdef'
    assembly = json.loads(definition.read_text('utf-8-sig'))
    assembly['references'].append('Zjcs.Official.TreasurePanelUI')
    assembly['references'] = list(dict.fromkeys(assembly['references']))
    definition.write_text(json.dumps(assembly, indent=2) + '\n', 'utf8', newline='\n')
    files = [base, helper, Path(__file__), fixture / 'TreasurePromoteNativeValidation.cs', fixture / 'TreasurePanelRowsChecks.cs', definition]
    (work / 'fixture-inputs.json').write_text(json.dumps({path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in files}, indent=2) + '\n', 'utf8', newline='\n')
    print('Prepared native saved-player row fixture:', fixture, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    prepare(args.project, args.work)
