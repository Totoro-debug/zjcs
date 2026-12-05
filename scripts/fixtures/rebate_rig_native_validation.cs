using System;
using System.Collections;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.Commerce;
using Zjcs.Presentation.Commerce;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Current=Zjcs.Official.CombatAppearance;

public static partial class HomeCurrencyWindowsNativeValidation
{
    internal static int RigChecks;
    internal static bool RigFinished;
    static partial void AdditionalResult(ref string message)
    {
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"rebate-rig-result.json"),
            new JObject{{"passed",RigFinished},{"checks",RigChecks},
                {"scope","Real saved male/female appearance and native animation sequence inside complete original rebate subtree. Page services, functions and entry are not accepted by this rig component check."}}.ToString());
        message="REBATE_RIG_NATIVE_PASSED: "+RigChecks;
    }
}

public sealed partial class HomeCurrencyWindowsNativeRunner
{
    partial void SelectAdditionalExercise(ref IEnumerator exercise)=>exercise=ExerciseRebateRig();
    void RigRequire(bool value,string message)
    { Require(value,message);Debug.Log("REBATE_RIG_CHECK("+(++HomeCurrencyWindowsNativeValidation.RigChecks)+"): "+message); }
    IEnumerator ExerciseRebateRig()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var texts=JObject.Parse(AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/HomeCurrencyWindowsNativeValidation/rebate-language.json").text)
            .Properties().ToDictionary(row=>row.Name,row=>(string)row.Value);
        LanguageManager.Initialize(new Language(texts));
        Func<string,string> text=key=>texts.TryGetValue(key,out string value)?value:key;
        var prefab=Resources.Load<GameObject>("HomeAirship/Rebate/PayRebateTakePanel");
        RigRequire(prefab,"Complete selected original rebate page is installed in the independent project");
        string saves=Path.Combine(work,"rebate-rig-saves-"+Guid.NewGuid().ToString("N"));
        var creation=CharacterCreationOfflineService.OpenDefault(saves);
        var slots=new ProfileSlotCatalog(saves);
        string Read(string path)=>File.ReadAllText(Path.Combine(Application.dataPath,"Official",path));
        var catalog=OfficialCharacterCatalog.Parse(Read("Character/character-progression.json"),Read("Character/item-time-limits.json"),
            Read("CharacterCreation/wardrobe.json"),Read("CharacterCreation/wardrobe-rules.json"),Read("Character/character-overview.json"));
        var resources=Resources.Load<ProfessionNativeSceneAppearanceResources>("Partners/appearance-resources");
        var config=ProfessionNativePortraitStudioResources.LoadDefault().AppearanceConfig;
        var tables=ProfessionAppearanceTables.Load(Resources.Load<TextAsset>("Combat/SceneAppearance/appearance-tables").text);
        var previousClip=ProfessionAppearanceSkinClipBindings.Current;
        using var clipScope=OfflineUiBindingModule.Register(canvas.transform,new OfflineUiBindings {
            SkinClip=new OfflineProfessionCurrentUiSkinClipBindings(previousClip)
        });
        foreach(var sex in new[]{Sex.Male,Sex.Female})
        {
            string slot=creation.CreateSlot();var draft=creation.OpenDraft(slot);
            draft.name=sex==Sex.Male?"原生男模型":"原生女模型";draft.body_type=sex==Sex.Male?"male":"female";
            RigRequire(creation.TryCreateCharacter(slot,draft,out string error),"Actual isolated "+sex+" character creation: "+error);
            RigRequire(creation.TrySetInitialWeapon(slot,sex==Sex.Male?200:201,out error),"Actual original initial weapon: "+error);
            var session=OfflineMainlineProgressSession.OpenCharacter(slots,slot);session.EnsureLocalActorIdentities();
            var character=new OfflineCharacterProgressionService(session,catalog);
            var sequences=new OfflineNativePlayerSequenceBindings(resources);
            var parts=new OfflineNativeUiPartBindings(config,tables.SpineSkinInfoParser,
                Resources.Load<OfflineProfessionImageCatalog>("HomeAirship/Rebate/preview-part-catalog"),
                Resources.Load<ProfessionNativeWeaponCatalog>("ProfessionUI/weapon-resources"),
                Resources.Load<ProfessionNativeWeaponTextureResources>("ProfessionUI/weapon-texture-resources"));
            var actors=new OfflinePartnerActorUiRuntime(session,character,OfficialPartnerAssetCatalog.LoadDefault(),
                new OfflineProfessionImageResourceLoader(assets.images),text,null,null,parts,sequences.CreatePose);
            parts.RegisterTextures();
            CheckRebatePageServices(actors,session,slot,saves,sex);
            Current.PlayerAnimationAppearance appearance=null;
            var root=windows.Popup(prefab,text,window=>{
                actors.BindTree(window);sequences.BindTree(window);
                appearance=window.GetComponentInChildren<Current.PlayerAnimationAppearance>(true);
            },_=>{});
            yield return Open(root);
            RigRequire(root.GetComponentsInChildren<MonoBehaviour>(true).All(value=>value),"All original page components resolve without stripping inactive descendants");
            var source=(AppearanceData)actors.PlayerAppearance.MainPlayer.AppearanceData;
            int profession=actors.PlayerAppearance.MainPlayer.Profession;
            RigRequire(actors.PlayerAppearance.MainPlayer.Sex==sex,"Original preview source is the actual saved "+sex+" character");
            var preview=OfflineProfessionAppearanceBindings.Clone(source);
            preview.SkinMap.Remove(SkinType.sWeapon);preview.AppendAppearanceDict.Remove(SkinType.sWeapon);preview.EquipSkinDict.Remove(EquipPos.SecondWeapon);
            int reward=sex==Sex.Male?36000:36100;preview.AppendAppearanceDict[SkinType.body]=reward;
            long id=session.Save.Player.CharacterProperties.LocalActorIdentities.PlayerId;
            appearance.RefreshAppearance(id,sex,profession,preview);
            yield return null;yield return new WaitForSeconds(.25f);
            var graphic=appearance.GetComponent<ProfessionNativeUiGraphic>();
            RigRequire(graphic&&graphic.State!=null&&graphic.State.Source==resources.Models.Single(row=>row.Sex==(sex==Sex.Male?"male":"female")).Asset.Data,
                "Original preview uses the actual current "+sex+" skeleton");
            var baseAppearance=OfflineProfessionAppearanceBindings.Clone(source);
            baseAppearance.SkinMap=source.SkinMap.Where(pair=>config.GetPlayerSkinType(pair.Key).BaseSkin).ToDictionary(pair=>pair.Key,pair=>pair.Value);
            var missing=actors.PlayerAppearance.GetSkinNames(baseAppearance).Where(name=>graphic.State.Source.SkinCatalog.FindSkin(name)==null).ToArray();
            RigRequire(missing.Length==0,"Actual saved base face/hair parts exist on the selected native rig: "+string.Join(",",missing));
            RigRequire(graphic.canvasRenderers.Count>0&&graphic.TexturesMultipleCanvasRenderers.Any(value=>value),"Actual original player parts build textured UI geometry");
            var weapon=root.GetComponentsInChildren<AppearanceSkeletonPart>(true).Single();
            var weaponGraphic=weapon.Skeleton.GetComponent<ProfessionNativeUiGraphic>();
            RigRequire(weaponGraphic&&weaponGraphic.AnimationNames.Length>0&&weaponGraphic.State!=null,
                "Original "+sex+" weapon part loads its exact shared skeleton and native animations");
            string saved=File.ReadAllText(slots.GetProgressPath(slot));
            var sequence=root.GetComponentInChildren<SkeletonGraphicAnimSequence>(true);
            string idle=appearance.AnimName,show=(sex==Sex.Male?"100":"200")+"/show_01";
            RigRequire(!string.IsNullOrEmpty(idle),"Original appearance rules select the actual idle animation");
            string ended=null;sequence.OnAnimEnd=name=>ended=name;
            sequence.PlaySequence(new System.Collections.Generic.List<AppearanceAnimData>{
                new AppearanceAnimData{AnimName=show,LoopTimes=1},
                new AppearanceAnimData{AnimName=idle,LoopTimes=-1}});
            // Validate completion using the actual graphic/sequence clock without real input.
            yield return new WaitForSeconds(new ProfessionNativeAnimationChannels(graphic.State.Source,show,true).Duration+.2f);
            RigRequire(ended==show&&graphic.AnimationState.GetCurrent(0).Animation.Name==idle,"Native player preview sequence completes and returns to its original idle through the shared bridge");
            RigRequire(!ReferenceEquals(preview,source)&&!source.AppendAppearanceDict.ContainsKey(SkinType.body),"Reward preview never equips or modifies the saved player appearance");
            Capture("rebate-rig-"+sex.ToString().ToLowerInvariant()+"-native.png");
            Click(root.GetComponentsInChildren<CloseWindowBtn>(true).Single().myButton);yield return WaitClosed();
            parts.Dispose();actors.Dispose();sequences.Dispose();
            RigRequire(windows.WindowCount==0&&File.ReadAllText(slots.GetProgressPath(slot))==saved,"Native hide releases the original preview while leaving the real profile unchanged");
        }
        RigRequire(errors==0,"Original appearance, native animation sequence and cleanup produce no runtime errors");
        HomeCurrencyWindowsNativeValidation.RigFinished=true;
    }
    void CheckRebatePageServices(OfflinePartnerActorUiRuntime actors,OfflineMainlineProgressSession profile,string slot,string saves,Sex sex)
    {
        var owner=new GameObject("ActualRebatePageRuntime");
        var runtime=owner.AddComponent<CommerceFeatureRuntime>();runtime.PersistentRoot=saves;runtime.OpenProfile(slot,profile);
        int opens=0,received=0,fallthrough=0,unavailable=0;long formula=-1;int item=0;
        var services=new CommercePayRebateTakeServices(runtime,actors,_=>null,_=>opens++,(_,value)=>formula=value,
            (_,value)=>item=value,_=>opens++,(_,__)=>null,_=>{},profile);
        services.Unavailable+=()=>unavailable++;
        services.RefreshSavedData();
        RigRequire(services.IsAvailable&&services.PlayerId==actors.PlayerAppearance.MainPlayer.Id&&services.Sex==sex,
            "Rebate service binds commerce and appearance to the same actual profile");
        services.PopupFormula(null,801);services.PopupAppearanceItem(null,services.AppearanceItemId(sex));
        RigRequire(formula==801&&item==(sex==Sex.Male?36000:36100),"Native formula/item callbacks retain original arguments and configured reward sex");
        var product=runtime.Catalog.Data.vouchers.OrderBy(row=>runtime.Catalog.MoneyCost(row.moneyCostId).currencyCost).First();
        RigRequire(runtime.Purchase(runtime.Quote("voucher",product.id,0),CommercePaymentMethod.CashConfirmation).Code==CommerceTransactionCode.Applied,
            "Actual saved cash order supplies page-service test data");
        services.RefreshSavedData();
        RigRequire(services.CashRechargeValue==runtime.CurrentCashRechargeValue&&services.CashRechargeValue>0,"Page reads refreshed real cash ledger");
        var take=runtime.ClaimCashRebate();
        RigRequire(take.Code==CommerceTransactionCode.Applied,"Actual durable difference claim supplies the award notification");
        var subscription=services.SubscribeAwards(award=>{received++;return true;});
        using var later=services.SubscribeAwards(award=>{fallthrough++;return false;});
        services.NotifyAward(take);
        RigRequire(received==1&&fallthrough==0,"Consumed native rebate award stops propagation");
        subscription.Dispose();services.NotifyAward(runtime.ClaimCashRebate());
        RigRequire(received==1&&fallthrough==0,"Unchanged claim cannot publish rewards again");
        runtime.CloseProfile();runtime.OpenProfile(slot,profile);
        RigRequire(!services.IsAvailable&&unavailable==1,"Reopening even the same slot invalidates the old page session once");
        bool rejected=false;try{services.PopupConfirmation(null);}catch(InvalidOperationException){rejected=true;}
        services.NotifyAward(take);
        RigRequire(rejected&&opens==0&&received==1&&fallthrough==0&&unavailable==1,"Stale page cannot open confirmation or publish an award into another session");
        runtime.CloseProfile();UnityEngine.Object.Destroy(owner);
    }
}
