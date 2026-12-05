using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Commerce;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.PayRebatePayDetailUI;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.Commerce;

public static partial class HomeCurrencyWindowsNativeValidation
{
    internal static int PayDetailChecks;
    internal static bool PayDetailFinished;
    static partial void AdditionalResult(ref string message)
    {
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"rebate-paydetail-result.json"),
            new JObject{{"passed",PayDetailFinished},{"checks",PayDetailChecks},
                {"scope","Complete original payment-detail float, actual saved cash values, native corner placement and input/subscription lifetime. Introduction page, entry and Windows Player remain pending."}}.ToString());
        message="REBATE_PAYDETAIL_NATIVE_PASSED: "+PayDetailChecks;
    }
}

public sealed partial class HomeCurrencyWindowsNativeRunner
{
    sealed class PayDetailPointerLease:IDisposable
    {
        Action release;
        public PayDetailPointerLease(Action release){this.release=release;}
        public void Dispose(){var action=release;release=null;action?.Invoke();}
    }
    partial void SelectAdditionalExercise(ref IEnumerator exercise)=>exercise=ExercisePayDetail();
    void PayDetailRequire(bool value,string message)
    {Require(value,message);Debug.Log("REBATE_PAYDETAIL_CHECK("+(++HomeCurrencyWindowsNativeValidation.PayDetailChecks)+"): "+message);}
    IEnumerator ExercisePayDetail()
    {
        var texts=JObject.Parse(AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/HomeCurrencyWindowsNativeValidation/rebate-language.json").text)
            .Properties().ToDictionary(row=>row.Name,row=>(string)row.Value);
        Func<string,string> localize=key=>texts.TryGetValue(key,out string value)?value:key;
        var prefab=Resources.Load<GameObject>("HomeAirship/Rebate/TopUpRebatePayDetailDialog");
        PayDetailRequire(prefab,"The complete selected original payment detail is available");
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),saves=Path.Combine(work,"pay-detail-saves-"+Guid.NewGuid().ToString("N"));
        var creation=CharacterCreationOfflineService.OpenDefault(saves);string slot=creation.CreateSlot();var draft=creation.OpenDraft(slot);draft.name="原生充值明细";
        PayDetailRequire(creation.TryCreateCharacter(slot,draft,out string error),"Actual isolated character: "+error);
        var profiles=new ProfileSlotCatalog(saves);var selected=OfflineMainlineProgressSession.OpenCharacter(profiles,slot);
        var runtimeRoot=new GameObject("ActualPaymentDetailCash");var runtime=runtimeRoot.AddComponent<CommerceFeatureRuntime>();
        runtime.PersistentRoot=saves;runtime.OpenProfile(slot,selected);
        var pointers=new List<Action<Vector2>>();
        IDisposable Subscribe(Action<Vector2> action){pointers.Add(action);return new PayDetailPointerLease(()=>pointers.Remove(action));}
        var points=new[]{new Vector2(35,50),new Vector2(35,1030),new Vector2(573,50),new Vector2(573,1030)};
        for(int i=0;i<points.Length;i++)
        {
            if(i==1)
            {
                var product=runtime.Catalog.Data.vouchers.OrderBy(row=>runtime.Catalog.MoneyCost(row.moneyCostId).currencyCost).First();
                PayDetailRequire(runtime.Purchase(runtime.Quote("voucher",product.id,0),CommercePaymentMethod.CashConfirmation).Code==CommerceTransactionCode.Applied,
                    "An actual saved simulated cash order supplies the detail value");
            }
            long cash=runtime.CurrentCashRechargeValue;
            string saved=File.ReadAllText(profiles.GetProgressPath(slot));
            RectTransformUtility.ScreenPointToWorldPointInRectangle((RectTransform)canvas.transform,points[i],cameraUi,out var targetPoint);
            TopUpRebatePayDetailDialog dialog=null;
            Vector2 sourcePlacement=default;
            var root=windows.PopupWithoutMask(prefab,localize,window=>{
                dialog=window.GetComponent<TopUpRebatePayDetailDialog>();dialog.Bind(Subscribe,windows.Close,cameraUi);
                PayDetailRequire(pointers.Count==0,"Binding retains the original inactive-before-enable boundary");
            },_=>{
                var ownCanvas=Field<Canvas>(dialog,"mCanvas");var ownScaler=dialog.GetComponentInParent<UnityEngine.UI.CanvasScaler>();
                dialog.Init(0,cash,targetPoint);
                Vector2 screen=RectTransformUtility.WorldToScreenPoint(ownCanvas.worldCamera,targetPoint);
                RectTransformUtility.ScreenPointToLocalPointInRectangle((RectTransform)dialog.transform,screen,ownCanvas.worldCamera,out var position);
                var size=RebatePayDetailSourceReference.OriginalRectUtils.GetRealCanvasSize(ownCanvas,ownScaler,out float sourceScale);
                sourcePlacement=RebatePayDetailSourceReference.OriginalRectUtils.ClampRectPosInScreenByCorner(Field<RectTransform>(dialog,"mContentTransform"),position,size);
            });
            active=root;popup=root.GetComponent<WorldPopupWindow>();
            yield return new WaitUntil(()=>popup.State==WorldPopupWindow.EState.Show);yield return null;
            PayDetailRequire(root.GetComponentsInChildren<MonoBehaviour>(true).All(value=>value)&&pointers.Count==1,
                "All original components resolve with one scene pointer subscription");
            foreach(var pair in new[]{new KeyValuePair<string,long>("mPreviousPayStarTxt",0),new KeyValuePair<string,long>("mCurrentPayStarTxt",cash)})
            {
                var text=Field<WorldMultiLanguageText>(dialog,pair.Key);
                string key=(string)typeof(WorldMultiLanguageText).GetField("myKey",BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic).GetValue(text);
                PayDetailRequire(text.Text==string.Format(localize(key),pair.Value),"Native previous/current text uses the actual account values: "+pair.Key);
            }
            PayDetailRequire(!canvas.GetComponentsInChildren<WorldWindowBlurMask>(true).Any(mask=>mask.AttachWindow==popup),
                "The original anchored float does not add a blur mask");
            var content=Field<RectTransform>(dialog,"mContentTransform");var corners=new Vector3[4];content.GetWorldCorners(corners);
            var screenCorners=corners.Select(corner=>RectTransformUtility.WorldToScreenPoint(cameraUi,corner)).ToArray();
            Capture("rebate-paydetail-before-bounds-"+i+".png");
            PayDetailRequire(Vector2.Distance(content.anchoredPosition,sourcePlacement)<.001f,
                "Native corner placement matches the compiled unchanged official UIUtils method: "+i);
            bool within=screenCorners.All(point=>point.x>=-1&&point.x<=609&&point.y>=-1&&point.y<=1081);
            PayDetailRequire(i==1?!within:within,i==1?"Retain the original fourth branch's upward offset after checking lower space":"The other original corner branches remain inside the rendered screen");
            Vector2 inside=RectTransformUtility.WorldToScreenPoint(cameraUi,content.TransformPoint(content.rect.center));
            foreach(var action in pointers.ToArray())action(inside);
            yield return null;
            PayDetailRequire(root&&popup.State==WorldPopupWindow.EState.Show,"An inside scene pointer keeps the original float open");
            Capture("rebate-paydetail-"+i+"-native.png");
            foreach(var action in pointers.ToArray())action(new Vector2(4,4));
            yield return WaitClosed();
            PayDetailRequire(pointers.Count==0&&windows.WindowCount==0&&File.ReadAllText(profiles.GetProgressPath(slot))==saved,
                "Outside pointer closes the original float, releases input and preserves the actual save");
        }
        runtime.CloseProfile();UnityEngine.Object.Destroy(runtimeRoot);
        PayDetailRequire(errors==0,"Repeated native payment details produce no runtime errors");
        HomeCurrencyWindowsNativeValidation.PayDetailFinished=true;
    }
}
