using System;
using System.Collections;
using System.IO;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.TreasureUI;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasureDetailUI;
using Zjcs.Official.TreasurePromoteUI;
using Zjcs.Official.TreasureProperties;
using Zjcs.Official.WorldUI;
using Object=UnityEngine.Object;

public static partial class TreasureDetailNativeValidation
{
    private static IEnumerator PieceReady(OfflineTreasureDetailWindowView view)
    {
        float end=Time.realtimeSinceStartup+30;
        while((!view.Window||view.Window.State!=WorldPopupWindow.EState.Show)&&Time.realtimeSinceStartup<end)yield return null;
        Require(view.PiecePanel&&view.Window.State==WorldPopupWindow.EState.Show,"Complete original fragment dialog finishes its actual show animation.");
        yield return null;
    }
    private static IEnumerator PieceClose(OfflineTreasureDetailWindowView view,OfflineHomeCurrencyWindows windows)
    {
        view.Close();float end=Time.realtimeSinceStartup+15;
        while(view.Content&&Time.realtimeSinceStartup<end)yield return null;
        Require(!view.Content&&windows.WindowCount==0,"Original fragment hide animation releases its actual content and mask.");
        Object.Destroy(view);yield return null;
    }
    private static IEnumerator AfterPieceFrame(Action action){yield return null;action();}
    private static IEnumerator CheckPieceDialogs(OfflineMainlineProgressSession profile,ProfileSlotCatalog profiles,string slot,
        OfflineTreasureCatalog rules,OfflineTreasurePropertyCatalog tables,OfflineTreasureDetailConfiguration config,
        OfflineTreasureTipService tips,OfflineTreasureSlotService slots,OfflineTreasureIconServices icons,
        OfflineHomeCurrencyWindows windows,OfflineHomeCurrencyWindowBindings common,
        Func<OfflineTreasureDetailWindowView,OfflineTreasureDetailWindowContext> createContext,int ordinary,string saveFile)
    {
        int selected=rules.Treasures.First(row=>tables.GetTreasure(row.ClassId).Effect is TreasureEffectNone
            &&!profile.Save.Player.Inventory.Any(item=>item.ItemId==row.ClassId)
            &&config.GetItem(row.ClassId).Quality==3).ClassId;
        int piece=tips.Cultivation.GetPieceIdByTreasureId(selected),failures=0;
        var topBar=Field<OfficialHomeTopBarAssetCatalog>(home.Hud,"nativeCurrencyCatalog");
        using var pieces=new OfflineTreasurePieceDialogServices(tips.Cultivation,rules,config,profile,icons,topBar.ItemId(PlayerItemType.Money),result=>failures++);
        var merge=pieces.GetMergeRule((Zjcs.Official.ProfessionUI.Quality)config.GetItem(selected).Quality);
        Require(merge.PieceCount>1,"Use the actual multi-fragment merge requirement.");
        Require(profile.ApplyInventoryTransaction("fragment-window:seed",next=>{
            void Set(int id,long count){var row=next.Player.Inventory.FirstOrDefault(item=>item.ItemId==id);
                if(row==null)next.Player.Inventory.Add(new OfflineItemStack{ItemId=id,Count=count});else row.Count=count;}
            Set(piece,merge.PieceCount-1);
            foreach(var material in merge.Materials)Set(material.Key,Math.Max(profile.InventoryCount(material.Key),material.Value+100));
        }).IsApplied,"Persist isolated source fragments and native merge-currency budget.");
        icons.Synchronize();
        OfflineTreasureDetailWindowContext Context(OfflineTreasureDetailWindowView value){var ctx=createContext(value);ctx.Pieces=pieces;return ctx;}
        OfflineTreasureDetailWindowView New()=>common.Canvas.gameObject.AddComponent<OfflineTreasureDetailWindowView>();
        var view=New();byte[] before=File.ReadAllBytes(saveFile);
        view.OpenPiece(Context(view),piece);yield return PieceReady(view);
        foreach(var node in view.Content.GetComponentsInChildren<Transform>(true))
            Require(UnityEditor.GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject)==0,"Original fragment hierarchy has no missing script: "+node.name);
        Require(!view.PiecePanel.TrainBtn.gameObject.activeInHierarchy&&!view.PiecePanel.ActivateCost.gameObject.activeInHierarchy,
            "Original default fragment preview retains hidden operation controls.");
        yield return Capture("06-piece-readonly");yield return PieceClose(view,windows);
        Require(File.ReadAllBytes(saveFile).SequenceEqual(before),"Fragment preview, property query and closing cannot rewrite the actual role.");
        view=New();view.OpenPiece(Context(view),icons.GetItemById(piece),true);yield return PieceReady(view);
        Require(view.PiecePanel.ActivateCost.gameObject.activeInHierarchy&&!view.PiecePanel.TrainBtn.gameObject.activeInHierarchy,
            "Actual unowned treasure selects the original merge state.");
        Require(Math.Abs(view.PiecePanel.MergeProgress.value-(float)(merge.PieceCount-1)/merge.PieceCount)<.00001f,
            "Actual rendered progress uses the exact source fragment ratio.");
        yield return Capture("07-piece-merge-insufficient");
        Require(profile.ApplyInventoryTransaction("fragment-window:fund",next=>next.Player.Inventory.Single(row=>row.ItemId==piece).Count=merge.PieceCount+3).IsApplied,
            "Persist the actual added fragment stack.");
        icons.Synchronize();yield return null;
        Require(view.PiecePanel.MergeProgress.value==1&&view.PiecePanel.MergeCount.Text.Contains((merge.PieceCount+3).ToString()),
            "Original data-bound fragment dialog observes the real item count notification.");
        yield return Capture("08-piece-merge-ready");
        before=File.ReadAllBytes(saveFile);byte[] backup=File.ReadAllBytes(saveFile+".bak");
        Directory.CreateDirectory(saveFile+".tmp");
        try {
            Click(view.PiecePanel.ActivateCost.Btn);yield return null;
            Require(failures==1&&view.Content&&view.Window.State==WorldPopupWindow.EState.Show
                &&!profile.Save.Player.Inventory.Any(row=>row.ItemId==selected),"Failed native merge cannot create the treasure or execute its successful-close callback.");
            Require(File.ReadAllBytes(saveFile).SequenceEqual(before)&&File.ReadAllBytes(saveFile+".bak").SequenceEqual(backup),
                "Native fragment merge failure preserves the primary and backup.");
        }
        finally {Directory.Delete(saveFile+".tmp");}
        int automatic=0;
        using(var auto=new OfflineTreasureAutoSetup(tips.Cultivation,slots,action=>home.StartCoroutine(AfterPieceFrame(action)))) {
            auto.OnCompleted+=(id,index,result)=>{Require(id==selected&&result.IsApplied,"Source post-merge automatic slot request commits.");automatic++;};
            Click(view.PiecePanel.ActivateCost.Btn);float end=Time.realtimeSinceStartup+15;
            while((view.Content||automatic==0)&&Time.realtimeSinceStartup<end)yield return null;
            Require(!view.Content&&automatic==1&&tips.Cultivation.GetItemById(selected).State.Active&&slots.Snapshot().IsTreasureInSlot(selected),
                "Actual native merge activates, closes with animation and performs the original next-frame slot setup.");
        }
        Require(profile.InventoryCount(piece)==3&&failures==1,"Native merge debits the exact original fragment count once after retry.");
        Object.Destroy(view);yield return null;
        int ordinaryPiece=tips.Cultivation.GetPieceIdByTreasureId(ordinary);
        view=New();view.OpenPiece(Context(view),ordinaryPiece,true);yield return PieceReady(view);
        Require(view.PiecePanel.TrainBtn.gameObject.activeInHierarchy&&!view.PiecePanel.ActivateCost.gameObject.activeInHierarchy,
            "An actually owned treasure selects the original rank-up view and training button.");
        yield return Capture("09-piece-training");Click(view.PiecePanel.TrainBtn);yield return null;
        Require(view.Content,"Original fragment training navigation leaves the originating detail open.");
        yield return PieceClose(view,windows);
        Require(profile.ApplyInventoryTransaction("fragment-window:max",next=>next.Player.CharacterProperties.Treasures.Single(row=>row.ClassId==ordinary).Star=pieces.GetMaxStar(ordinary)).IsApplied,
            "Seed the exact source maximum star in the isolated role.");
        icons.Synchronize();view=New();view.OpenPiece(Context(view),ordinaryPiece,true);yield return PieceReady(view);
        Require((TreasurePieceDialog.TreasurePieceStatus)typeof(TreasurePieceDialog).GetMethod("GetCurrentStatus",
            System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic).Invoke(view.PiecePanel,null)==TreasurePieceDialog.TreasurePieceStatus.Max,
            "The actual saved maximum star selects the original maximum-state feedback.");
        yield return Capture("10-piece-max");yield return PieceClose(view,windows);
        var cold=OfflineMainlineProgressSession.OpenCharacter(profiles,slot);
        Require(cold.InventoryCount(piece)==3&&cold.Save.Player.CharacterProperties.Treasures.Single(row=>row.ClassId==selected).Active
            &&new OfflineTreasureSlotService(cold,OfflineTreasureSlotCatalog.LoadDefault()).Snapshot().IsTreasureInSlot(selected),
            "Cold role restore retains native fragment merge, activation and automatic slot setup.");
    }
}
