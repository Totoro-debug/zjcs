using UnityEngine;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private MapLifecycle mapLifecycle;

        private class MapLifecycle
        {
            protected readonly OfficialMainlineMapRuntime Host;

            protected MapLifecycle(OfficialMainlineMapRuntime host) => Host = host;

            public static MapLifecycle Create(OfficialMainlineMapRuntime host) => host.mapClassId switch
            {
                10 => new OpeningIslandLifecycle(host),
                12 => new MountainLifecycle(host),
                13 => new MarshLifecycle(host),
                14 => new DragonLifecycle(host),
                _ => new MapLifecycle(host)
            };

            public virtual bool RequiresActiveScene => false;
            public virtual bool UsesNativeCameraDepth => Host.MapProfile.NativeGroundLabelResource != null;
            public virtual bool HasExclusiveBattle => false;
            public virtual void MountEnvironment() { }
            public virtual void RestoreEntityOverrides() { }
            public virtual void RefreshFollowers() { }
            public virtual void OnEntryReady() { }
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

            public override void OnEntryReady()
            {
                if (Host.HasStory("FirstEnterMap"))
                {
                    Host.StartFirstBattleIntroduction();
                    return;
                }
                Host.PlayStory("FirstEnterMap", 0, () =>
                {
                    Host.CompleteStory("FirstEnterMap");
                    Host.SaveLocalProgress();
                    Host.StartFirstBattleIntroduction();
                });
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
            public override void UpdateMapState() => Host.FlushMap12ChestProgress();

            public override void DisposeInteractions()
            {
                Host.CloseMap12PrivateDungeonAssistPicker();
                Host.map12SteleNpcPicker?.Dispose();
                Host.map12SteleNpcPicker = null;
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

            public override void RestoreEntityOverrides() => Host.ApplyCompletedRoadblockOverlays();
            public override void UpdateMapState() => Host.RefreshNativeMap14State();
            public override void DisposeInteractions() => Host.DisposeRoadblockDialog();
        }
    }
}
