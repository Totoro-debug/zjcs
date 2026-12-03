using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Zjcs.Offline.HomeTaskUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.ItemSources;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;

public static partial class TreasureDetailNativeValidation
{
    static IEnumerator CheckWorkbenchMapHints(object owner,Transform parent,ProfileSlotCatalog profiles,string slot)
    {
        var maps=Field<OfflineItemSourceMapTables>(owner,"sourceMaps");
        var pool=Field<OfflineHomeTaskRewardIcons>(owner,"rewardPool");
        var location=maps.GetLocationInfos(1);
        Require(home.Profile.ApplyInventoryTransaction("map-hint:private",next=>
            next.World.ActivatedGoddessRegions.RemoveAll(row=>maps.MapIds.Contains(row.MapClassId))).IsApplied,
            "Prepare private source regions only in the isolated actual role.");
        var bridge=(OfflineHomeTaskRewardIcon)pool.GetIcon(1,parent);
        var icon=bridge.Native;
        icon.GetComponent<RectTransform>().anchoredPosition=new Vector2(210,120);
        icon.SetCenterHintContent(true);
        var refresh=typeof(ItemIcon).GetMethod("RefreshCenterHintUI",BindingFlags.Instance|BindingFlags.NonPublic);
        void Refresh(){icon.SetRequireCount(home.Profile.InventoryCount(1)+1000);refresh.Invoke(icon,null);}
        Refresh();yield return new WaitForSeconds(.3f);
        var hint=icon.GetAttachment<ItemIconAttachmentHint>(ItemIconAttachmentType.HintTip,autoActive:false);
        Require(hint&&!Field<GameObject>(hint,"HintObj").activeSelf,"The original icon has no available-source hint before a public region exists.");
        yield return Capture("28-workbench-map-source-private");
        int map=location.AreaDatas.First().MapClassId;
        var initialized=home.Profile.InitializeMap(map,maps.RegionIds(map));
        Require(initialized.IsApplied||initialized.Status==ProgressionResultStatus.Unchanged,"Initialize the actual full original region coverage for the source.");
        Require(home.Profile.ApplyInventoryTransaction("map-hint:progress",next=>{
            foreach(var region in next.World.Maps.Single(row=>row.MapClassId==map).Regions)region.Progress=10000;
        }).IsApplied,"Persist actual exploration without a goddess activation.");
        Refresh();yield return null;
        Require(!Field<GameObject>(hint,"HintObj").activeSelf,"Full exploration does not invent the original public-region condition.");
        int regionId=maps.GetByArea(map,location.AreaDatas.First().Areas.First()).Region;
        Require(home.Profile.ApplyInventoryTransaction("map-hint:goddess",next=>
            next.World.ActivatedGoddessRegions.Add(new OfflineMapRegionKey{MapClassId=map,Region=regionId})).IsApplied,
            "Commit the actual source region goddess activation.");
        Refresh();yield return new WaitForSeconds(.4f);
        Require(Field<GameObject>(hint,"HintObj").activeInHierarchy,
            "The original visible attachment follows the live committed map source.");
        var text=Field<WorldMultiLanguageText>(hint,"Text");
        Require(text.Text=="可获取","The original available-source hint is localized and rendered.");
        yield return Capture("28-workbench-map-source-public");
        string path=profiles.GetProgressPath(slot);byte[] before=File.ReadAllBytes(path);
        for(int index=0;index<8;index++)Refresh();
        Require(before.SequenceEqual(File.ReadAllBytes(path)),"Refreshing actual native source hints never writes the role.");
        var cold=OfflineMainlineProgressSession.OpenCharacter(profiles,slot);
        Require(cold.Save.World.ActivatedGoddessRegions.Any(row=>row.MapClassId==map&&row.Region==regionId),
            "The native hint's actual activation survives cold save restore.");
        pool.RecycleIcon(bridge);yield return null;
    }
}
