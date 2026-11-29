using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.Home;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.HomeDecorationUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.HomeDecorationUI;
using Zjcs.Official.HomeUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomeCamera;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeHudUI;

// Real isolated character/home files; this verifies the window's data boundary,
// not the visible native window, icons, camera, or scene actors.
public static class HomeDecorationSessionValidation
{
    sealed class Item : IProfessionItemInfo
    {
        public int ClassId { get; set; }
        public string Icon => null;
        public string IconEffect => null;
        public Quality Quality => Quality.White;
        public bool CanOverlap => false;
        public object GetFakeIcon() => null;
    }
    sealed class Presentation : IOfflineHomeDecorationPresentation
    {
        public int Saved, Previews;
        public bool HasFurniture(EFurniture furniture) => furniture == EFurniture.Bed;
        public void Preview(HomeSkinPreviewData data) { Previews++; }
        public void SelectionSaved() { Saved++; }
        public void SystemMessage(string key) { }
    }
    sealed class Mark : IHomeDecorationItemNewMark
    {
        public readonly List<string> Phases;
        public readonly HashSet<int> Items = new HashSet<int>();
        readonly string name;
        public Mark(string name, List<string> phases) { this.name = name; Phases = phases; }
        public void BeforeNewItemUpdate() { Items.Clear(); Phases.Add(name + ":before"); }
        public void OnNewItemUpdate(IProfessionItemData item) { Items.Add(item.Info.ClassId); Phases.Add(name + ":item"); }
        public void AfterNewItemUpdate() { Phases.Add(name + ":after"); }
    }
    sealed class Scene : IOfflineHomeDecorationScene
    {
        public readonly List<string> Calls = new List<string>();
        public DragControllerBase CurrentDragController => null;
        public HomeViewControlConfig ViewControlConfig => Resources.Load<HomeViewControlConfig>("Home/Decoration/HomeViewControlConfig");
        public bool BloomEnabled => false;
        public bool HasFurniture(EFurniture furniture) => furniture == EFurniture.Bed;
        public void Preview(HomeSkinPreviewData data) => Calls.Add("preview:" + data.ItemId + ":" + data.IsReset);
        public void SelectionSaved() => Calls.Add("saved");
        public void SystemMessage(string key) => Calls.Add(key);
        public void ForceExecuteBehaviour(string behaviour, HomeCharacterType kind, int id, bool finish)
            => Calls.Add(behaviour + ":" + kind + ":" + id + ":" + finish);
        public void SetHomeSceneUIActive(bool active) => Calls.Add("scene:" + active);
        public void SetActiveUIVisible(UIBase owner, bool visible) => Calls.Add("hud:" + visible);
        public void SetShowTipDot(bool show) => Calls.Add("tip:" + show);
        public long BlockGameObjectInput() { Calls.Add("block"); return 782; }
        public void UnblockInput(long id) => Calls.Add("unblock:" + id);
        public bool IsFunctionLimit(FunctionType type) => type == FunctionType.HomeEnvironmentSkin;
        public void CloseWindow(GameObject owner) => Calls.Add("close:" + owner.name);
    }
    static int checks;
    static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
        checks++;
    }
    static OfflineHomeIncomeSession OpenHome(ProfileSlotCatalog slots, string slot) => OfflineHomeIncomeSession.Open(
        slots, slot, new[] { new OfflineHomeIncomeDefinition { HangUpId = 1, OutputItemId = 50,
            Rule = new HangUpIncomeRule { LevelNum = 1, MaxStoreHours = 36 } } },
        new Dictionary<int, long>(), new HashSet<int>(), Array.Empty<OfflineHomeRandomRewardDefinition>(), 1000000);
    public static void Run()
    {
        try {
            string project = Environment.GetEnvironmentVariable("ZJCS_DECORATION_PROJECT");
            string output = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_DECORATION_OUTPUT"));
            Require(Path.GetFullPath(Application.dataPath).Equals(Path.Combine(Path.GetFullPath(project), "Assets"),
                StringComparison.OrdinalIgnoreCase) && output.StartsWith(Path.GetFullPath("D:/Desktop/zjcs/output/validation") +
                Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase), "Only the owning isolated project/save root");
            var tables = OfficialCurrentHomeRuleAssetCatalog.LoadDefault();
            var catalog = new OfflineHomeDecorationCatalog(tables, id => new Item { ClassId = id });
            var rules = OfficialHomeRules.LoadDefault();
            var slots = new ProfileSlotCatalog(Path.Combine(output, "saves"));
            string slot = slots.CreateSlot();
            var profile = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
            var home = OpenHome(slots, slot);
            var presentation = new Presentation();
            var service = new OfflineHomeDecorationContentServices(catalog, profile, home, rules, presentation);
            Require(rules.Data.furnitureSkins.Length == 66 && rules.Data.themeSkins.Length == 19 &&
                rules.Data.environmentSkins.Length == 3 && rules.Data.furnitureSkins.Any(row => row.skinItemId == 4270),
                "Selection uses the same complete current rules as the native catalog");
            int theme = Convert.ToInt32(tables.Rows("home_theme_skin").First(row => !(bool)row["IsDefault"])["SkinItemId"]);
            int environment = Convert.ToInt32(tables.Rows("home_environment_skin").First(row => !(bool)row["IsDefault"])["SkinItemId"]);
            var bed = catalog.FurnitureParser.GetDefaultSkin(EFurniture.Bed);
            Require(service.GetCurFurnitureSkinId(EFurniture.Bed) == bed.SkinItemId && home.SkinOf(0, (int)EFurniture.Bed) == null,
                "Default lookup does not create a saved selection");
            int success = 0;
            service.EquipFurnitureSkin(4270, () => success++);
            service.EquipHomeTheme(theme, () => success++);
            service.EquipHomeEnvironment(environment, () => success++);
            service.EquipFurnitureSkin(-1, () => success++);
            Require(success == 0 && presentation.Saved == 0 && home.SkinOf(0, (int)catalog.FurnitureParser.Get(4270).Type) == null,
                "Invalid/unowned non-default selections neither save nor call success");
            service.EquipFurnitureSkin(bed.SkinItemId, () => {
                Require(OpenHome(slots, slot).SkinOf(0, (int)EFurniture.Bed)?.SkinItemId == bed.SkinItemId,
                    "Success follows the actual persisted home transaction"); success++;
            });
            Require(success == 1 && presentation.Saved == 1, "A default selection requires no invented inventory grant");
            var phases = new List<string>();
            var first = new Mark("first", phases); var second = new Mark("second", phases);
            service.Register(first); service.LateUpdate(); phases.Clear();
            var changes = new List<int>();
            service.OnItemCountUpdate += (item, before, source) => {
                Require(before == 0 && item.Count == 1 && source == null, "Inventory event carries previous count and live item");
                changes.Add(item.Info.ClassId);
            };
            var writer = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
            writer.ApplyInventoryTransaction("decoration:test-grant", save => {
                foreach (int id in new[] { 4266, 4270, theme, environment })
                    save.Player.Inventory.Add(new OfflineItemStack { ItemId = id, Count = 1 });
            });
            service.Synchronize();
            Require(changes.OrderBy(id => id).SequenceEqual(new[] { 4266, 4270, theme, environment }.OrderBy(id => id)),
                "A committed inventory change in another reader reaches the existing window");
            service.Register(second);
            Require(phases.Count == 0, "New item notifications wait for the original LateUpdate phase");
            service.LateUpdate();
            Require(first.Items.SetEquals(changes) && second.Items.SetEquals(changes) &&
                phases.Take(2).All(value => value.EndsWith(":before")) && phases.Skip(2).Take(phases.Count - 4).All(value => value.EndsWith(":item")) &&
                phases.Skip(phases.Count - 2).All(value => value.EndsWith(":after")),
                "All marks receive before/item/after phases with shared session membership");
            Require(service.CanShowNewMark(catalog.GetItemInfo(4270)) && !service.CanShowNewMark(bed.ItemInfo),
                "Original wearable eligibility excludes defaults from new item marks");
            Require(service.FindItemsById(4270).Single().Count == 1 && !service.FindItemsById(bed.SkinItemId).Any() &&
                service.FindItemsByItemType(HomeDecorationItemType.FurnitureSkin).Count() == 2,
                "Owned lists follow the actual bag without synthesizing default groups");
            service.EquipFurnitureSkin(4266, () => success++);
            service.EquipFurnitureSkin(4270, () => success++);
            service.EquipHomeTheme(theme, () => success++);
            service.EquipHomeEnvironment(environment, () => success++);
            var restored = OpenHome(slots, slot);
            Require(success == 5 && presentation.Saved == 5 &&
                restored.SkinOf(0, (int)catalog.FurnitureParser.Get(4270).Type)?.SkinItemId == 4270 &&
                restored.SkinOf(1, (int)catalog.ThemeParser.Get(theme).Type)?.SkinItemId == theme &&
                restored.SkinOf(2, (int)catalog.EnvironmentParser.Get(environment).Type)?.SkinItemId == environment,
                "All three selection families and both newer furniture IDs survive disk reopen");
            var files = Directory.GetFiles(Path.Combine(output, "saves"), "*", SearchOption.AllDirectories)
                .ToDictionary(path => path, File.ReadAllBytes);
            service.PublishPreview(new HomeSkinPreviewData { ItemId = 4266 });
            service.PublishPreview(new HomeSkinPreviewData { ItemId = 4266, IsReset = true });
            Require(presentation.Previews == 2 && files.All(pair => File.ReadAllBytes(pair.Key).SequenceEqual(pair.Value)) &&
                Directory.GetFiles(Path.Combine(output, "saves"), "*", SearchOption.AllDirectories).Length == files.Count,
                "Preview/reset only notify the host and do not touch any save or backup");
            service.RemoveNewItem(service.FindItemsById(4270).Single());
            service.LateUpdate();
            Require(!first.Items.Contains(4270) && !second.Items.Contains(4270) && !profile.IsNewSessionItem(4270),
                "Acknowledgement updates the shared player-session mark ledger");
            phases.Clear(); service.RemoveNewItem(service.FindItemsById(4270).Single()); service.LateUpdate();
            Require(phases.Count == 0, "Acknowledging an already removed item remains an original no-op");
            service.UnRegister(first); phases.Clear();
            service.RemoveNewItem(service.FindItemsById(theme).Single()); service.LateUpdate();
            Require(phases.All(value => value.StartsWith("second:")), "Unregistered controls stop receiving mark callbacks");
            service.Dispose();
            Require(profile.IsNewSessionItem(4266), "Closing the decoration scope preserves other session marks");
            bool disposed = false; try { service.Synchronize(); } catch (ObjectDisposedException) { disposed = true; }
            Require(disposed, "A closed service rejects further synchronization");
            var scene = new Scene();
            var panelServices = new OfflineHomeDecorationPanelServices(catalog, slots, slot, profile, home, rules, scene);
            Require(panelServices.ViewControlConfig && !panelServices.BloomEnabled && panelServices.CurrentDragController == null
                && panelServices.IsFunctionLimit(FunctionType.HomeEnvironmentSkin) && !panelServices.IsFunctionLimit(FunctionType.HomeFurnitureSkin),
                "Panel configuration and category access come from its owning scene");
            panelServices.ForceExecuteBehaviour("PlayerReset", HomeCharacterType.Player, 3, true);
            panelServices.SetHomeSceneUIActive(false); panelServices.SetActiveUIVisible(null, false); panelServices.SetShowTipDot(false);
            panelServices.UnblockInput(panelServices.BlockGameObjectInput());
            var owner = new GameObject("NativeDecorationOwner"); panelServices.CloseWindow(owner); UnityEngine.Object.DestroyImmediate(owner);
            Require(scene.Calls.SequenceEqual(new[] { "PlayerReset:Player:3:True", "scene:False", "hud:False", "tip:False", "block", "unblock:782", "close:NativeDecorationOwner" }),
                "Panel operations preserve actor arguments, visibility calls and the exact input token");
            int events = 0;
            panelServices.OnItemCountUpdate += (item, before, source) => { Require(item.Info.ClassId == 4243 && before == 0 && item.Count == 1,
                "Scene scope reloads the committed bag before dispatching its item event"); events++; };
            writer.ApplyInventoryTransaction("decoration:panel-notification", save => save.Player.Inventory.Add(new OfflineItemStack { ItemId = 4243, Count = 1 }));
            Require(events == 0 && panelServices.GetItemAmount(4243) == 0, "Commit notifications defer reload to the window frame");
            panelServices.LateUpdate(); panelServices.LateUpdate();
            Require(events == 1 && panelServices.GetItemAmount(4243) == 1, "One committed change synchronizes once without per-frame disk reload");
            panelServices.Dispose(); panelServices.Dispose();
            writer.ApplyInventoryTransaction("decoration:closed-panel-notification", save => save.Player.Inventory.Add(new OfflineItemStack { ItemId = 4244, Count = 1 }));
            Require(events == 1 && panelServices.GetItemAmount(4244) == 0, "Closed panel releases its durable-change subscription");
            Debug.Log("HOME_DECORATION_SESSION_CHECKS=" + checks);
            Debug.Log("HOME_DECORATION_SESSION_PASSED"); EditorApplication.Exit(0);
        } catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
    }
}
