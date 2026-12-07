using System;
using System.Collections;
using System.Linq;
using System.Reflection;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.TreasureUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasureDetailUI;
using Zjcs.Official.TreasurePanelUI;
using Zjcs.Official.TreasurePromoteUI;
using Zjcs.Official.WorldUI;

public static partial class TreasureDetailNativeValidation
{
    static IEnumerator CheckWorkbench(ProfileSlotCatalog profiles,string slot,int ordinary,bool closeScene=true)
    {
        var rules=OfflineTreasureCatalog.Load();
        var config=new OfflineTreasureDetailConfiguration(OfflineTreasureDetailAssets.LoadDefault().Configuration);
        var needed=new OfflineTreasureCostRules(rules,id=>config.GetItem(id).Quality).GetUpgradeMaterials(ordinary,0,1);
        Require(home.Profile.ApplyInventoryTransaction("workbench:original-fees",next=>{
            foreach(var fee in needed) {
                var row=next.Player.Inventory.FirstOrDefault(item=>item.ItemId==fee.Key);
                if(row==null)next.Player.Inventory.Add(new OfflineItemStack{ItemId=fee.Key,Count=fee.Value+5});
                else row.Count=Math.Max(row.Count,fee.Value+5);
            }
        }).IsApplied,"Fund the isolated actual role with the original star-upgrade costs.");
        var originalSound=OfficialWwiseEvent.Host;
        // Exercise the formal building router and scene composition, with no
        // test-created window context, service substitute or language manager.
        typeof(Zjcs.Presentation.Home.HomeFeatureRuntime).GetMethod("OpenTreasurePanelFromHome",BindingFlags.Instance|BindingFlags.NonPublic)
            .Invoke(home,null);
        yield return new WaitForSeconds(1.5f);
        var collection=home.GetComponent<OfflineTreasureWindowView>();
        Require(collection&&collection.Window&&collection.Window.State==WorldPopupWindow.EState.Show,"Formal workbench entry opens the full original collection window.");
        Require(ReferenceEquals(originalSound,OfficialWwiseEvent.Host),"Scene treasure feedback preserves the shared application sound host.");
        yield return Capture("19-workbench-entry");
        var tabs=Field<MonoDictionary<TreasureTabCatalog,WorldTabItem>>(collection.Collection,"mTabItemDict");
        foreach(var key in new[]{TreasureTabCatalog.Wind,TreasureTabCatalog.Piece,TreasureTabCatalog.Summary}) {
            ClickFamilyTab(tabs[key]);yield return new WaitForSeconds(.7f);
            Require(Field<TreasureTabCatalog>(collection.Collection,"mCurrentCatalog")==key,"Real scene collection catalog responds to pointer: "+key);
            Require(errors==0,"Switching the actual collection catalog produces no Unity errors: "+key);
        }
        var catalog=Newtonsoft.Json.Linq.JObject.Parse(Resources.Load<TextAsset>("Treasure/treasure-panel-catalog").text);
        int element=(int)catalog["Items"].Single(item=>(int)item["ClassId"]==ordinary)["ElementType"];
        var ownedCatalog=Enum.GetValues(typeof(TreasureTabCatalog)).Cast<TreasureTabCatalog>()
            .Single(key=>(int)key.ToElementType()==element);
        ClickFamilyTab(tabs[ownedCatalog]);yield return new WaitForSeconds(.7f);
        Require(Field<TreasureTabCatalog>(collection.Collection,"mCurrentCatalog")==ownedCatalog,
            "Return to the owned treasure's configured element before opening its actual icon.");
        var row=collection.Content.GetComponentsInChildren<ItemIcon>(true).First(icon=>icon.gameObject.activeInHierarchy&&icon.myInfo?.ClassId==ordinary);
        Click(row.GetComponent<Button>());yield return new WaitForSeconds(.7f);
        if(home.Profile.Save.Player.CharacterProperties.Treasures.Single(item=>item.ClassId==ordinary).Active
            && !home.GetComponents<OfflineTreasureDetailWindowView>().Any(view=>view.Panel)) {
            Click(row.GetComponent<Button>());yield return new WaitForSeconds(1.2f);
        }
        var detail=home.GetComponents<OfflineTreasureDetailWindowView>().Single(view=>view.Panel);
        Require(detail.Window.State==WorldPopupWindow.EState.Show&&detail.Panel,"The actual collection icon opens its native detail through the real family.");
        yield return Capture("20-workbench-detail");
        if(!home.Profile.Save.Player.CharacterProperties.Treasures.Single(item=>item.ClassId==ordinary).Active) {
            Click(Field<Zjcs.Official.HomeCurrencyWindowsUI.PlayerCostMoneyContent>(detail.Panel,"mActivateContent").Btn);
            yield return new WaitForSeconds(1.2f);
            Require(home.Profile.Save.Player.CharacterProperties.Treasures.Single(item=>item.ClassId==ordinary).Active,"The actual native activation commits before closing its detail.");
            row=collection.Content.GetComponentsInChildren<ItemIcon>(true).First(icon=>icon.gameObject.activeInHierarchy&&icon.myInfo?.ClassId==ordinary);
            Click(row.Button);yield return new WaitForSeconds(1.2f);
            detail=home.GetComponents<OfflineTreasureDetailWindowView>().Single(view=>view.Panel);
        }
        Click(Field<Button>(detail.Panel,"mTrainOpBtn"));yield return new WaitForSeconds(1.2f);
        var child=home.GetComponents<OfflineTreasurePromoteWindowView>().Single(view=>view.Panel);
        Require(child.Window.State==WorldPopupWindow.EState.Show,"Formal detail training opens the actual cultivation child.");
        yield return Capture("21-workbench-training");
        ClickFamilyTab(Field<WorldTabGroup>(child.Panel,"mToggleGroup").GetTabItem(1));yield return new WaitForSeconds(.7f);
        var services=(OfflineTreasurePromoteServices)child.Services;
        services.GetUpgradeMaterials(ordinary,true,services.CanUseCommonMaterial(ordinary),out var fees);
        var counts=fees.Where(row=>row.Key>0).ToDictionary(row=>row.Key,row=>home.Profile.InventoryCount(row.Key));
        Require(services.CanUpgrade(ordinary,fees,services.AutoMergeWhenLevelUp)==0,"The funded real role satisfies the original star-upgrade predicate.");
        Click(Field<Button>(Field<TreasureUpgradePanel>(child.Panel,"mTreasureUpgradePanel"),"mUpgradeBtn"));yield return new WaitForSeconds(.7f);
        Require(home.Profile.Save.Player.CharacterProperties.Treasures.Single(item=>item.ClassId==ordinary).Star==1,"The formal workbench cultivation child commits the actual star upgrade.");
        foreach(var fee in fees.Where(row=>row.Key>0))Require(home.Profile.InventoryCount(fee.Key)==counts[fee.Key]-fee.Value,"The formal workbench debits the exact original upgrade fee.");
        yield return Capture("22-workbench-upgraded");
        child.Close();collection.Close();yield return new WaitForSeconds(1.2f);
        var windows=Field<OfflineHomeCurrencyWindows>(home.Hud,"nativeCurrencyWindows");
        Require(windows.WindowCount==0,"Formal family closes its masks and original hide animations.");
        home.Hud.ShowTreasure();yield return new WaitForSeconds(1.2f);
        Require(collection.Window&&collection.Window.State==WorldPopupWindow.EState.Show,"The same scene owner reopens the original collection.");
        if(closeScene) {
            home.Close();home=null;yield return new WaitForSeconds(.5f);
            Require(!collection,"Closing the city releases its native treasure owner after all windows drain.");
        }
        var cold=OfflineMainlineProgressSession.OpenCharacter(profiles,slot);
        Require(cold.Save.Player.CharacterProperties.Treasures.Any(item=>item.ClassId==ordinary&&item.Active&&item.Star==1),"Formal window lifetime preserves the actual role's treasure state.");
    }
}
