using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Commerce;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.PayInfoTableUI;
using Zjcs.Official.PayRebateUI;
using Zjcs.Official.PayRebatePageUI;
using Zjcs.Official.PayRebatePayDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Presentation.Commerce;

public static partial class HomeCurrencyWindowsNativeValidation
{
    internal static int IntroductionChecks;
    internal static bool IntroductionFinished;
    static partial void AdditionalResult(ref string message)
    {
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"rebate-introduction-result.json"),
            new JObject{{"passed",IntroductionFinished},{"checks",IntroductionChecks},
                {"scope","Complete original introduction, actual male/female saved preview, cash/appearance thresholds and real native rule/formula/item/payment-detail children. Airship unlock/entry, take-page awards and Windows Player remain pending."}}.ToString());
        message="REBATE_INTRODUCTION_NATIVE_PASSED: "+IntroductionChecks;
    }
}
public sealed partial class HomeCurrencyWindowsNativeRunner
{
    sealed class IntroductionPointerLease:IDisposable
    {
        Action release;public IntroductionPointerLease(Action release){this.release=release;}
        public void Dispose(){var action=release;release=null;action?.Invoke();}
    }
    partial void SelectAdditionalExercise(ref IEnumerator exercise)=>exercise=ExerciseIntroduction();
    void IntroductionRequire(bool value,string message)
    {Require(value,message);Debug.Log("REBATE_INTRODUCTION_CHECK("+(++HomeCurrencyWindowsNativeValidation.IntroductionChecks)+"): "+message);}
    IEnumerator IntroductionShown(GameObject root)
    {
        active=root;popup=root.GetComponent<WorldPopupWindow>();
        yield return new WaitUntil(()=>popup.State==WorldPopupWindow.EState.Show);yield return null;
    }
    IEnumerator CloseIntroductionChild(GameObject root)
    {
        var window=root.GetComponent<WorldPopupWindow>();
        var mask=canvas.GetComponentsInChildren<WorldWindowBlurMask>().Single(value=>value.AttachWindow==window);
        yield return new WaitForSeconds(.52f);Click(mask.Button,new Vector2(16,16));
        yield return new WaitUntil(()=>!root);
        IntroductionRequire(windows.WindowCount==1,"Original child closes back to its live introduction owner");
    }
    IEnumerator ExerciseIntroduction()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),saves=Path.Combine(work,"introduction-saves-"+Guid.NewGuid().ToString("N"));
        var creation=CharacterCreationOfflineService.OpenDefault(saves);var profiles=new ProfileSlotCatalog(saves);
        string Read(string path)=>File.ReadAllText(Path.Combine(Application.dataPath,"Official",path));
        var catalog=OfficialCharacterCatalog.Parse(Read("Character/character-progression.json"),Read("Character/item-time-limits.json"),
            Read("CharacterCreation/wardrobe.json"),Read("CharacterCreation/wardrobe-rules.json"),Read("Character/character-overview.json"));
        var resources=Resources.Load<ProfessionNativeSceneAppearanceResources>("Partners/appearance-resources");
        var config=ProfessionNativePortraitStudioResources.LoadDefault().AppearanceConfig;
        var tables=ProfessionAppearanceTables.Load(Resources.Load<TextAsset>("Combat/SceneAppearance/appearance-tables").text);
        var allTexts=new Dictionary<string,string>();
        foreach(string path in new[]{"pay-rebate-introduction-texts","pay-rebate-formula-texts","pay-info-table-texts","pay-rebate-pay-detail-texts"})
            foreach(var row in JObject.Parse(Resources.Load<TextAsset>("HomeAirship/Rebate/"+path).text).Properties())allTexts[row.Name]=(string)row.Value;
        Func<string,string> text=key=>allTexts.TryGetValue(key,out string value)?value:assets.Text(key);
        LanguageManager.Initialize(new Language(allTexts));
        var previousClip=ProfessionAppearanceSkinClipBindings.Current;
        using var clipScope=OfflineUiBindingModule.Register(canvas.transform,new OfflineUiBindings{
            SkinClip=new OfflineProfessionCurrentUiSkinClipBindings(previousClip)});
        foreach(var sex in new[]{Sex.Male,Sex.Female})
        {
            string slot=creation.CreateSlot();var draft=creation.OpenDraft(slot);draft.name="原生返利介绍";draft.body_type=sex==Sex.Male?"male":"female";
            IntroductionRequire(creation.TryCreateCharacter(slot,draft,out string error),"Actual isolated "+sex+" creation: "+error);
            IntroductionRequire(creation.TrySetInitialWeapon(slot,sex==Sex.Male?200:201,out error),"Actual saved weapon: "+error);
            var selected=OfflineMainlineProgressSession.OpenCharacter(profiles,slot);selected.EnsureLocalActorIdentities();
            profile=selected;slots=profiles;profileSlot=slot;profilePlayer=new OfflineHomeCurrencyPlayer(selected);
            var character=new OfflineCharacterProgressionService(selected,catalog);
            var sequences=new OfflineNativePlayerSequenceBindings(resources);
            var parts=new OfflineNativeUiPartBindings(config,tables.SpineSkinInfoParser,
                Resources.Load<OfflineProfessionImageCatalog>("HomeAirship/Rebate/preview-part-catalog"),
                Resources.Load<ProfessionNativeWeaponCatalog>("ProfessionUI/weapon-resources"),
                Resources.Load<ProfessionNativeWeaponTextureResources>("ProfessionUI/weapon-texture-resources"));
            var actors=new OfflinePartnerActorUiRuntime(selected,character,OfficialPartnerAssetCatalog.LoadDefault(),
                new OfflineProfessionImageResourceLoader(assets.images),text,null,null,parts,sequences.CreatePose);parts.RegisterTextures();
            var runtimeRoot=new GameObject("ActualIntroductionCommerce");var runtime=runtimeRoot.AddComponent<CommerceFeatureRuntime>();runtime.PersistentRoot=saves;runtime.OpenProfile(slot,selected);
            var pointers=new List<Action<Vector2>>();
            IDisposable Subscribe(Action<Vector2> action){pointers.Add(action);return new IntroductionPointerLease(()=>pointers.Remove(action));}
            var ownerType=Type.GetType("Zjcs.Presentation.Home.OfflineHomePayRebateIntroduction, Zjcs.Presentation.Home",true);
            object owner=Activator.CreateInstance(ownerType,new object[]{runtime,selected,actors,sequences,windows,this,
                (Func<Action<Vector2>,IDisposable>)Subscribe,cameraUi,text,(Action<string>)(value=>{throw new InvalidOperationException(value);})});
            GameObject Show()=>(GameObject)ownerType.GetMethod("Show").Invoke(owner,null);
            int rounds=sex==Sex.Male?2:1;
            for(int round=0;round<rounds;round++)
            {
                if(round==1){
                    var product=runtime.Catalog.Data.vouchers.OrderByDescending(row=>runtime.Catalog.MoneyCost(row.moneyCostId).currencyCost).First();
                    while(runtime.CurrentCashRechargeValue<3600)
                        IntroductionRequire(runtime.Purchase(runtime.Quote("voucher",product.id,0),CommercePaymentMethod.CashConfirmation).Code==CommerceTransactionCode.Applied,"Actual successful cash order reaches the original appearance threshold");
                    profilePlayer.SynchronizeCommittedPlayer();
                }
                string saved=File.ReadAllText(profiles.GetProgressPath(slot));long cash=runtime.CurrentCashRechargeValue;
                var root=Show();yield return IntroductionShown(root);yield return new WaitForSeconds(.25f);
                var panel=root.GetComponent<TopUpRebatePanel>();
                IntroductionRequire(root.GetComponentsInChildren<MonoBehaviour>(true).All(value=>value),"Complete introduction scripts resolve, including inactive original descendants");
                IntroductionRequire(Field<CanvasGroup>(panel,"mCanvasGroup").alpha==1f,"Original asynchronous account callback restores the content after Init writes alpha zero");
                IntroductionRequire(!Field<WorldShowRemainTimeInfo>(panel,"mShowRemainTimeInfo").gameObject.activeSelf,"Permanent introduction retains the authored countdown node inactive");
                IntroductionRequire(Field<WorldMultiLanguageText>(panel,"mRuleText").Text.Contains("新增消费可再次补领")&&
                    Field<WorldMultiLanguageText>(panel,"mRuleText").Text.Contains("【原始活动说明】"),"Confirmed incremental/permanent local rules appear before the preserved original activity text");
                IntroductionRequire(Field<WorldMultiLanguageText>(panel,"mGainStarValueTxt").Text==cash.ToString()&&
                    Field<WorldMultiLanguageText>(panel,"mCanGetVoucherTxt").Text==OfflineCashRebateRules.LoadDefault().CurrentVoucher(cash).ToString(),"Introduction reads actual cash and the exact cumulative native voucher amount");
                bool unlocked=cash>=3600;
                IntroductionRequire(Field<GameObject>(panel,"mUnlockAwardUIRoot").activeSelf==unlocked&&Field<GameObject>(panel,"mLockAwardUIRoot").activeSelf!=unlocked,"Original locked/unlocked appearance branch follows actual saved cash");
                var graphic=root.GetComponentInChildren<ProfessionNativeUiGraphic>(true);
                IntroductionRequire(graphic&&graphic.canvasRenderers.Count>0,"Actual saved "+sex+" reward preview creates textured native geometry");
                Capture("rebate-introduction-"+sex+"-"+round+"-native.png");

                var scroll=Field<WorldMultiLanguageText>(panel,"mRuleText").GetComponentInParent<ScrollRect>();
                IntroductionRequire(scroll&&scroll.content.rect.height>scroll.viewport.rect.height,"Original full rule text retains its scrollable authored viewport");
                var scrollRect=(RectTransform)scroll.transform;
                var center=RectTransformUtility.WorldToScreenPoint(cameraUi,scrollRect.TransformPoint(scrollRect.rect.center));
                var drag=new PointerEventData(events){position=center,button=PointerEventData.InputButton.Left,
                    pointerPressRaycast=new RaycastResult{module=canvas.GetComponent<GraphicRaycaster>()}};
                var hits=new List<RaycastResult>();events.RaycastAll(drag,hits);
                IntroductionRequire(hits.Count>0&&ExecuteEvents.GetEventHandler<IDragHandler>(hits[0].gameObject)==scroll.gameObject,"Native rule viewport receives the first process-local drag input");
                ExecuteEvents.Execute(scroll.gameObject,drag,ExecuteEvents.initializePotentialDrag);
                ExecuteEvents.Execute(scroll.gameObject,drag,ExecuteEvents.beginDragHandler);
                drag.position=center+new Vector2(0,1800);drag.delta=new Vector2(0,1800);
                ExecuteEvents.Execute(scroll.gameObject,drag,ExecuteEvents.dragHandler);ExecuteEvents.Execute(scroll.gameObject,drag,ExecuteEvents.endDragHandler);
                yield return new WaitForSeconds(.8f);
                IntroductionRequire(scroll.verticalNormalizedPosition>=-.001f&&scroll.verticalNormalizedPosition<.05f,"Actual input scrolls the complete native rule text to its final notice");
                Capture("rebate-introduction-rules-bottom-"+sex+"-"+round+"-native.png");
                scroll.StopMovement();scroll.verticalNormalizedPosition=1f;yield return null;

                Click(Field<Button>(panel,"mOpenRebateDetailBtn"));yield return null;
                var table=canvas.GetComponentsInChildren<PayInfoTableDialog>(true).Single();yield return IntroductionShown(table.gameObject);
                IntroductionRequire(windows.WindowCount==2&&table.GetComponent<WorldPopupWindow>().Canvas.sortingOrder>root.GetComponent<WorldPopupWindow>().Canvas.sortingOrder,
                    "The actual native rule button opens its original child above its introduction owner");
                yield return CloseIntroductionChild(table.gameObject);

                active=root;popup=root.GetComponent<WorldPopupWindow>();Click(Field<Button>(panel,"mOpenRebateFormulaBtn"));yield return null;
                var formula=canvas.GetComponentsInChildren<TopUpRebateFormulaDialog>(true).Single();yield return IntroductionShown(formula.gameObject);
                IntroductionRequire(Field<WorldMultiLanguageText>(formula,"mFormulaText").Text==OfflineCashRebateRules.LoadDefault().CurrentFormula(cash),"The actual formula button passes the currently displayed real cash value");
                yield return CloseIntroductionChild(formula.gameObject);

                // The authored prefab binds mClickShowExtraEquip below UnlockRoot
                // and mUnlockShowExtraEquip below LockIcon; retain those bindings.
                active=root;popup=root.GetComponent<WorldPopupWindow>();Click(Field<Button>(panel,unlocked?"mClickShowExtraEquip":"mUnlockShowExtraEquip"));yield return null;
                var detail=canvas.GetComponentsInChildren<ItemDetailDialog>(true).Single();yield return IntroductionShown(detail.gameObject);
                IntroductionRequire(detail.ItemInfo.ClassId==(sex==Sex.Male?36000:36100)&&detail.ItemImage.sprite,"Actual native appearance button opens the correct original saved-sex item detail");
                yield return CloseIntroductionChild(detail.gameObject);

                active=root;popup=root.GetComponent<WorldPopupWindow>();Click(Field<Button>(panel,"mShowPayDetailBtn"));yield return null;
                var pay=canvas.GetComponentsInChildren<TopUpRebatePayDetailDialog>(true).Single();yield return IntroductionShown(pay.gameObject);
                IntroductionRequire(pointers.Count==1,"The actual native payment-detail button binds one live scene pointer subscription");
                var content=Field<RectTransform>(pay,"mContentTransform");var corners=new Vector3[4];content.GetWorldCorners(corners);
                IntroductionRequire(corners.Select(point=>RectTransformUtility.WorldToScreenPoint(cameraUi,point)).All(point=>point.x>=-1&&point.x<=609&&point.y>=-1&&point.y<=1081),"Original introduction-button position keeps its actual rendered payment detail inside the screen");
                Capture("rebate-introduction-paydetail-"+sex+"-"+round+"-native.png");
                foreach(var action in pointers.ToArray())action(new Vector2(16,16));yield return new WaitUntil(()=>!pay);
                IntroductionRequire(pointers.Count==0&&windows.WindowCount==1,"Original outside pointer returns to the introduction and releases its subscription");

                active=root;popup=root.GetComponent<WorldPopupWindow>();Click(root.GetComponentsInChildren<CloseWindowBtn>(true).Single().myButton);yield return new WaitUntil(()=>!root);
                IntroductionRequire(windows.WindowCount==0&&subscribers==0&&File.ReadAllText(profiles.GetProgressPath(slot))==saved,"Complete original introduction and children close without writing the actual save or retaining observers");
            }
            var stale=Show();yield return IntroductionShown(stale);
            runtime.CloseProfile();runtime.OpenProfile(slot,selected);ownerType.GetMethod("Tick").Invoke(owner,null);
            yield return new WaitUntil(()=>!stale);
            IntroductionRequire(windows.WindowCount==0,"Reopening the same actual slot invalidates and closes the old native introduction");
            var closingPage=Show();yield return IntroductionShown(closingPage);
            Click(Field<Button>(closingPage.GetComponent<TopUpRebatePanel>(),"mOpenRebateDetailBtn"));yield return null;
            var closingTable=canvas.GetComponentsInChildren<PayInfoTableDialog>(true).Single().gameObject;
            yield return IntroductionShown(closingTable);
            IntroductionRequire(windows.WindowCount==2,"Shared rebate group retains its live page and native rule child before disposal");
            ((IDisposable)owner).Dispose();((IDisposable)owner).Dispose();
            float closeDeadline=Time.time+5;
            while(!(bool)ownerType.GetProperty("Released").GetValue(owner)){
                Require(Time.time<closeDeadline,"Shared rebate group finishes native hide before release");yield return null;
            }
            yield return null;
            IntroductionRequire(!closingPage&&!closingTable&&windows.WindowCount==0&&subscribers==0,
                "Real introduction owner closes its active native children and releases every root before external appearance disposal");
            parts.Dispose();actors.Dispose();sequences.Dispose();profilePlayer.Dispose();profilePlayer=null;
            runtime.CloseProfile();UnityEngine.Object.Destroy(runtimeRoot);
        }
        IntroductionRequire(errors==0,"Complete saved introduction and native child interactions produce no runtime errors");
        HomeCurrencyWindowsNativeValidation.IntroductionFinished=true;
    }
}
