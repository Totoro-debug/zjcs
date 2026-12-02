using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using Cysharp.Threading.Tasks;
using TMPro;
using UnityEngine;
using Zjcs.Official.MainlandUI;
using Zjcs.Official.HomeCamera;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.HomeTipDots;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Offline.MainlandUI;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.HomeCamera;
using Zjcs.Offline.EquipmentUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Presentation.World;
using Zjcs.Offline.World;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeHudView
    {
        private NativeInitialMainland nativeMainland;
        internal MainlandPanel InitialMainlandPanel => nativeMainland?.Scene?.Panel;
        internal event Action<int> InitialMainlandMapSelected;
        private void OpenInitialMainland()
        {
            if (nativeMainland != null) return;
            nativeMainland = new NativeInitialMainland(this);
            homePanel.SetActive(false);
            nativeMainland.Scene.Show();
        }
        private void ReleaseInitialMainland()
        {
            nativeMainland?.Dispose(); nativeMainland = null;
            if (homePanel) homePanel.SetActive(true);
        }
        private sealed class NativeInitialMainland : IMainlandPanelServices, IMainlandMapServices,
            IMainlandWorldState, IMainlandAuxiliaryServices, IMainlandMatchServices, IMainlandAloneMapServices, IDisposable
        {
            private readonly HomeHudView view;
            private readonly OfflineMainlandSelectionData data;
            private readonly List<IDisposable> uiBindings = new List<IDisposable>();
            private readonly OfflinePartnerLocalizationService language;
            private readonly OfflineEquipmentImageResources images;
            private readonly BloomIntensityService bloom;
            private readonly UIBloomManager uiBloom;
            private readonly WorldMapNavigationEvents navigation = new WorldMapNavigationEvents();
            private readonly HashSet<MapSelectPanelItem> items = new HashSet<MapSelectPanelItem>();
            public OfflineMainlandNativeScene Scene { get; private set; }
            public NativeInitialMainland(HomeHudView view)
            {
                this.view = view; data = OfflineMainlandSelectionData.LoadDefault();
                view.host.EnsureInitialMainlandProgress(data);
                language = new OfflinePartnerLocalizationService(Resources.Load<TextAsset>("Mainland/texts"));
                var catalog = Resources.Load<OfflineProfessionImageCatalog>("Mainland/Images");
                if (!catalog) throw new InvalidOperationException("Original mainland image bindings are unavailable.");
                images = new OfflineEquipmentImageResources(new OfflineProfessionImageResourceLoader(catalog), view.GetBedAwards().Images);
                var settings = new HomeCameraSettingsStore(view.host.InitialMainlandSettingsPath);
                bloom = new BloomIntensityService(settings.Current, settings.Legacy, new HomeCameraDesktopDevice()); bloom.Initialize();
                uiBloom = new UIBloomManager(bloom);
                try
                {
                    uiBindings.Add(view.nativeCurrencyPlayer.RegisterCurrency(PlayerItemType.Food, data.FoodId, data.FoodHasAutoIncrease));
                    using (var food = images.LoadAsset<Sprite>(data.FoodAssetPath))
                    {
                        if (!food.Result) throw new InvalidOperationException("Original mainland food icon is unavailable.");
                        uiBindings.Add(view.nativeCurrencyCatalog.RegisterCurrencies(new[] {
                            new OfficialHomeTopBarAssetCatalog.Currency { type = PlayerItemType.Food, itemId = data.FoodId, icon = food.Result } }));
                    }
                    var assets = MainlandNativeAssets.LoadDefault();
                    var bindings = new OfflineMainlandNativeBindings {
                        Navigation = navigation, Panel = this, Maps = this, World = this,
                        Auxiliary = this, Match = this, Alone = this, UiBloom = uiBloom, Bloom = bloom,
                        TopBar = view.nativeCurrencyBar.Manager, StoryNodes = view.host.NativeStorageStoryNodes,
                        PrefabByGuid = assets.PrefabByGuid, BindCommon = BindCommon };
                    Scene = new OfflineMainlandNativeScene(view.host.Scene.Camera, view.canvas, view.nativeHomeSlot, assets, bindings);
                }
                catch { Dispose(); throw; }
            }
            private void BindCommon(GameObject root)
            {
                uiBindings.Add(OfflineUiBindingModule.Register(root.transform, new OfflineUiBindings {
                    Localize = Text, Font = () => OfflineHomeHudAssets.LoadDefault().defaultFont,
                    Images = _ => images,
                    Pool = (_, prefab, parent, world) => navigation.InstantiateUi(prefab, parent) }));
                var scope = root.AddComponent<HomeHudResourceScope>(); scope.Loader = images;
                var font = OfflineHomeHudAssets.LoadDefault().defaultFont;
                foreach (var text in root.GetComponentsInChildren<TMP_Text>(true)) text.font = font;
                foreach (var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true))
                { text.Localizer = Text; text.FontProvider = () => font; }
                foreach (var sound in root.GetComponentsInChildren<WorldButtonSound>(true)) sound.Post = view.PostPartnerPromptSound;
                foreach (var sound in root.GetComponentsInChildren<WorldPopupWindowSound>(true)) sound.Post = view.PostPartnerPromptSound;
                foreach (var sound in root.GetComponentsInChildren<UIClickSound>(true))
                    if (sound.AkEvent != null) sound.AkEvent.InstanceHost = view.GetBedAwards();
                view.host.PartnerTipDots.BindNativeTree(root);
            }
            public string Text(string key) => language.TryGetText(key, out var value) ? value : key;
            public bool PlayerAvailable => view.host.Profile.Save.Player != null;
            public event Action<int> MapSelected;
            public event Action<int> WorldMapActivated;
            public bool IsMapAccessible(int id) => view.host.IsMainlandConditionMet(data.GetWorld(id).AccessibleCondition);
            public void JudgeProfessionEquipAndDoAction(Action action, bool toMap)
            {
                var progress = view.host.DailyDungeonProgression;
                var player = progress.Player;
                foreach (var slot in player.Equipment.Equipped)
                {
                    if (slot.InstanceId == 0 || slot.Position == 20 && player.Wardrobe.Profession == 0) continue;
                    var item = player.Equipment.Instances.FirstOrDefault(value => value.InstanceId == slot.InstanceId);
                    if (item != null && !progress.EquipmentCatalog.CanWear(item.ItemId, player.Wardrobe.Profession))
                        throw new InvalidOperationException("The initial story cannot hand off with profession-mismatched equipment.");
                }
                action?.Invoke();
            }
            public IMainlandEnterMapRequest EnterMap(int map, int entry) => view.host.RequestInitialMapEntry(map, entry);
            public bool ShowNewOnMapUI(int map) => data.GetWorld(map).ShowNewOnMapUI;
            public void RemoveMapNewFunction(int map) => view.host.InitialMainlandNewFunctions.RemoveNewFunction(75, map);
            public void OpenProcessAwards(IWindowOperator owner) => throw new NotSupportedException("The mainland achievement window belongs to the map achievement module.");
            public void SystemMessage(string key) => view.Notify(Text(key));
            public bool IsHookFirstUnlock => false;
            public bool HasCondition(int id) => view.nativeMenuConditions.GetCondition(id) != null;
            public bool ConditionMet(int id) => view.nativeMenuConditions.IsMet(view.nativeMenuConditions.GetCondition(id));
            public IDisposable ObserveCondition(int id, Action changed)
            {
                var condition = view.nativeMenuConditions.GetCondition(id); view.nativeMenuConditions.Register(condition, changed);
                return new ReleaseAction(() => view.nativeMenuConditions.Deregister(condition, changed));
            }
            public void RegisterMapItem(MapSelectPanelItem item) { if (!items.Add(item)) throw new InvalidOperationException("Duplicate native map registration."); }
            public void UnregisterMapItem(MapSelectPanelItem item) => items.Remove(item);
            public string MapNameKey(int map) => OfflineMainlandSelectionData.MapNameKey(map);
            public void BindMapTipDot(Component linker, int map)
            {
                var tip = linker as TipDotNodeLinker;
                if (!tip) throw new InvalidOperationException("Original map tip linker is unavailable.");
                view.host.PartnerTipDots.Bind(tip); tip.SetNodeInstanceInfo(new MapNodeInstanceInfo(map));
            }
            public bool ClientUnlockShown(int map) => view.host.InitialMainlandClientUnlockShown(map);
            public UniTask<bool> RequestClientUnlockShown(int map, CancellationToken token)
            { token.ThrowIfCancellationRequested(); return UniTask.FromResult(true); }
            public void AcknowledgeClientUnlockShown(int map) => view.host.AcknowledgeInitialMainlandClientUnlock(map);
            public int WorldMapProgress(int map) => view.host.CalculateInitialMainlandProgress(map);
            public int LastActiveWorldMapClassId => WorldMapClassIds.Where(id => data.TryGetNormalWorldOrder(id, out _))
                .OrderByDescending(id => data.GetWorld(id).Order).FirstOrDefault();
            public UniTask<MainlandMapRankingReply> QueryMapRankingSurpass(CancellationToken token)
            { token.ThrowIfCancellationRequested(); return UniTask.FromResult(new MainlandMapRankingReply(true, 0)); }
            public int OverrideEnterMapClassId(int map) => map;
            public void PublishMapSelected(int map) { MapSelected?.Invoke(map); view.InitialMainlandMapSelected?.Invoke(map); }
            public IEnumerable<int> WorldMapClassIds => view.host.Profile.Save.World.Maps.Select(value => value.MapClassId);
            public bool TryGetNormalWorldOrder(int id, out int order) => data.TryGetNormalWorldOrder(id, out order);
            public float MaximumMapScale => data.MaximumMapScale;
            public bool TryGetIslandFocusScale(int id, out float scale) => data.TryGetIslandFocusScale(id, out scale);
            public bool Gm => false;
            public event Action MapDataAdded, MapDataRemoved;
            public bool HasMapType(int type) => WorldMapClassIds.Any(id => data.GetWorld(id).Type == type);
            public void CheckGm(Action<bool> result) => result(Gm);
            public GameObject InstantiateByGuid(string guid, Transform slot) => Scene.InstantiateUi(MainlandNativeAssets.LoadDefault().PrefabByGuid(guid), slot);
            public void AddVisibility(GmGameObjectVisibilityData data) { }
            public void RemoveVisibility(GmGameObjectVisibilityData data) { }
            public bool IsInGameMatch => false;
            public bool IsLeader => false;
            public MainlandMatchInfo MatchInfo => null;
            public DateTime Now => DateTime.Now;
            public event Action GameMatchUpdated, ConfirmStarted;
            public void CancelMatch(Action completed) => throw new InvalidOperationException("A new character has no matchmaking request.");
            public IEnumerable<MainlandAloneMapData> Values => Array.Empty<MainlandAloneMapData>();
            public event Action<MainlandAloneMapData> Added;
            public event Action<int, bool> StatusUpdated;
            public string UiPrefabPath(int entry) => throw new NotSupportedException("Alone-map entry is outside the initial handoff.");
            public AloneWorldMapEntryItemContentBase Borrow(string path, Transform parent) => throw new NotSupportedException(path);
            public void Return(AloneWorldMapEntryItemContentBase item) => throw new NotSupportedException(item.ItemPath);
            public GameObject InstantiateUi(GameObject prefab, Transform parent) => Scene.InstantiateUi(prefab, parent);
            public void Dispose()
            {
                Scene?.Dispose(); Scene = null;
                foreach (var binding in uiBindings) binding.Dispose(); uiBindings.Clear();
                uiBloom?.Dispose();
            }
            private sealed class ReleaseAction : IDisposable
            {
                private Action release;
                internal ReleaseAction(Action value) => release = value;
                public void Dispose() { var callback = release; release = null; callback?.Invoke(); }
            }
        }
    }
}
