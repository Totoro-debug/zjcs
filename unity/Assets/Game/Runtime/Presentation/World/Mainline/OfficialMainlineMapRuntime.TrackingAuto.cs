using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.World;
using Zjcs.Offline.World.MainlineStoryPlayables;
using Zjcs.Offline.World.MapTracking;
using Zjcs.Official.MapTracking;
using Zjcs.Official.World.NativeTerrain.Common;
using static Zjcs.Offline.World.MapTracking.SharedMapTrackingFacts;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private sealed partial class MainlineMapTracking : IMapPlayerInteractionTrackerWorld
        {
            SharedMapAutoRules autoRules;
            SharedMapTransferRules transfers;
            MapAutoInteractionSession autoSession;
            MapAutoInteractionWindows autoWindows;
            MapPlayerInteractionTracker interactionTracker;
            MainlineStoryPlayableScope autoEffects;
            MainlineMapTrackingBlurCapture blurCapture;
            public int MapClassId => host.mapClassId;
            public bool IsHosting => IsStart;
            public bool IsHostingTarget(int placement) => autoSession != null && autoSession.IsTarget(placement);
            void InitializeAutoInteraction(MapTrackingNativeAssets assets)
            {
                autoRules = new SharedMapAutoRules(host.mainlineSharedPlayer, host.mapClassId, this);
                autoRules.SynchronizeLevel(host.progressionSave.Save.Player.Level,host.progressionSave.Save.Player.SubRank);
                autoRules.SynchronizeInventory(inventory);
                transfers = autoRules.CreateTransfer(host.mainlineSharedPlayer, host.mainlineSharedWorld.ClientCharacter,
                    () => world.Entities.Select(entity => entity.Native).ToArray(), placement => world.FindPlacement(placement)?.Native);
                world.EntityAdded += transfers.Added; world.EntityRemoved += transfers.Removed; world.EntityDestroyed += transfers.Removed;
                world.EntityReplaced += TransferEntityReplaced;
                autoSession = new MapAutoInteractionSession(world, facts, autoRules, assets.AutoConfig,
                    CanAutoClick, entity => host.TryInteract(entity.PlacementId), QueryArea,
                    key => host.hud.ShowOfficialNotice(ui.Text(key)), prefab => {
                        if (!autoEffects) autoEffects = host.GetMainlinePlayableScope();
                        return new AutoPlayable(autoEffects.Play(prefab, host.avatar, host.avatar));
                    });
                var shared = OfficialPartnerFriendshipWindowAssetCatalog.LoadDefault();
                blurCapture = host.gameObject.AddComponent<MainlineMapTrackingBlurCapture>();
                blurCapture.Initialize(shared.BlurMaterial);
                autoWindows = new MapAutoInteractionWindows(assets, autoSession, this, autoRules.TiliId, ui, icons, host.hud.ui.OverlayRoot, blurCapture);
                host.navigation.MoveClickSucceeded += autoSession.NotifyManualMove;
            }
            void InitializeInteractionTracker(MapTrackingNativeAssets assets)
            {
                interactionTracker = new MapPlayerInteractionTracker { World = this, Config = assets.InteractionTrackerConfig,
                    DirectionGuiderDataManger = View.Data };
                interactionTracker.Start();
            }
            bool CanAutoClick(TrackingWorldEntity entity)
            {
                if (!host.mapEntities.TryGetValue(entity.PlacementId, out var record)) return false;
                var start = host.navigation.currentGrid;
                if (host.navigation.CanInteractAt(record, start)) return true;
                var path = host.navigation.FindTravelPath(start, record.Grid, point => host.navigation.CanInteractAt(record, point), record);
                return path != null && path.Count >= 2 && host.navigation.CanInteractAt(record, path[path.Count - 1]);
            }
            public int QueryArea(Pos2d point)
            {
                var root = Get(host.mainlineSharedWorld.Root.Container,"RootEntity");
                return (int)Call(facts.Component(root,"AreaAgentComponent"),"GridToArea",
                    Activator.CreateInstance(host.mainlineSharedWorld.Assemblies.CommonType("Pos2d"),point.X,point.Y));
            }
            public MapRegionStatus QueryRegionStatus(Pos2d point) => (MapRegionStatus)Convert.ToInt32(Call(host.mainlineSharedPlayer,
                "GetMapRegionStatus",host.mapClassId,host.miniMap.miniMapWorldData.GridToRegion(host.mapClassId,point)));
            public bool IsActivityRefresh(TrackingWorldEntity entity) => autoRules.IsActivityRefresh(entity);
            public bool IsPublicMonsterEntity(int entityClass) => PublicMonsterEntities.Contains(entityClass);
            public int InteractionItem(int entityClass) => autoRules.InteractionItem(entityClass);
            public bool TryMaxPublicAreas(int item, out List<int> areas) { areas = autoRules.MaxPublicAreas(item); return areas != null; }
            public bool HasStageMonsterData(TrackingWorldEntity entity) => facts.Component(entity.Native,"IStageBehStageMonsterData") != null;
            public void EvaluateStageMainMonster(TrackingWorldEntity entity) => autoRules.EvaluateStageMainMonster(entity);
            event Action<TrackingWorldEntity> IMapPlayerInteractionTrackerWorld.StageInteracted { add => world.StageInteracted += value; remove => world.StageInteracted -= value; }
            void TickAutoInteraction()
            {
                autoRules.SynchronizeLevel(host.progressionSave.Save.Player.Level,host.progressionSave.Save.Player.SubRank);
                autoRules.SynchronizeInventory(inventory);
                autoSession.SetMovementState(host.navigation.IsMoving);
                autoSession.SetInteractionState(host.battleController != null || host.selectedStageEntity != null
                    || host.storyRunning || host.nativeDialogActive || host.dialogueWaiting);
                autoSession.Tick();
                autoSession.SetMovementState(host.navigation.IsMoving);
            }
            public void NotifyEntityClick(int placement) => autoSession.NotifyManualEntity(placement);
            void TransferEntityReplaced(TrackingWorldEntity current, Zjcs.Official.StoryPlayables.EcEntityIdentifier previous)
            { transfers.Removed(previous); transfers.Added(current); }
            public List<MapGridPoint> ChooseRoute(MapGridPoint start, MapGridPoint target, List<MapGridPoint> walk,
                Func<MapGridPoint, bool> canEnd, Map10RuntimeEntity entity)
            {
                var arrivals = transfers.Arrivals();
                if (arrivals.Length == 0) return walk;
                List<MapGridPoint> transfer;
                if (host.mapClassId != 12 && host.mapClassId != 13)
                    transfer = host.mainlineSharedWorld.FindCharacterPath(start.X, start.Y, target.X, target.Y,
                        canEnd == null ? null : (Func<int,int,bool>)((x,y) => canEnd(new MapGridPoint(x,y))), firstSteps: arrivals)
                        ?.Select(p => new MapGridPoint(p[0],p[1])).ToList();
                else transfer = host.puzzleModule.FindPath(new OfficialMapPathRequest { Start = start, End = target, PreciseTarget = true,
                    MaxSteps = -1, BodyOffsets = new[] { new MapGridPoint(0,0) }, CanEnd = canEnd,
                    FirstSteps = arrivals.Select(p => new MapGridPoint(p[0],p[1])).ToArray() });
                int[][] Pack(List<MapGridPoint> path) => path?.Select(p => new[] { p.X,p.Y }).ToArray();
                return transfers.Choose(target.X,target.Y,Pack(walk),Pack(transfer),entity == null ? null : world.FindPlacement(entity.PlacementId)?.Native)
                    ?.Select(p => new MapGridPoint(p[0],p[1])).ToList();
            }
            public bool TransferAt(MapGridPoint point)
            {
                object entity = transfers.At(point.X,point.Y);
                if (entity == null) return false;
                var position = Grid(Get(Get(entity,"GridTransform"),"Pos"));
                autoSession.NotifyTransferStarted(true);
                try { return host.navigation.TryTransferToStandableGrid(new MapGridPoint(position.X,position.Y)); }
                finally { autoSession.NotifyTransferEnded(); }
            }
            void DisposeAutoInteraction()
            {
                interactionTracker?.Stop(); interactionTracker = null;
                if (transfers != null) {
                    world.EntityAdded -= transfers.Added; world.EntityRemoved -= transfers.Removed; world.EntityDestroyed -= transfers.Removed;
                    world.EntityReplaced -= TransferEntityReplaced; transfers.Dispose(); transfers = null;
                }
                if (autoSession != null) host.navigation.MoveClickSucceeded -= autoSession.NotifyManualMove;
                autoWindows?.Dispose(); autoWindows = null;
                autoSession?.Dispose(); autoSession = null;
                autoEffects = null;
                if (blurCapture) UnityEngine.Object.Destroy(blurCapture); blurCapture = null;
            }
            sealed class AutoPlayable : ITrackingAutoPlayable
            {
                Zjcs.Official.StoryPlayables.MyPlayable playable;
                public AutoPlayable(Zjcs.Official.StoryPlayables.MyPlayable playable) => this.playable = playable;
                public void Stop() { if (playable) playable.Stop(); playable = null; }
            }
        }
    }
}
