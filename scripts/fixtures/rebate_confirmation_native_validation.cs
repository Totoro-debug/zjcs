using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using TMPro;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Commerce;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.PayRebateUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Presentation.Commerce;
using Object=UnityEngine.Object;

public static partial class HomeCurrencyWindowsNativeValidation
{
    internal static int RebateChecks;
    internal static bool RebateFinished;
    static partial void AdditionalResult(ref string message)
    {
        var result=new JObject{{"passed",RebateFinished},{"checks",RebateChecks},
            {"scope","Original native confirmation and real local cash/rebate persistence; parent rebate pages, airship entry and Player remain pending."}};
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"rebate-native-result.json"),result.ToString());
        message="REBATE_CONFIRMATION_NATIVE_PASSED: "+RebateChecks;
    }
}

public sealed partial class HomeCurrencyWindowsNativeRunner
{
    CommerceFeatureRuntime rebateRuntime;
    PayRebateConfirmTakeDialog rebateDialog;
    GameObject rebatePrefab;
    Func<string,string> rebateText;
    readonly List<string> rebateCalls=new List<string>();
    CommerceTransactionResult rebateTaken;
    bool rebateOwnerCurrent=true;
    partial void SelectAdditionalExercise(ref IEnumerator exercise)=>exercise=ExerciseRebate();
    void RebateRequire(bool condition,string message)
    {
        Require(condition,message);
        Debug.Log("REBATE_NATIVE_CHECK("+(++HomeCurrencyWindowsNativeValidation.RebateChecks)+"): "+message);
    }
    string CreateRebateCharacter(CharacterCreationOfflineService creation,string name)
    {
        string slot=creation.CreateSlot();var draft=creation.OpenDraft(slot);draft.name=name;
        RebateRequire(creation.TryCreateCharacter(slot,draft,out string error),"Create actual isolated character: "+error);
        RebateRequire(creation.TrySetInitialWeapon(slot,CharacterCreationOfflineService.SwordInitialWeaponType,out error),"Persist initial weapon: "+error);
        return slot;
    }
    void BuyRebateCash()
    {
        var product=rebateRuntime.Catalog.Data.vouchers.OrderBy(row=>rebateRuntime.Catalog.MoneyCost(row.moneyCostId).currencyCost).First();
        var result=rebateRuntime.Purchase(rebateRuntime.Quote("voucher",product.id,0),CommercePaymentMethod.CashConfirmation);
        RebateRequire(result.Code==CommerceTransactionCode.Applied,"Actual local simulated cash order commits");
    }
    IEnumerator OpenRebate()
    {
        var root=windows.Popup(rebatePrefab,rebateText,window=>{
            rebateDialog=window.GetComponent<PayRebateConfirmTakeDialog>();
            rebateDialog.Bind(new CommercePayRebateConfirmationServices(rebateRuntime,
                ()=>this&&rebateOwnerCurrent,owner=>{rebateCalls.Add("close");windows.Close(owner);},
                text=>rebateCalls.Add("message:"+text),result=>{rebateCalls.Add("taken");rebateTaken=result;}));
        },_=>{});
        active=root;popup=root.GetComponent<WorldPopupWindow>();
        RebateRequire(root.GetComponentsInChildren<MonoBehaviour>(true).All(value=>value),"Every original component resolves");
        float deadline=Time.time+8;
        while(!root.activeInHierarchy||popup.State!=WorldPopupWindow.EState.Show){Require(Time.time<deadline,"Native confirmation becomes visible");yield return null;}
        yield return null;
        var mask=canvas.GetComponentsInChildren<WorldWindowBlurMask>().Single(value=>value.AttachWindow==popup);
        RebateRequire(popup.Canvas.overrideSorting&&popup.Canvas.sortingOrder>canvas.sortingOrder&&mask.Canvas.overrideSorting&&mask.Canvas.sortingOrder==popup.Canvas.sortingOrder-1,"Native popup and mask retain their showing-time layers");
        RebateRequire(!Field<WorldStateSwitcher<bool>>(rebateDialog,"mCanTakeStateSwitcher").State,"Every opening starts the original disabled countdown branch");
        RebateRequire(Field<int>(rebateDialog,"mNotifySeconds")==3,"Original three-second delay is retained");
        RebateRequire(root.GetComponentsInChildren<TMP_Text>(true).Any(text=>text.text.Contains(rebateRuntime.CurrentCharacterName)),"Native text displays the actual selected character");
        RebateRequire(root.GetComponentsInChildren<TMP_Text>(true).Any(text=>text.text.Contains("补领返利差额")),"Local native warning matches the confirmed cumulative difference rule");
        var nativeSounds=root.GetComponentsInChildren<WorldButtonSound>(true);
        RebateRequire(nativeSounds.Length==2&&nativeSounds.All(sound=>sound.ClickEvent&&sound.Post!=null),"Both original button events bind their verified decoded clips and shared sound host");
    }
    IEnumerator WaitRebateReady()
    {
        var state=Field<WorldStateSwitcher<bool>>(rebateDialog,"mCanTakeStateSwitcher");
        float deadline=Time.time+5;
        while(!state.State){Require(Time.time<deadline,"Original scaled countdown finishes");yield return null;}
        yield return null;
        RebateRequire(Field<Button>(rebateDialog,"mConfirmBtn").isActiveAndEnabled,"Native state switcher enables the original confirmation button");
    }
    long RebateAmount(int id)=>rebateRuntime.Session.State.Inventory.Where(row=>row.ItemId==id).Sum(row=>row.Count);
    IEnumerator ExerciseRebate()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        string saves=Path.Combine(work,"rebate-ui-saves-"+Guid.NewGuid().ToString("N"));
        var creation=CharacterCreationOfflineService.OpenDefault(saves);
        string slot=CreateRebateCharacter(creation,"返利窗口测试"),other=CreateRebateCharacter(creation,"另一存档测试");
        var slotCatalog=new ProfileSlotCatalog(saves);
        var runtimeObject=new GameObject("RealRebateCommerceRuntime");rebateRuntime=runtimeObject.AddComponent<CommerceFeatureRuntime>();
        rebateRuntime.PersistentRoot=saves;rebateRuntime.OpenProfile(slot);
        var texts=JObject.Parse(AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/HomeCurrencyWindowsNativeValidation/rebate-language.json").text)
            .Properties().ToDictionary(row=>row.Name,row=>(string)row.Value);
        foreach(string key in texts.Keys.ToArray()) texts[key]=CommercePayRebateConfirmationServices.Localize(key,value=>texts[value]);
        LanguageManager.Initialize(new Language(texts));rebateText=key=>texts.TryGetValue(key,out string text)?text:key;
        rebatePrefab=Resources.Load<GameObject>("HomeAirship/Rebate/PayRebateConfirmTakeDialog");
        RebateRequire(rebatePrefab,"Load the recovered original confirmation prefab");
        BuyRebateCash();string path=slotCatalog.GetProgressPath(slot);string saved=File.ReadAllText(path);
        yield return OpenRebate();Capture("rebate-native-countdown.png");
        Field<Button>(rebateDialog,"mConfirmBtn").onClick.Invoke();
        RebateRequire(File.ReadAllText(path)==saved&&rebateTaken==null,"Early invocation cannot award or write the save");
        windows.Close(active);yield return WaitClosed();
        RebateRequire(File.ReadAllText(path)==saved,"Closing the countdown leaves the real save unchanged");
        yield return OpenRebate();yield return WaitRebateReady();Capture("rebate-native-ready.png");
        int voucher=rebateRuntime.Catalog.Data.settings.voucherItemId;
        long amount=RebateAmount(voucher),entitlement=rebateRuntime.CurrentRebateVoucher;
        int soundBefore=sounds;rebateCalls.Clear();Click(Field<Button>(rebateDialog,"mConfirmBtn"));yield return WaitClosed();
        RebateRequire(rebateCalls.SequenceEqual(new[]{"close","taken"}),"Successful native close precedes exactly one data refresh");
        RebateRequire(rebateTaken.Code==CommerceTransactionCode.Applied&&RebateAmount(voucher)==amount+entitlement&&rebateRuntime.ClaimedRebateVoucherValue==entitlement,"Native pointer click durably awards the exact cumulative entitlement");
        RebateRequire(sounds>soundBefore,"Original decoded button event reaches the muted native sound host");
        BuyRebateCash();long difference=rebateRuntime.CurrentRebateVoucher-entitlement;amount=RebateAmount(voucher);
        yield return OpenRebate();yield return WaitRebateReady();rebateCalls.Clear();Click(Field<Button>(rebateDialog,"mConfirmBtn"));yield return WaitClosed();
        RebateRequire(difference>0&&RebateAmount(voucher)==amount+difference&&rebateTaken.Rewards[voucher]==difference,"Subsequent native claim awards only the new spending difference");
        saved=File.ReadAllText(path);yield return OpenRebate();yield return WaitRebateReady();rebateCalls.Clear();Click(Field<Button>(rebateDialog,"mConfirmBtn"));yield return null;
        RebateRequire(active&&rebateCalls.Count==1&&rebateCalls[0].StartsWith("message:")&&File.ReadAllText(path)==saved,"Repeated claim reports its result while retaining the window and save");
        windows.Close(active);yield return WaitClosed();
        BuyRebateCash();yield return OpenRebate();yield return WaitRebateReady();rebateRuntime.OpenProfile(other);
        string otherPath=slotCatalog.GetProgressPath(other),otherSaved=File.ReadAllText(otherPath);saved=File.ReadAllText(path);rebateCalls.Clear();
        Click(Field<Button>(rebateDialog,"mConfirmBtn"));yield return null;
        RebateRequire(active&&rebateCalls.Single().Contains("存档已切换")&&File.ReadAllText(otherPath)==otherSaved&&File.ReadAllText(path)==saved,"A stale window cannot award either character after a profile switch");
        windows.Close(active);yield return WaitClosed();rebateRuntime.OpenProfile(slot);
        yield return OpenRebate();yield return WaitRebateReady();saved=File.ReadAllText(path);amount=RebateAmount(voucher);entitlement=rebateRuntime.ClaimedRebateVoucherValue;rebateCalls.Clear();
        using(var locked=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.Read))
        {
            Click(Field<Button>(rebateDialog,"mConfirmBtn"));yield return null;
            RebateRequire(active&&rebateCalls.Single().StartsWith("message:")&&RebateAmount(voucher)==amount&&rebateRuntime.ClaimedRebateVoucherValue==entitlement,"Real disk failure preserves both inventory and claim marker and retains the window");
            RebateRequire(File.ReadAllText(path)==saved,"Failed claim leaves the existing save bytes unchanged");
            Capture("rebate-native-failed-save.png");
        }
        rebateCalls.Clear();Click(Field<Button>(rebateDialog,"mConfirmBtn"));yield return WaitClosed();
        RebateRequire(rebateCalls.SequenceEqual(new[]{"close","taken"})&&rebateRuntime.ClaimedRebateVoucherValue>entitlement,"Retry after disk recovery commits once and closes in native order");
        amount=RebateAmount(voucher);entitlement=rebateRuntime.ClaimedRebateVoucherValue;rebateRuntime.CloseProfile();rebateRuntime.OpenProfile(slot);
        RebateRequire(RebateAmount(voucher)==amount&&rebateRuntime.ClaimedRebateVoucherValue==entitlement,"Cold profile reopen restores the real awards and cumulative claimed value");
        RebateRequire(errors==0,"Native hierarchy, text, animation and transactions produce no Unity errors");
        rebateRuntime.CloseProfile();Object.Destroy(runtimeObject);HomeCurrencyWindowsNativeValidation.RebateFinished=true;
    }
}
