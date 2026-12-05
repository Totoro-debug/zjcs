using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;

public static partial class HomeCurrencyWindowsNativeValidation
{
    internal static int RebateItemsChecks;
    internal static bool RebateItemsFinished;
    static partial void AdditionalResult(ref string message)
    {
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"rebate-items-result.json"),
            new JObject{{"passed",RebateItemsFinished},{"checks",RebateItemsChecks},
                {"scope","The original direct rebate ItemDetailDialog path with actual selected item definitions, sprites, source proof and saved player. General appearance-factory pages, reward panels, rebate page/entry and Player remain pending."}}.ToString());
        message="REBATE_ITEMS_NATIVE_PASSED: "+RebateItemsChecks;
    }
}

public sealed partial class HomeCurrencyWindowsNativeRunner
{
    partial void SelectAdditionalExercise(ref IEnumerator exercise)=>exercise=ExerciseRebateItems();
    void RebateItemRequire(bool value,string message)
    {Require(value,message);Debug.Log("REBATE_ITEMS_CHECK("+(++HomeCurrencyWindowsNativeValidation.RebateItemsChecks)+"): "+message);}
    IEnumerator ExerciseRebateItems()
    {
        InitializeExchangeProfile();
        string saved=File.ReadAllText(slots.GetProgressPath(profileSlot));
        var data=JObject.Parse(Resources.Load<TextAsset>("HomeAirship/Rebate/rebate-item-details").text);
        var texts=data["Texts"].ToDictionary(row=>(string)row["Key"],row=>(string)row["Value"]);
        var images=Resources.Load<OfflineProfessionImageCatalog>("HomeAirship/Rebate/RebateItemImages");
        RebateItemRequire(images&&images.Entries.All(row=>row.Asset),"Every selected original item and quality sprite is bound");
        var loader=new OfflineProfessionImageResourceLoader(images);
        var detailType=Type.GetType("Zjcs.Presentation.Home.OfflineNativeItemDetails, Zjcs.Presentation.Home",true);
        var ownerType=Type.GetType("Zjcs.Presentation.Home.OfflineNativeItemDetailWindows, Zjcs.Presentation.Home",true);
        var owner=Activator.CreateInstance(ownerType,BindingFlags.Instance|BindingFlags.NonPublic,null,new object[]{windows},null);
        var instantiate=ownerType.GetMethod("Instantiate",BindingFlags.Instance|BindingFlags.NonPublic);
        Func<GameObject,Transform,GameObject> create=(prefab,parent)=>(GameObject)instantiate.Invoke(owner,new object[]{prefab,parent});
        var details=(IItemDetailBindings)Activator.CreateInstance(detailType,BindingFlags.Instance|BindingFlags.NonPublic,null,
            new object[]{"HomeAirship/Rebate/rebate-item-details",this,loader,create,(Action<GameObject>)windows.Close,(Func<string,string>)assets.Text,null},null);
        var open=ownerType.GetMethod("TryOpen",BindingFlags.Instance|BindingFlags.NonPublic);
        foreach(int id in new[]{16,36000,36100,36000})
        {
            GameObject initialized=null;
            RebateItemRequire((bool)open.Invoke(owner,new object[]{details,id,null,0L,(Action<GameObject>)(root=>initialized=root)}),
                "The shared original detail owner accepts the complete verified source set: "+id);
            var dialog=canvas.GetComponentsInChildren<ItemDetailDialog>(true).Single();
            yield return Open(dialog.gameObject);
            RebateItemRequire(initialized==dialog.gameObject&&dialog.GetComponentsInChildren<MonoBehaviour>(true).All(value=>value),
                "All original components resolve and initialization follows activation: "+id);
            var definition=details.Detail(id);
            RebateItemRequire(dialog.ItemInfo.ClassId==id&&dialog.NameText.Text==texts[definition.NameKey],"Original item name and identity: "+id);
            RebateItemRequire(dialog.DescText.Text==texts[definition.DescriptionKey]&&dialog.FuncDescText.Text==texts[definition.FunctionDescriptionKey],
                "Exact original description and function text: "+id);
            RebateItemRequire(dialog.TypeText.Text==texts[definition.TypeKey]&&dialog.QualityText.Text==texts["Quality."+definition.Info.Quality],
                "Original type and quality text: "+id);
            RebateItemRequire(dialog.ItemImage.sprite==details.LoadSprite(definition.Info.Icon)&&dialog.ItemImage.sprite.texture&&dialog.QualityBg.sprite,
                "Actual selected item sprite and native quality background render: "+id);
            RebateItemRequire(details.Sources(id).Count==0&&!dialog.ItemSourceObj.activeSelf,
                "The proven empty original sources preserve the native hidden source section: "+id);
            bool count=definition.Info.CanOverlap&&definition.ShowPlayerItemCount;
            RebateItemRequire(dialog.ItemCountGo.activeSelf==count&&(!count||dialog.ItemCountText.Text.Contains(GetItemAmount(id).ToString())),
                "Original count visibility and actual saved inventory quantity: "+id);
            Capture("rebate-item-"+id+"-native.png");
            var mask=canvas.GetComponentsInChildren<WorldWindowBlurMask>().Single(value=>value.AttachWindow==popup);
            yield return new WaitForSeconds(.52f);Click(mask.Button,new Vector2(16,16));yield return WaitClosed();
            RebateItemRequire(windows.WindowCount==0&&subscribers==0&&File.ReadAllText(slots.GetProgressPath(profileSlot))==saved,
                "Native close releases player observers and leaves the actual save unchanged: "+id);
        }
        ((IDisposable)owner).Dispose();profilePlayer.Dispose();profilePlayer=null;
        RebateItemRequire(errors==0,"Repeated direct native rebate item details produce no runtime errors");
        HomeCurrencyWindowsNativeValidation.RebateItemsFinished=true;
    }
}
