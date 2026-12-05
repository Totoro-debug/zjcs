using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Commerce;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.HomeCartWindowsUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.Commerce;

public static partial class HomeCurrencyWindowsNativeValidation
{
    internal static int AwardChecks;
    internal static bool AwardFinished;
    static partial void AdditionalResult(ref string message)
    {
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"rebate-award-result.json"),
            new JObject{{"passed",AwardFinished},{"checks",AwardChecks},
                {"scope","Current shared original award root/item, native delay/visibility/close, exact source merge oracle and committed local voucher rewards. Appearance icon factory, full take/confirmation chain, airship entry and Windows Player remain pending."}}.ToString());
        message="REBATE_AWARD_NATIVE_PASSED: "+AwardChecks;
    }
}
public sealed partial class HomeCurrencyWindowsNativeRunner
{
    partial void SelectAdditionalExercise(ref IEnumerator exercise)=>exercise=ExerciseAward();
    void AwardRequire(bool value,string message)
    {Require(value,message);Debug.Log("REBATE_AWARD_CHECK("+(++HomeCurrencyWindowsNativeValidation.AwardChecks)+"): "+message);}
    static Type AwardType(string name)=>Type.GetType("Zjcs.Presentation.Home."+name+", Zjcs.Presentation.Home",true);
    static void AwardSet(object owner,string name,object value)=>owner.GetType().GetField(name,BindingFlags.Instance|BindingFlags.NonPublic).SetValue(owner,value);
    static AwardData AwardCopy(AwardData row)=>new AwardData{Catalog=row.Catalog,Index=row.Index,AwardId=row.AwardId,
        Amount=row.Amount,OverflowCount=row.OverflowCount,Agiotage=row.Agiotage,AddItemType=row.AddItemType,
        IsOutputAddition=row.IsOutputAddition,IsOnlyShow=row.IsOnlyShow};
    static string AwardSnapshot(List<AwardData> values)=>new JArray(values.Select(row=>new JObject{
        {"id",row.AwardId},{"index",row.Index},{"amount",row.Amount},{"overflow",row.OverflowCount},
        {"agio",row.Agiotage},{"add",(int)row.AddItemType},{"output",row.IsOutputAddition},{"show",row.IsOnlyShow}})).ToString();
    IEnumerator ExerciseAward()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),saves=Path.Combine(work,"award-saves-"+Guid.NewGuid().ToString("N"));
        var originalPanel=Resources.Load<GameObject>("HomeAirship/Rebate/AwardPanel");
        var originalMesh=originalPanel.GetComponentInChildren<UIMesh>(true).Mesh;
        AwardRequire(originalMesh&&originalMesh.vertexCount==4&&originalMesh.GetIndices(0).Length==6&&
            originalMesh.HasVertexAttribute(UnityEngine.Rendering.VertexAttribute.Position)&&originalMesh.HasVertexAttribute(UnityEngine.Rendering.VertexAttribute.TexCoord0),
            "Imported original award mesh retains its verified four vertices, six indices and original UV stream before rendering");
        var creation=CharacterCreationOfflineService.OpenDefault(saves);string slot=creation.CreateSlot();var draft=creation.OpenDraft(slot);draft.name="原生返利奖励";
        AwardRequire(creation.TryCreateCharacter(slot,draft,out string error),"Actual isolated character: "+error);
        var profiles=new ProfileSlotCatalog(saves);var selected=OfflineMainlineProgressSession.OpenCharacter(profiles,slot);
        profile=selected;slots=profiles;profileSlot=slot;profilePlayer=new Zjcs.Offline.HomeUI.OfflineHomeCurrencyPlayer(selected);
        var commerceRoot=new GameObject("ActualAwardCommerce");var runtime=commerceRoot.AddComponent<CommerceFeatureRuntime>();runtime.PersistentRoot=saves;runtime.OpenProfile(slot,selected);
        var homeRoot=new GameObject("ActualSavedAwardOwner");homeRoot.SetActive(false);var home=homeRoot.AddComponent(AwardType("HomeFeatureRuntime"));
        AwardSet(home,"profile",selected);AwardSet(home,"slotId",slot);AwardSet(home,"savesRoot",saves);
        var rulesType=Type.GetType("Zjcs.Offline.Home.OfficialHomeRules, Zjcs.Offline.Home",true);
        AwardSet(home,"rules",rulesType.GetMethod("LoadDefault").Invoke(null,null));
        int soundsBefore=sounds;Action<AudioClip,GameObject> post=(clip,emitter)=>{Require(clip&&emitter,"Actual award sound");Post(clip,emitter);};
        var images=Resources.Load<OfflineProfessionImageCatalog>("HomeAirship/Rebate/RebateItemImages");
        object icons=Activator.CreateInstance(AwardType("OfflineHomeBedAwards"),new object[]{home,canvas,post,new[]{16,36000,36100},images});
        var itemServices=(IHomeAwardItemServices)icons;var catalog=(IHomeAwardCatalog)icons;
        Func<string,string> text=(Func<string,string>)Delegate.CreateDelegate(typeof(Func<string,string>),icons,"Text");
        var detailWindowsType=AwardType("OfflineNativeItemDetailWindows");
        object detailWindows=Activator.CreateInstance(detailWindowsType,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic,null,new object[]{windows},null);
        Func<GameObject,Transform,GameObject> instantiateDetail=(prefab,parent)=>(GameObject)detailWindowsType.GetMethod("Instantiate",BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic).Invoke(detailWindows,new object[]{prefab,parent});
        object details=Activator.CreateInstance(AwardType("OfflineNativeItemDetails"),BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic,null,new object[]{
            "HomeAirship/Rebate/rebate-item-details",(IProfessionItemIconContext)icons,
            new OfflineProfessionImageResourceLoader(images),instantiateDetail,(Action<GameObject>)windows.Close,text,null},null);
        Action<IProfessionItemInfo,IWindowOperator,long,Action<GameObject>> openDetail=(info,caller,required,callback)=>{
            Require(info.ClassId==16,"Selected original voucher factory branch");
            Require((bool)detailWindowsType.GetMethod("TryOpen",BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic).Invoke(detailWindows,new object[]{details,info.ClassId,caller,required,callback}),"Actual original voucher detail has no unbound source");
        };
        icons.GetType().GetProperty("OpenItemDetail").SetValue(icons,openDetail);
        var parser=JObject.Parse(Resources.Load<TextAsset>("HomeAirship/Rebate/rebate-item-details").text);
        var use=parser["Items"].ToDictionary(row=>(int)row["ClassId"],row=>(bool)row["ShowUseDetail"]);
        var services=(IHomeAwardPanelServices)Activator.CreateInstance(AwardType("OfflineHomeAwardPanelServices"),new object[]{
            (Func<bool>)(()=>runtime.IsOpen&&runtime.OwnsProfile(selected)),itemServices,
            (Func<int,bool>)Delegate.CreateDelegate(typeof(Func<int,bool>),icons,"IsIgnoreShowAward"),
            (Func<int,bool>)(id=>use[id]),(Action<GameObject>)(_=>{throw new InvalidOperationException("Selected rewards have no use action");}),
            (Action<GameObject>)windows.Close});
        object owner=Activator.CreateInstance(AwardType("OfflineHomeAwardPanel"),new object[]{windows,services,text});
        CurrentAwardSourceReference.Parsers.Instance.ItemInfoParser.Catalog=catalog;
        var reference=new CurrentAwardSourceReference.OriginalFormula();
        var sample=new List<AwardData>{
            new AwardData{Catalog=catalog,AwardId=16,Amount=7,OverflowCount=2},
            new AwardData{Catalog=catalog,AwardId=36000,Amount=1},
            new AwardData{Catalog=catalog,AwardId=16,Amount=11,IsOutputAddition=true},
            new AwardData{Catalog=catalog,AwardId=16,Amount=-2},
            new AwardData{Catalog=catalog,AwardId=36100,Amount=1},
            new AwardData{Catalog=catalog,AwardId=16,Amount=0,Index=3},
            new AwardData{Catalog=catalog,AwardId=16,Amount=5,Agiotage=2},
            new AwardData{Catalog=catalog,AwardId=16,Amount=4,IsOnlyShow=true},
            new AwardData{Catalog=catalog,AwardId=36000,Amount=1}};
        for(int shift=0;shift<sample.Count;shift++){
            var rows=sample.Skip(shift).Concat(sample.Take(shift)).ToList();
            var actual=rows.Select(AwardCopy).ToList();var expected=rows.Select(AwardCopy).ToList();
            services.MergeAwardData(actual);reference.MergeAward(expected);
            AwardRequire(AwardSnapshot(actual)==AwardSnapshot(expected),"Shared merge matches unchanged current original order, quantities and metadata for rotation "+shift);
        }
        string saved;
        for(int round=0;round<3;round++){
            var product=runtime.Catalog.Data.vouchers.OrderBy(row=>runtime.Catalog.MoneyCost(row.moneyCostId).currencyCost).First();
            AwardRequire(runtime.Purchase(runtime.Quote("voucher",product.id,0),CommercePaymentMethod.CashConfirmation).Code==CommerceTransactionCode.Applied,"Actual cash purchase commits before presentation");
            var receipt=runtime.ClaimCashRebate();AwardRequire(receipt.Code==CommerceTransactionCode.Applied&&receipt.Rewards.Keys.SequenceEqual(new[]{16}),"Actual below-threshold cash difference produces the selected native voucher receipt");
            profilePlayer.SynchronizeCommittedPlayer();saved=File.ReadAllText(profiles.GetProgressPath(slot));
            var rows=receipt.Rewards.Select(row=>new AwardData{Catalog=catalog,AwardId=row.Key,Amount=row.Value}).ToList();
            var root=(GameObject)AwardType("OfflineHomeAwardPanel").GetMethod("Show").Invoke(owner,new object[]{rows,null,null});
            active=root;popup=root.GetComponent<WorldPopupWindow>();var panel=root.GetComponent<AwardPanel>();
            AwardRequire(root.GetComponentsInChildren<MonoBehaviour>(true).All(value=>value),"Complete authored award root has no missing components");
            AwardRequire(!Field<bool>(panel,"mCanClose"),"Original award close guard starts disabled");
            yield return new WaitUntil(()=>popup.State==WorldPopupWindow.EState.Show);
            if(!Field<bool>(panel,"mCanClose")){
                Click(Field<Button>(panel,"mCloseBtn"),new Vector2(16,16));yield return null;
                AwardRequire(root,"Actual native early close input respects the original reveal guard");
            }
            var content=Field<AwardContent>(panel,"mAwardContent");
            yield return new WaitUntil(()=>content.ShowItemState==AwardContent.ShowItemStateType.ShowFinished);
            AwardRequire(root.GetComponentsInChildren<AwardPanelItem>().Length==rows.Count,"Original loop instantiates and reveals its authored item template");
            var icon=root.GetComponentsInChildren<HomeAwardIcon>().Single();
            AwardRequire(icon.ItemIcon&&icon.ItemIcon.myInfo.ClassId==16,"Actual receipt creates the native voucher icon through the shared real icon owner");
            AwardRequire(Field<List<AwardData>>(content,"mAwardList").Single().Amount==receipt.Rewards[16],"Native award content preserves the committed voucher difference");
            Capture("rebate-award-voucher-"+round+"-native.png");
            var rect=(RectTransform)icon.ItemIcon.transform;
            var input=new PointerEventData(events){position=RectTransformUtility.WorldToScreenPoint(cameraUi,rect.TransformPoint(rect.rect.center)),button=PointerEventData.InputButton.Left};
            var hits=new List<RaycastResult>();events.RaycastAll(input,hits);
            AwardRequire(hits.Count>0&&hits[0].gameObject.GetComponentInParent<ItemIcon>()==icon.ItemIcon,"Actual reward icon receives the first native pointer hit");
            var click=ExecuteEvents.GetEventHandler<IPointerClickHandler>(hits[0].gameObject);input.pointerCurrentRaycast=hits[0];
            ExecuteEvents.Execute(click,input,ExecuteEvents.pointerDownHandler);ExecuteEvents.Execute(click,input,ExecuteEvents.pointerUpHandler);ExecuteEvents.Execute(click,input,ExecuteEvents.pointerClickHandler);
            yield return null;
            var detail=canvas.GetComponentsInChildren<ItemDetailDialog>().Single();var detailPopup=detail.GetComponent<WorldPopupWindow>();
            yield return new WaitUntil(()=>detailPopup.State==WorldPopupWindow.EState.Show);
            AwardRequire(windows.WindowCount==2&&detail.ItemInfo.ClassId==16,"Committed native reward icon opens the actual original voucher detail above the award");
            var mask=canvas.GetComponentsInChildren<WorldWindowBlurMask>().Single(value=>value.AttachWindow==detailPopup);
            yield return new WaitForSeconds(.52f);Click(mask.Button,new Vector2(16,16));yield return new WaitUntil(()=>!detail);
            AwardRequire(windows.WindowCount==1,"Original voucher detail returns to its still-live award window");
            yield return new WaitUntil(()=>Field<bool>(panel,"mCanClose"));Click(Field<Button>(panel,"mCloseBtn"),new Vector2(16,16));
            yield return new WaitUntil(()=>!root);
            AwardRequire(windows.WindowCount==0&&File.ReadAllText(profiles.GetProgressPath(slot))==saved,"Original close releases the complete window without re-awarding or writing the actual save");
        }
        ((IDisposable)owner).Dispose();yield return null;
        AwardRequire((bool)AwardType("OfflineHomeAwardPanel").GetProperty("Released").GetValue(owner),"Shared award owner releases every native root before the icon owner");
        ((IDisposable)detailWindows).Dispose();((IDisposable)icons).Dispose();profilePlayer.Dispose();profilePlayer=null;
        runtime.CloseProfile();UnityEngine.Object.Destroy(commerceRoot);UnityEngine.Object.Destroy(homeRoot);yield return null;
        AwardRequire(sounds>soundsBefore&&errors==0,"Current shared native panel repeats without runtime errors and retains its original sounds");
        HomeCurrencyWindowsNativeValidation.AwardFinished=true;
    }
}
