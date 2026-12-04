using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.EventSystems;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Commerce;
using Zjcs.Official.PayRebateUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Presentation.Commerce;
using Object=UnityEngine.Object;

public static partial class HomeCurrencyWindowsNativeValidation
{
    internal static int FormulaChecks;
    internal static bool FormulaFinished;
    static partial void AdditionalResult(ref string message)
    {
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"rebate-formula-result.json"),
            new JObject{{"passed",FormulaFinished},{"checks",FormulaChecks},
                {"scope","Original formula window and selected native calculator; parent rebate pages, airship entry and Player remain pending."}}.ToString());
        message="REBATE_FORMULA_NATIVE_PASSED: "+FormulaChecks;
    }
}

public sealed partial class HomeCurrencyWindowsNativeRunner
{
    OfflineCashRebateRules formulaRules;
    CommerceFeatureRuntime formulaRuntime;
    TopUpRebateFormulaDialog formulaDialog;
    WorldWindowBlurMask formulaMask;
    GameObject formulaPrefab;
    Func<string,string> formulaText;
    partial void SelectAdditionalExercise(ref IEnumerator exercise)=>exercise=ExerciseFormula();
    void FormulaRequire(bool condition,string message)
    {
        Require(condition,message);
        Debug.Log("REBATE_FORMULA_CHECK("+(++HomeCurrencyWindowsNativeValidation.FormulaChecks)+"): "+message);
    }
    IEnumerator OpenFormula(long cash)
    {
        var root=windows.Popup(formulaPrefab,formulaText,window=>{
            formulaDialog=window.GetComponent<TopUpRebateFormulaDialog>();formulaDialog.Bind(formulaRules.CurrentFormula);
        },_=>formulaDialog.Init(cash));
        yield return Open(root);
        formulaMask=canvas.GetComponentsInChildren<WorldWindowBlurMask>().Single(value=>value.AttachWindow==popup);
        FormulaRequire(root.GetComponentsInChildren<MonoBehaviour>(true).All(value=>value),"Every original formula component resolves");
        FormulaRequire(popup.mShowClip&&popup.mHideClip&&popup.State==WorldPopupWindow.EState.Show,"Original show clip finishes and original hide clip is bound");
        var sound=root.GetComponentInChildren<WorldPopupWindowSound>(true);
        FormulaRequire(sound&&!sound.ShowSound&&sound.HideSound&&sound.Post!=null,"Original silent opening and verified closing event bind the shared native sound host");
        FormulaRequire(Field<WorldMultiLanguageText>(formulaDialog,"mFormulaText").Text==formulaRules.CurrentFormula(cash),"Native formula text uses the exact selected native calculation");
    }
    IEnumerator CloseFormula()
    {
        int before=sounds;
        float age=Time.time-Field<float>(popup,"mShowStartTime");
        if(age<=.5f)
        {
            Click(formulaMask.Button,new Vector2(16,16));
            FormulaRequire(active&&popup.State==WorldPopupWindow.EState.Show&&sounds==before,"Original half-second mask guard rejects an early outside click");
            yield return new WaitForSeconds(Mathf.Max(.01f,.52f-age));
        }
        Click(formulaMask.Button,new Vector2(16,16));yield return WaitClosed();
        FormulaRequire(sounds>before,"Mask pointer click closes the original window and posts its closing event");
        FormulaRequire(windows.WindowCount==0,"Native hide lifetime releases the original window and mask");
    }
    IEnumerator ExerciseFormula()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var texts=JObject.Parse(AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/HomeCurrencyWindowsNativeValidation/rebate-language.json").text)
            .Properties().ToDictionary(row=>row.Name,row=>(string)row.Value);
        LanguageManager.Initialize(new Language(texts));formulaText=key=>texts.TryGetValue(key,out string text)?text:key;
        formulaRules=OfflineCashRebateRules.LoadDefault();formulaPrefab=Resources.Load<GameObject>("HomeAirship/Rebate/TopUpRebateFormulaDialog");
        FormulaRequire(formulaPrefab,"Load the complete recovered original formula subtree");
        yield return OpenFormula(0);
        bool rejected=false;try{formulaDialog.Bind(formulaRules.CurrentFormula);}catch(InvalidOperationException){rejected=true;}
        FormulaRequire(rejected,"Active formula service replacement is rejected");
        long[] values={0,800,801,3600,3601};
        string[] expected={"(0 * 150%) = 0","(800 * 150%) = 1200","(800 * 150%) + (1 * 120%) = 1202",
            "(800 * 150%) + (2800 * 120%) = 4560","(800 * 150%) + (2800 * 120%) + (1 * 105%) = 4562"};
        for(int i=0;i<values.Length;i++)
        {
            formulaDialog.Init(values[i]);yield return null;
            FormulaRequire(Field<WorldMultiLanguageText>(formulaDialog,"mFormulaText").Text==expected[i],"Original reinitialization displays the boundary formula for "+values[i]);
        }
        Capture("rebate-formula-boundaries-native.png");
        var formulaRect=(RectTransform)Field<WorldMultiLanguageText>(formulaDialog,"mFormulaText").transform;
        var data=new PointerEventData(events){position=RectTransformUtility.WorldToScreenPoint(cameraUi,formulaRect.TransformPoint(formulaRect.rect.center)),button=PointerEventData.InputButton.Left};
        var hits=new List<RaycastResult>();events.RaycastAll(data,hits);
        FormulaRequire(hits.Count>0&&hits[0].gameObject.transform.IsChildOf(active.transform),"Native formula content blocks pointer hits from reaching the outside mask");
        ExecuteEvents.ExecuteHierarchy(hits[0].gameObject,data,ExecuteEvents.pointerClickHandler);yield return null;
        FormulaRequire(active&&popup.State==WorldPopupWindow.EState.Show,"Clicking formula content leaves the original dialog open");
        yield return CloseFormula();
        string saves=Path.Combine(work,"rebate-formula-saves-"+Guid.NewGuid().ToString("N"));
        var creation=CharacterCreationOfflineService.OpenDefault(saves);string slot=creation.CreateSlot();var draft=creation.OpenDraft(slot);draft.name="返利公式测试";
        FormulaRequire(creation.TryCreateCharacter(slot,draft,out string error),"Create an actual isolated formula-test character: "+error);
        FormulaRequire(creation.TrySetInitialWeapon(slot,CharacterCreationOfflineService.SwordInitialWeaponType,out error),"Persist its original initial weapon: "+error);
        var owner=new GameObject("ActualFormulaCommerceRuntime");formulaRuntime=owner.AddComponent<CommerceFeatureRuntime>();formulaRuntime.PersistentRoot=saves;formulaRuntime.OpenProfile(slot);
        var product=formulaRuntime.Catalog.Data.vouchers.OrderBy(row=>formulaRuntime.Catalog.MoneyCost(row.moneyCostId).currencyCost).First();
        var purchase=formulaRuntime.Purchase(formulaRuntime.Quote("voucher",product.id,0),CommercePaymentMethod.CashConfirmation);
        FormulaRequire(purchase.Code==CommerceTransactionCode.Applied&&formulaRuntime.CurrentCashRechargeValue>0,"Use an actual successful saved cash order as the formula input");
        string path=new Zjcs.Offline.State.ProfileSlotCatalog(saves).GetProgressPath(slot),saved=File.ReadAllText(path);
        yield return OpenFormula(formulaRuntime.CurrentCashRechargeValue);Capture("rebate-formula-saved-cash-native.png");yield return CloseFormula();
        FormulaRequire(File.ReadAllText(path)==saved,"Opening and closing the formula cannot change cash, inventory or claim records");
        long cash=formulaRuntime.CurrentCashRechargeValue;formulaRuntime.CloseProfile();formulaRuntime.OpenProfile(slot);
        FormulaRequire(formulaRuntime.CurrentCashRechargeValue==cash,"Cold reopen restores the actual cash used by the formula");
        yield return OpenFormula(formulaRuntime.CurrentCashRechargeValue);yield return CloseFormula();
        FormulaRequire(File.ReadAllText(path)==saved&&errors==0,"Repeated native openings release their resources without save changes or Unity errors");
        formulaRuntime.CloseProfile();Object.Destroy(owner);HomeCurrencyWindowsNativeValidation.FormulaFinished=true;
    }
}
