using System.Linq;
using UnityEngine;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private MapLifecycle mapLifecycle;
        private enum MapEntryPhase { ViewReady, SharedWorldReady }

        private class MapLifecycle
        {
            protected readonly OfficialMainlineMapRuntime Host;
            private bool entryStarted;

            protected MapLifecycle(OfficialMainlineMapRuntime host) => Host = host;

            public static MapLifecycle Create(OfficialMainlineMapRuntime host) => host.mapClassId switch
            {
                10 => new OpeningIslandLifecycle(host),
                11 => new ForestLifecycle(host),
                12 => new MountainLifecycle(host),
                13 => new MarshLifecycle(host),
                14 => new DragonLifecycle(host),
                _ => new MapLifecycle(host)
            };

            public virtual bool RequiresActiveScene => false;
            public virtual bool UsesNativeCameraDepth => Host.MapProfile.NativeGroundLabelResource != null;
            public virtual bool HasExclusiveBattle => false;
            public virtual bool HasInteractionOverlay => false;
            public virtual bool TryCloseInteractionOverlay() => false;
            public virtual bool IsInStoryRegion(int regionId) =>
                Host.regions.regionConfigs.TryGetValue(regionId, out OfficialMainlineRegionConfig region)
                && Zjcs.Offline.World.OfficialMapNavigationView.TryGetCell(Host.session.Definition.Navigation,
                    Host.navigation.currentGrid.X, Host.navigation.currentGrid.Y, out int area, out _)
                && region.Areas.Contains(area);
            public virtual void MountEnvironment() { }
            public virtual void RestoreEntityOverrides() { }
            public virtual void RefreshFollowers() { }
            public void EntryReady(MapEntryPhase phase)
            {
                if (entryStarted || phase != EntryPhase) return;
                entryStarted = true;
                OnEntryReady();
            }

            protected virtual MapEntryPhase EntryPhase => MapEntryPhase.ViewReady;
            protected virtual void OnEntryReady() { }
            public virtual void UpdateFollowers() { }
            public virtual void UpdateMapState() { }
            public virtual void UpdateMapVisuals() { }
            public virtual void DisposeInteractions() { }
        }

        private sealed class OpeningIslandLifecycle : MapLifecycle
        {
            public OpeningIslandLifecycle(OfficialMainlineMapRuntime host) : base(host) { }

            public override void MountEnvironment()
            {
                var environment = new GameObject("Map10Environment");
                environment.transform.SetParent(Host.mapRoot, false);
                Host.environmentView = environment.AddComponent<OfficialMap10EnvironmentView>();
                Host.environmentView.Initialize();
            }

            protected override MapEntryPhase EntryPhase => MapEntryPhase.SharedWorldReady;

            protected override void OnEntryReady()
            {
                // FirstEnterMap belongs to the home scene and owns its HomeToMap
                // transition. Entering the island must not replay or finish it.
                Host.StartFirstBattleIntroduction();
            }
        }

        private abstract class NativeSceneLifecycle : MapLifecycle
        {
            protected NativeSceneLifecycle(OfficialMainlineMapRuntime host) : base(host) { }

            // FollowSceneActiveSelfController reads the active scene for the global map light.
            public override bool RequiresActiveScene => true;
        }

        private sealed class MountainLifecycle : NativeSceneLifecycle
        {
            public MountainLifecycle(OfficialMainlineMapRuntime host) : base(host) { }

            public override bool HasExclusiveBattle => Host.map12PrivateDungeonBattleActive;
            public override bool HasInteractionOverlay => Host.map12SteleNpcPicker != null
                || Host.map12SteleDialog != null || Host.map12PrivateDungeonAssistView != null
                || Host.map12PrivateDungeonRouteDialog != null || Host.map12PrivateDungeonDialog != null
                || Host.map12BuildingDialog != null;

            public override bool TryCloseInteractionOverlay()
            {
                if (Host.map12SteleNpcPicker != null) Host.CloseMap12SteleNpcPicker();
                else if (Host.map12SteleDialog != null) Host.CloseMap12SteleDialog();
                else if (Host.map12PrivateDungeonAssistView != null) Host.CloseMap12PrivateDungeonAssistPicker();
                else if (Host.map12PrivateDungeonRouteDialog != null) Host.CloseMap12PrivateDungeonRoute();
                else if (Host.map12PrivateDungeonDialog != null) Host.CloseMap12PrivateDungeonDialog();
                else if (Host.map12BuildingDialog != null) Host.CloseMap12BuildingDialog();
                else return false;
                return true;
            }

            public override void UpdateMapState() => Host.FlushMap12ChestProgress();

            public override void DisposeInteractions()
            {
                Host.CloseMap12PrivateDungeonAssistPicker();
                Host.map12SteleNpcPicker?.Dispose();
                Host.map12SteleNpcPicker = null;
                Host.CloseMap12PrivateDungeonRoute();
                if (Host.map12BuildingDialog != null) Destroy(Host.map12BuildingDialog);
                Host.map12BuildingDialog = null;
                if (Host.map12PrivateDungeonDialog != null) Destroy(Host.map12PrivateDungeonDialog);
                Host.map12PrivateDungeonDialog = null;
                if (Host.map12PrivateDungeonRunner != null) Destroy(Host.map12PrivateDungeonRunner);
                Host.map12PrivateDungeonRunner = null;
                Host.map12PrivateDungeonBattleActive = false;
                Host.map12SteleEntities?.Dispose();
                Host.map12SteleEntities = null;
            }
        }

        private sealed class MarshLifecycle : NativeSceneLifecycle
        {
            public MarshLifecycle(OfficialMainlineMapRuntime host) : base(host) { }

            public override bool UsesNativeCameraDepth => true;
            public override void RefreshFollowers() => Host.RefreshMap13FollowerObjects();
            public override void UpdateFollowers() => Host.UpdateMap13FollowerObjects();
            public override void UpdateMapVisuals() => Host.map13Trees?.Refresh();
        }

        private sealed class DragonLifecycle : NativeSceneLifecycle
        {
            public DragonLifecycle(OfficialMainlineMapRuntime host) : base(host) { }

            public override bool HasInteractionOverlay => Host.roadblockAssistView != null
                || Host.roadblockDialogView != null || Host.map15PreparationDialog != null;

            public override bool TryCloseInteractionOverlay()
            {
                if (Host.roadblockAssistView != null) Host.CloseRoadblockAssistPicker();
                else if (Host.roadblockDialogView != null) Host.CloseRoadblockDialog();
                else if (Host.map15PreparationDialog != null) Host.CloseMap15PreparationDialog();
                else return false;
                return true;
            }

            public override void RestoreEntityOverrides() => Host.ApplyCompletedRoadblockOverlays();
            public override bool IsInStoryRegion(int regionId) =>
                Host.QueryMap14StoryRegion(Host.avatar.transform.position) == regionId;
            public override void UpdateMapState() => Host.RefreshNativeMap14State();
            public override void DisposeInteractions() => Host.DisposeRoadblockDialog();
        }

        private sealed class ForestLifecycle : MapLifecycle
        {
            public ForestLifecycle(OfficialMainlineMapRuntime host) : base(host) { }

            public override bool HasInteractionOverlay => Host.roadblockAssistView != null
                || Host.roadblockDialogView != null || Host.map11GateDialogRoot != null
                || Host.map11WheelDialogRoot != null || Host.map11SteleDialogRoot != null;

            public override bool TryCloseInteractionOverlay()
            {
                if (Host.roadblockAssistView != null) Host.CloseRoadblockAssistPicker();
                else if (Host.roadblockDialogView != null) Host.CloseRoadblockDialog();
                else if (Host.map11GateDialogRoot != null) Host.CloseMap11GateDialog();
                else if (Host.map11WheelDialogRoot != null) Host.CloseMap11WheelDialog();
                else if (Host.map11SteleDialogRoot != null) Host.CloseMap11SteleDialog();
                else return false;
                return true;
            }

            public override void RefreshFollowers() => Host.RefreshMap13FollowerObjects();
            public override void UpdateFollowers() => Host.UpdateMap13FollowerObjects();

            protected override MapEntryPhase EntryPhase => MapEntryPhase.ViewReady;

            protected override void OnEntryReady()
            {
                Host.InitializeStoryRegionEntry();
                Host.storyAutoTriggerLastRegion = Host.QueryStoryMapRegion(Host.navigation.currentGrid);
                Host.EvaluateAutoStartStories();
            }
            public override void RestoreEntityOverrides()
            {
                Host.ApplyCompletedRoadblockOverlays();
                Host.ApplyMap11GateGroundOverlays();
                Host.RestoreMap11WheelAndSteleStates();
            }

            public override void DisposeInteractions()
            {
                Host.DisposeRoadblockDialog();
                Host.CloseMap11GateDialog();
                Host.CloseMap11WheelDialog();
                Host.CloseMap11SteleDialog();
            }
        }
    }
}
