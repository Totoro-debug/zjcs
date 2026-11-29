using System.Linq;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasurePanelUI;
using Zjcs.Official.WorldUI;

// Import and serialized-reference checks only. Full-window play remains a separate flow.
public static partial class TreasurePanelRowsNativeValidation
{
    private static void CheckOriginalWindowImport()
    {
        var root=Resources.Load<GameObject>("Treasure/NativeWindow/TreasurePanel");
        Require(root&&root.GetComponentsInChildren<Component>(true).All(component=>component),"The entire official window imports without missing scripts.");
        Require(root.GetComponent<TreasurePanel>()&&root.GetComponent<TreasurePanelTreasureContent>(),"Both original window owners remain on the authored root.");
        Require(root.GetComponentsInChildren<ITreasureTab>(true).Length==3,"Overview, elements and fragments retain their real controllers.");
        var content=root.GetComponent<TreasurePanelTreasureContent>();
        var tabs=Field<MonoDictionary<TreasureTabCatalog,WorldTabItem>>(content,"mTabItemDict");
        var dots=Field<MonoDictionary<TreasureTabCatalog,TipDotNodeLinker>>(content,"mTipDotLinkersDict");
        Require(tabs.Count==7&&tabs.All(row=>row.Value&&row.Value.GetComponent<TreasureCatalogToggle>().Catalog==row.Key),"Every source catalog dictionary entry retains its exact tab component and enum value.");
        Require(dots.Count==5&&dots.All(row=>row.Value),"All elemental graph linkers survive dictionary deserialization.");
        foreach(var composite in root.GetComponentsInChildren<ProfessionRedDotMultiItem>(true))
            Require(composite.myItems.Count>0&&composite.myItems.All(item=>item),"Composite indicators resolve their actual typed child components.");
        var element=Field<TreasureElementTab>(content,"mElementTab");
        Require(element&&element==root.GetComponentInChildren<TreasureElementTab>(true),"The collection owner refers to its authored element controller.");
        Require(element.MultiLayerItemPanel.DefaultItemSet&&element.MultiLayerItemPanel.LoopScroll.DefaultPrefabSource.Prefabs.Contains(element.MultiLayerItemPanel.DefaultItemSet.gameObject),"Recursive prefab roots and component references retain distinct file IDs.");
        Require(root.GetComponentsInChildren<AchievementPanelWithTypes>(true).Length==1,"The original achievement page is retained.");
        var assets=Resources.Load<Zjcs.Offline.TreasureUI.OfflineTreasureSlotsAssets>("Treasure/NativeWindow/OfflineTreasureWindowAssets");
        Require(assets&&new[]{"treasure_summary_title","treasure_piece_title"}.All(key=>assets.Texts.Any(row=>row.Key==key&&!string.IsNullOrEmpty(row.Value))),"Runtime-assigned overview and fragment headings retain their original localized text.");
    }
}
