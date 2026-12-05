using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using TMPro;
using UnityEditor;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.Commerce;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.State;
using Zjcs.Official.PayInfoTableUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;

public static partial class HomeCurrencyWindowsNativeValidation
{
    internal static int TableChecks;
    internal static bool TableFinished;
    static partial void AdditionalResult(ref string message)
    {
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"rebate-table-result.json"),
            new JObject{{"passed",TableFinished},{"checks",TableChecks},
            {"scope","Complete original payment table, actual selected CNY money/rule configuration and native controls; parent rebate page and building entry remain pending."}}.ToString());
        message="PAY_INFO_TABLE_NATIVE_PASSED: "+TableChecks;
    }
}
public sealed partial class HomeCurrencyWindowsNativeRunner
{
    partial void SelectAdditionalExercise(ref IEnumerator exercise)=>exercise=ExercisePayTable();
    void TableRequire(bool value,string message)
    { Require(value,message);Debug.Log("PAY_TABLE_CHECK("+(++HomeCurrencyWindowsNativeValidation.TableChecks)+"): "+message); }
    IEnumerator ExercisePayTable()
    {
        var texts=JObject.Parse(AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/HomeCurrencyWindowsNativeValidation/rebate-language.json").text)
            .Properties().ToDictionary(row=>row.Name,row=>(string)row.Value);
        LanguageManager.Initialize(new Language(texts));Func<string,string> localize=key=>texts.TryGetValue(key,out string text)?text:key;
        var data=new OfflinePayInfoTableData();
        var expected=JObject.Parse(Resources.Load<TextAsset>("HomeAirship/Rebate/pay-info-table-data").text);
        var prefab=Resources.Load<GameObject>("HomeAirship/Rebate/PayInfoTable/PayInfoTableDialog");
        TableRequire(prefab&&data.RowCount>0,"Load the complete selected original table and its real configuration");
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),saves=Path.Combine(work,"pay-table-saves-"+Guid.NewGuid().ToString("N"));
        var creation=CharacterCreationOfflineService.OpenDefault(saves);string slot=creation.CreateSlot();var draft=creation.OpenDraft(slot);draft.name="原生规则表";
        TableRequire(creation.TryCreateCharacter(slot,draft,out string error),"Actual isolated character exists: "+error);
        string savePath=new ProfileSlotCatalog(saves).GetProgressPath(slot),saved=File.ReadAllText(savePath);
        foreach(bool voucher in new[]{true,false,true})
        {
            PayInfoTableDialog table=null;GameObject root=null;
            root=windows.Popup(prefab,localize,window=>{
                table=window.GetComponent<PayInfoTableDialog>();
                table.Bind(data,(template,parent)=>windows.InstantiateWindowContent(window,template,parent,false,_=>{}));
            },_=>table.Init(voucher?"PayVoucherRule":"AccumulatedPayRule",new List<string>{
                voucher?"ui_voucher_table_column1":"ui_accumulated_pay_table_column1",
                voucher?"ui_voucher_table_column2":"ui_accumulated_pay_table_column2"},data.Rows(voucher)));
            yield return Open(root);
            TableRequire(root.GetComponentsInChildren<MonoBehaviour>(true).All(value=>value),"All original table scripts resolve, including inactive native templates");
            var rows=Field<List<PayInfoTableRowItem>>(table,"mRowItems");
            TableRequire(rows.Count==data.RowCount,"Original table creates every selected price row");
            Capture("pay-info-before-row-check.png");
            for(int i=0;i<rows.Count;i++)
            {
                var labels=Field<WorldMultiLanguageText[]>(rows[i],"mTexts");var source=expected["rows"][i];
                string price=string.Format(localize("UI_Cost_CNY"),(float)source["price"]);
                string value=voucher?((long)source["voucher"]).ToString():((float)source["star"]).ToString();
                TableRequire(labels[0].Text==(voucher?value:price)&&labels[1].Text==(voucher?price:value),"Actual native price row retains source order and exact display values: "+source["id"]+" actual=["+labels[0].Text+"]["+labels[1].Text+"] expected=["+(voucher?value:price)+"]["+(voucher?price:value)+"]");
                TableRequire(!Field<Image>(rows[i],"mBg"),"Embedded native row preserves its intentionally unbound optional background for "+i);
            }
            var rowPrefab=Resources.Load<GameObject>("HomeAirship/Rebate/PayInfoTable/PayInfoTableRowItem");
            var rowRoot=windows.InstantiateWindowContent(root,rowPrefab,root.transform,false,_=>{});
            var standalone=rowRoot.GetComponent<PayInfoTableRowItem>();
            foreach(string colorField in new[]{"EvenRowColor","OddRowColor"})
            {
                var color=Field<Color>(table,colorField);standalone.Init(data.Rows(voucher).First(),color);
                TableRequire(Field<Image>(standalone,"mBg").color==color,"Separate native row applies "+colorField);
            }
            UnityEngine.Object.Destroy(rowRoot);
            var tips=Field<List<TipInfo>>(table,"mDescItems");
            TableRequire(tips.Count==data.GetTipsKey(voucher?"PayVoucherRule":"AccumulatedPayRule").Count,"Native rule descriptions retain their source count");
            var scroll=root.GetComponentInChildren<ScrollRect>(true);
            TableRequire(scroll&&scroll.content.rect.height>scroll.viewport.rect.height,"Actual table content requires native scrolling");
            Canvas.ForceUpdateCanvases();
            var rect=(RectTransform)scroll.transform;
            var center=RectTransformUtility.WorldToScreenPoint(cameraUi,rect.TransformPoint(rect.rect.center));
            Capture(voucher?"pay-info-voucher-top.png":"pay-info-accumulated-top.png");
            var drag=new PointerEventData(events){position=center,button=PointerEventData.InputButton.Left,
                pointerPressRaycast=new RaycastResult{module=canvas.GetComponent<GraphicRaycaster>()}};
            ExecuteEvents.Execute(scroll.gameObject,drag,ExecuteEvents.initializePotentialDrag);
            ExecuteEvents.Execute(scroll.gameObject,drag,ExecuteEvents.beginDragHandler);
            drag.position=center+new Vector2(0,500);drag.delta=new Vector2(0,500);
            ExecuteEvents.Execute(scroll.gameObject,drag,ExecuteEvents.dragHandler);ExecuteEvents.Execute(scroll.gameObject,drag,ExecuteEvents.endDragHandler);
            yield return new WaitForSeconds(.8f);
            TableRequire(scroll.verticalNormalizedPosition>=-.001f&&scroll.verticalNormalizedPosition<.99f,"Synthetic input moves and settles inside the actual native ScrollRect");
            Capture(voucher?"pay-info-voucher-native.png":"pay-info-accumulated-native.png");
            var mask=canvas.GetComponentsInChildren<WorldWindowBlurMask>().Single(value=>value.AttachWindow==popup);
            yield return new WaitForSeconds(.52f);
            Click(mask.Button,new Vector2(16,16));yield return WaitClosed();
            TableRequire(windows.WindowCount==0&&File.ReadAllText(savePath)==saved,"Native closing releases rows and mask without writing the real profile");
        }
        yield return CheckWindowContent();
        TableRequire(windows.WindowCount==0,"Existing currency content retains inactive injection, ownership, failure cleanup and close lifetime");
        TableRequire(errors==0,"Original table opens, scrolls and closes repeatedly without runtime errors");
        HomeCurrencyWindowsNativeValidation.TableFinished=true;
    }
}
