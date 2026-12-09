using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using Zjcs.Official.MapTracking;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.Map13MiniMap;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.World.MapTracking;
using Zjcs.Offline.World.NativeMap13;
using TMPro;
using static Zjcs.Offline.World.MapTracking.SharedMapTrackingFacts;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private MainlineMapTracking tracking;
        private Vector3? trackingCameraTarget;
        private Vector3 trackingCameraSubject;
        static TrackingProfileContext retainedTracking;
        sealed class TrackingProfileContext
        {
            public string Key;
            public long Task;
            public int Entity, Region = -1, Map;
            public readonly DirectionGuiderDataManager Data = new DirectionGuiderDataManager();
        }
        public Action<int, long> TrackingItemDetailRequested { get; set; }
        public Action TrackingPlayerDetailRequested { get; set; }
        public IDirectionGuiderDataManager DirectionTracking => tracking?.View.Data;
        public bool TrackMapItem(int itemId, long required = 0) => tracking?.TrackItem(itemId, required) == true;
        public bool TrackMapMonster(int monsterId, ITrackingTask task) => tracking?.TrackMonster(monsterId, task) == true;
        public bool TrackMapEntity(int placementId) => tracking?.TrackEntity(placementId) == true;
        public bool TrackCurrentMapTask() => tracking?.TrackCurrentTask() == true;
        public void CancelMapTracking() => tracking?.Cancel();

        private sealed partial class MainlineMapTracking : IDisposable, ITrackingPanelPlayer, ITrackingPanelServices, ITrackingCamera, ITrackingAutoInteraction
        {
            readonly OfficialMainlineMapRuntime host;
            readonly TrackingProfileContext retained;
            readonly SharedMapTrackingFacts facts;
            readonly SharedMapTrackingWorld world;
            readonly MapTrackingUiResources ui;
            readonly MapTrackingItemIcons icons;
            readonly MapTrackingPlayerPresentation playerPresentation;
            readonly Dictionary<int, long> inventory = new Dictionary<int, long>();
            readonly Dictionary<long, ITrackingTask> tasks = new Dictionary<long, ITrackingTask>();
            readonly Dictionary<long, (long current, long target)> externalTaskProgress = new Dictionary<long, (long current, long target)>();
            TrackingTask currentTask;
            (long current, long target) previousTaskProgress;
            bool disposed;
            public MapTrackingView View { get; }
            public ITrackingFacts Facts => facts;
            public ITrackingPanelPlayer Player => this;
            public ITrackingAutoInteraction AutoInteraction => this;
            public ItemIconConfig ItemIconConfig => icons.Config;
            public IEnumerable<int> PublicMonsterEntities => ((IEnumerable)Get(host.mainlineSharedWorld.Configuration.Settings, "PublicMonsterEntities")).Cast<object>().Select(Convert.ToInt32);
            public bool AutoInteractionLimited
            {
                get
                {
                    var shared = host.mainlineSharedWorld;
                    var function = Enum.Parse(shared.Assemblies.CommonType("FunctionType"), "MapAutoInteraction");
                    var method = shared.Assemblies.CommonType("PlayerUtils").GetMethods().Single(m => m.Name == "IsFunctionLimit" && m.GetParameters().Length == 4);
                    return (bool)method.Invoke(null, new[] { host.mainlineSharedPlayer, function, (object)0, (object)0 });
                }
            }
            public event Action<TrackingPlayerItem, long, object> OnItemCountUpdate;
            public event Action<ITrackingTask> OnTaskUpdate, OnTaskAdd;
            public event Action<long> OnTaskRemove;
            public MainlineMapTracking(OfficialMainlineMapRuntime host)
            {
                this.host = host;
                var assets = Resources.Load<MapTrackingNativeAssets>("MapTracking/Assets");
                if (!assets) throw new InvalidOperationException("Current original map tracking assets are missing.");
                try
                {
                    host.miniMap.EnsureTrackingResources();
                    facts = new SharedMapTrackingFacts(host.mainlineSharedWorld, Resources.Load<TextAsset>("MapTracking/data"),
                        (entity, map, area, tag) => host.miniMap.resourceMarkerCatalog.GetDisplay(entity, map, area, tag)?.IconHeadPrefab);
                    string key = Path.Combine(Path.GetFullPath(host.persistentDataPath),host.slotId);
                    if (retainedTracking == null || !string.Equals(retainedTracking.Key,key,StringComparison.OrdinalIgnoreCase))
                    {
                        retainedTracking?.Data.Stop();
                        retainedTracking = new TrackingProfileContext { Key = key }; retainedTracking.Data.Start();
                    }
                    retained = retainedTracking;
                    foreach (DirectionGuiderDataType type in Enum.GetValues(typeof(DirectionGuiderDataType)))
                        if (retained.Data.TryGetData<MapEntityGuiderData>(type,out var data) && data != null) data.Facts = facts;
                    var font=Resources.Load<NativeMap13AssetCatalog>("Map13/Native/native-text-catalog")
                        .Load<TMP_FontAsset>("Assets/TextMesh Pro/Assets/Fonts & Materials/FZY4K SDF - dynamic.asset");
                    ui = new MapTrackingUiResources(assets, (clip, emitter) => OfficialDungeonUiAudio.Post(clip, emitter, host.MapSoundRegistration),font);
                    world = new SharedMapTrackingWorld(host.mainlineSharedWorld, facts, this, host.miniMap.nativeResourcePoints,
                        () => new Pos2d(host.navigation.currentGrid.X, host.navigation.currentGrid.Y),
                        () => host.avatar.transform.position, p => host.navigation.GridToWorld(new Zjcs.Offline.World.MapGridPoint(p.X, p.Y)), RegionPositions, ItemRegionCenter);
                    icons = new MapTrackingItemIcons(host.hud.ui.OverlayRoot, assets, facts, this, ui, SetSoundSwitch, OpenItem);
                    string cache = Path.Combine(new ProfileSlotCatalog(host.persistentDataPath).GetSlotDirectory(host.slotId), "portrait-cache");
                    playerPresentation = new MapTrackingPlayerPresentation(host.progressionSave, host.progression, cache, ui,
                        () => (bool)Get(host.mainlineSharedWorld.Configuration.Settings, "ECIsUseGameObjectPool"), OpenPlayer);
                    ui.BindAdditional = playerPresentation.Bind;
                    RefreshPlayer(false);
                    InitializeAutoInteraction(assets);
                    View = new MapTrackingView(assets, host.mapClassId, host.mapRoot.gameObject,
                        path => host.hud.ui.Find("WorldCanvas", "/" + path).transform,
                        world, this, this, ui, icons, ui.Bind, host.worldCamera, retained.Data);
                    world.Changed += MarkTraceDirty;
                    InitializeInteractionTracker(assets);
                    if (IsTaskTracked) MarkTraceDirty();
                }
                catch { Dispose(); throw; }
            }
            public long GetItemAmount(int id) => host.progressionSave.InventoryCount(id);
            public Sprite ResourcePointSprite(string path) { using (var handle = ui.LoadSprite(path)) return handle.Result; }
            public event Action<ulong,int> OnItemLocked
            {
                add => ItemLockListener(nameof(OnItemLocked),value,true);
                remove => ItemLockListener(nameof(OnItemLocked),value,false);
            }
            public event Action<ulong,int> OnItemUnlocked
            {
                add => ItemLockListener(nameof(OnItemUnlocked),value,true);
                remove => ItemLockListener(nameof(OnItemUnlocked),value,false);
            }
            void ItemLockListener(string name,Action<ulong,int> listener,bool add)
            {
                var field=host.mainlineSharedPlayer.GetType().GetField(name);
                object action=field.GetValue(host.mainlineSharedPlayer);
                object next=field.FieldType.GetMethod(add ? "op_Addition" : "op_Subtraction",
                    new[] { field.FieldType,typeof(Action<ulong,int>) }).Invoke(null,new[] { action,listener });
                field.SetValue(host.mainlineSharedPlayer,next);
            }
            public ITrackingTask GetTaskData(long id) => tasks.TryGetValue(id, out var task) ? task : null;
            public TrackingItemLocation ItemLocation(int id)
            {
                object row = Call(facts.Parser("ItemEntityLocationInfo"), "Get", id);
                if (row == null) return null;
                var result = new TrackingItemLocation();
                if (Get(row, "EntityIds") is IEnumerable entities) result.EntityIds.AddRange(entities.Cast<object>().Select(Convert.ToInt32));
                if (Get(row, "EntityStageIds") is IEnumerable stages) result.EntityStageIds.AddRange(stages.Cast<object>().Select(Convert.ToInt32));
                return result;
            }
            public Vector3 GetViewPos()
            {
                if (host.nativeWorldCamera != null) return host.nativeWorldCamera.CameraControlBrain.GetViewPos();
                var position = host.trackingCameraTarget ?? host.worldCamera.transform.position;
                position.z = 0; return position;
            }
            public void SetViewPos(Vector3 position)
            {
                if (host.nativeWorldCamera != null) { host.nativeWorldCamera.CameraControlBrain.SetViewPos(position); return; }
                // WorldCameraLookAheadController keeps an explicit view position
                // until the followed subject moves. Preserve the map's camera depth.
                position.z = host.worldCamera.transform.position.z;
                host.trackingCameraTarget = position;
                host.trackingCameraSubject = host.avatar.transform.position;
            }
            List<Pos2d> RegionPositions(int area)
            {
                object agent = facts.Component(Get(host.mainlineSharedWorld.Root.Container, "RootEntity"), "AreaAgentComponent");
                var entries = (IDictionary)Get(Get(agent, "Info"), "AreaInfos");
                return ((IEnumerable)Get(entries[area], "PosList")).Cast<object>().Select(Grid).ToList();
            }
            Pos2d ItemRegionCenter(int area, int map, int item)
            {
                if (!host.miniMap.miniMapWorldData.TryGetMapLiteData(map, out var lite)) return Pos2d.Zero;
                object dropRegion = Call(facts.Parser("MapRegionInfo"), "GetInfoByDropItemId", item);
                var areas = Get(dropRegion, "Areas") as IList;
                if (areas == null || !areas.Contains(area))
                {
                    if (!lite.TryGetAreaLiteInfo(area, out var info)) return Pos2d.Zero;
                    return new Pos2d(info.TotalPos.X / info.TotalCount, info.TotalPos.Y / info.TotalCount);
                }
                int x = 0, y = 0, count = 0;
                foreach (int id in areas) if (lite.TryGetAreaLiteInfo(id, out var info)) { x += info.TotalPos.X; y += info.TotalPos.Y; count += info.TotalCount; }
                return new Pos2d(x / count, y / count);
            }
            void RefreshPlayer(bool notify)
            {
                var next = host.progressionSave.Save.Player.Inventory.ToDictionary(row => row.ItemId, row => GetItemAmount(row.ItemId));
                foreach (var id in inventory.Keys.Union(next.Keys).ToArray())
                {
                    inventory.TryGetValue(id, out long before); next.TryGetValue(id, out long after);
                    if (notify && before != after) OnItemCountUpdate?.Invoke(new TrackingPlayerItem { Id = id, Info = facts.Item(id) }, before, null);
                }
                inventory.Clear(); foreach (var row in next) inventory.Add(row.Key, row.Value);
                host.progressionSave.GetCurrentTask(out var task, out _);
                if (currentTask?.TaskId != task?.classId)
                {
                    long? previous = currentTask?.TaskId;
                    if (previous.HasValue) tasks.Remove(previous.Value);
                    currentTask = task == null ? null : new TrackingTask(host.progressionSave, task);
                    if (currentTask != null) tasks[currentTask.TaskId] = currentTask;
                    if (notify && previous.HasValue) OnTaskRemove?.Invoke(previous.Value);
                    if (notify && currentTask != null) OnTaskAdd?.Invoke(currentTask);
                    if (notify) MarkTraceDirty();
                    previousTaskProgress = currentTask?.GetProgress() ?? default;
                }
                else if (currentTask != null)
                {
                    var progress = currentTask.GetProgress();
                    if (notify && progress != previousTaskProgress) { OnTaskUpdate?.Invoke(currentTask); MarkTraceDirty(); }
                    previousTaskProgress = progress;
                }
            }
            public void RefreshTaskState() => RefreshPlayer(true);
            public void Tick()
            {
                if (disposed) return;
                RefreshPlayer(true);
                foreach (var task in tasks.Values.Where(task => task != currentTask).ToArray())
                {
                    var progress = task.GetProgress();
                    if (!externalTaskProgress.TryGetValue(task.TaskId,out var previous) || previous != progress)
                    { externalTaskProgress[task.TaskId] = progress; OnTaskUpdate?.Invoke(task); }
                }
                playerPresentation.Tick();
                TickAutoInteraction();
                int region = host.miniMap.miniMapWorldData.GridToRegion(host.mapClassId, world.PlayerGrid);
                if (region != previousRegion) { previousRegion = region; MarkTraceDirty(); }
                if (traceDirty)
                {
                    traceDirty = false;
                    bool before = IsTaskTracked; TraceTargetChanged();
                    if (before != IsTaskTracked) host.hud.UpdateWorldLabels();
                }
                View.Tick();
            }
            bool traceDirty;
            int previousRegion = -1;
            void MarkTraceDirty() => traceDirty = true;
            public bool IsStart => autoSession?.Handler.IsStart == true;
            public void Stop() => autoSession?.Handler.Stop();
            public IDisposable SubscribeAutoState(Action<AutoInteractionStatesUpdatedEventData> callback)
                => autoWindows.SubscribeAutoState(callback);
            public void OpenTouchDialog(TrackingAutoTouchRequest request, long requiredTotal)
                => autoWindows.OpenTouchDialog(request, requiredTotal);
            public void OpenKillDialog(TrackingAutoKillRequest request)
                => autoWindows.OpenKillDialog(request);
            void SetSoundSwitch(ProfessionItemSoundSwitch value, GameObject emitter)
            {
                if (value != null && value.idInternal != 0) throw new InvalidOperationException("Bind the owning original item frame sound switch.");
            }
            void OpenItem(int id, long count)
                => (host.TrackingItemDetailRequested ?? throw new InvalidOperationException("Bind the owning item-detail window.")).Invoke(id, count);
            void OpenPlayer()
                => (host.TrackingPlayerDetailRequested ?? throw new InvalidOperationException("Bind the owning player-detail window.")).Invoke();
            public void StageInteracted(int placement)
            {
                autoSession.NotifyManualEntity(placement);
                autoSession.SetInteractionState(true);
                world.NotifyStageInteracted(placement);
            }
            public void Dispose()
            {
                if (disposed) return; disposed = true;
                Stop(); DisposeAutoInteraction(); View?.Dispose(); icons?.Dispose(); playerPresentation?.Dispose(); ui?.Dispose(); world?.Dispose();
                OnItemCountUpdate = null; OnTaskUpdate = OnTaskAdd = null; OnTaskRemove = null;
            }
            sealed class TrackingTask : ITrackingTask
            {
                readonly OfflineMainlineProgressSession profile;
                public readonly OfficialMainlineTaskDefinition Definition;
                public TrackingTask(OfflineMainlineProgressSession profile, OfficialMainlineTaskDefinition definition) { this.profile = profile; Definition = definition; }
                public long TaskId => Definition.classId;
                public (long current, long target) GetProgress()
                { profile.GetTaskProgress(Definition.finishCondition, out long current, out long target); return (current, target); }
            }
        }
    }
}
