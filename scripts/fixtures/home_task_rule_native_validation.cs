using System;
using System.Collections;
using System.Linq;
using TMPro;
using UnityEditor;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomeCurrencyWindowsUI;
using Zjcs.Official.WorldUI;
using Zjcs.Offline.HomeTaskUI;

public static partial class HomeCurrencyWindowsNativeValidation
{
    const string RuleKey="Zjcs.HomeTaskRuleNativeValidation";
    internal static bool TaskRuleOnly=>SessionState.GetBool(RuleKey,false);
    public static void RunTaskRule(){SessionState.SetBool(RuleKey,true);Run();}
    static partial void AdditionalResult(ref string message)
    {
        if(!TaskRuleOnly)return;
        SessionState.SetBool(RuleKey,false);
        message="HOME_TASK_RULE_RUNTIME_PASSED: original commission-rule title and six ordered rows, shared local refresh macros, native layout, popup animation and mask pointer close, underlying owner preservation and repeat opening. Task transactions and Player acceptance remain required.";
    }
}
public sealed partial class HomeCurrencyWindowsNativeRunner
{
    partial void SelectAdditionalExercise(ref IEnumerator exercise)
    {
        if(HomeCurrencyWindowsNativeValidation.TaskRuleOnly)exercise=CheckTaskRule();
    }
    IEnumerator CheckTaskRule()
    {
        var ruleAssets=OfflineHomeTaskRuleAssets.LoadDefault();
        Require(ruleAssets.GetTitleKey("CommissionTaskRule")=="rule_tip_CommissionTaskRule_0","original commission-rule title key");
        Require(ruleAssets.GetTipsKey("CommissionTaskRule").SequenceEqual(Enumerable.Range(1,6).Select(i=>"rule_tip_CommissionTaskRule_"+i)),"original commission-rule row order");
        string refreshText=ruleAssets.Text("rule_tip_CommissionTaskRule_1");
        Require(!refreshText.Contains("{DailyResetTime}")&&!refreshText.Contains("{TimeZone}"),"original named refresh macros resolve");
        Require(!refreshText.Contains("UTC"),"original CN region configuration omits the timezone suffix");
        var owner=windows.Popup(assets.quickBuyPrefab,assets.Text,_=>{},root=>root.GetComponent<QuickBuyDialog>().Init(1));
        yield return Open(owner);
        var ownerPopup=owner.GetComponent<WorldPopupWindow>();
        var rules=new OfflineHomeTaskRuleWindow(windows,ruleAssets);
        for(int iteration=0;iteration<2;iteration++)
        {
            var rule=rules.Show();yield return Open(rule);
            Require(owner&&owner.activeInHierarchy&&ownerPopup.State==WorldPopupWindow.EState.Show&&windows.WindowCount==2,"native rule preserves underlying owner");
            Require(popup.Canvas.sortingOrder>ownerPopup.Canvas.sortingOrder,"native rule and mask appear above their owner");
            var dialog=rule.GetComponent<RuleDialog>();Require(dialog&&ReferenceEquals(dialog.Rules,ruleAssets),"native rule controller uses verified configuration");
            var rows=rule.GetComponentsInChildren<TipInfo>().OrderBy(row=>row.transform.GetSiblingIndex()).ToArray();
            Require(rows.Length==6,"original six rule rows instantiated");
            for(int i=0;i<rows.Length;i++)
            {
                var text=Field<Component>(rows[i],"mInfoText").GetComponent<TMP_Text>();
                Require(text.text==ruleAssets.Text("rule_tip_CommissionTaskRule_"+(i+1)),"original rule row text and order "+i);
                Require(text.font&&text.font.sourceFontFile,"original dynamic rule row receives source font");
                Require(!text.text.Contains("{DailyResetTime}")&&!text.text.Contains("{TimeZone}"),"rule row has no unresolved named time macros");
            }
            Require(rows.Select(row=>Field<Component>(row,"mInfoText").GetComponent<TMP_Text>().text).Any(text=>text.Contains("6:00")),"rule displays the shared confirmed local 06:00 reset");
            Require(rule.GetComponentsInChildren<ScrollRect>(true).Length==0,"original rule window retains its fitted layout without an added scroll view");
            Canvas.ForceUpdateCanvases();yield return null;
            foreach(var row in rows)
            {
                var corners=new Vector3[4];((RectTransform)row.transform).GetWorldCorners(corners);
                Require(corners.Select(point=>cameraUi.WorldToViewportPoint(point)).All(point=>point.x>=0&&point.x<=1&&point.y>=0&&point.y<=1),"all original rule rows fit the actual rendered viewport");
            }
            if(iteration==0)Capture("home-task-rule-native.png");
            var mask=canvas.GetComponentsInChildren<WorldWindowBlurMask>().Single(value=>value.AttachWindow==popup);
            // The original mask ignores input during its first half second.
            yield return new WaitForSeconds(.55f);
            Click(mask.Button,new Vector2(5,5));yield return WaitClosed();
            Require(owner&&owner.activeInHierarchy&&windows.WindowCount==1,"native rule pointer close retains original owner");
        }
        active=owner;Click(Field<Button>(owner.GetComponent<QuickBuyDialog>(),"mCancelBtn"));yield return WaitClosed();
        Require(windows.WindowCount==0&&borrowedIcons==0&&subscribers==0,"rule and owner release native window subscriptions");
        Require(counts[1]==100&&counts[2]==500&&counts[15]==5,"reading rules does not change currency state");
    }
}
