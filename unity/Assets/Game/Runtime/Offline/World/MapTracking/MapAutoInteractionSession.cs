using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Official.MapTracking;
using Zjcs.Official.World.NativeTerrain.Common;

namespace Zjcs.Offline.World.MapTracking
{
    public sealed class MapAutoInteractionSession : IMapAutoInteractionWorld, IDisposable
    {
        readonly SharedMapTrackingWorld world;
        readonly SharedMapTrackingFacts facts;
        readonly SharedMapAutoRules rules;
        readonly Func<TrackingWorldEntity, bool> canClick;
        readonly Action<TrackingWorldEntity> click;
        readonly Func<Pos2d,int> area;
        readonly Action<string> broadcast;
        readonly Func<GameObject,ITrackingAutoPlayable> play;
        readonly MapAutoInteractionHandler handler;
        bool disposed, moving, interacting;
        public IMapAutoInteractionHandler Handler => handler;
        public SharedMapAutoRules Rules => rules;
        public bool IsTarget(int placement) => Handler.IsStart && handler.CurrentTarget?.PlacementId == placement;
        public event Action<AutoInteractionStatesUpdatedEventData> StateUpdated;
        public MapAutoInteractionSession(SharedMapTrackingWorld world, SharedMapTrackingFacts facts, SharedMapAutoRules rules,
            MapAutoInteractionHandlerConfig config, Func<TrackingWorldEntity,bool> canClick,
            Action<TrackingWorldEntity> click, Func<Pos2d,int> area, Action<string> broadcast, Func<GameObject,ITrackingAutoPlayable> play)
        {
            this.world = world; this.facts = facts; this.rules = rules;
            this.canClick = canClick; this.click = click; this.area = area; this.broadcast = broadcast; this.play = play;
            handler = new MapAutoInteractionHandler { World = this, Config = config,
                StateUpdated = value => StateUpdated?.Invoke(value) };
        }
        public Pos2d PlayerGrid => world.PlayerGrid;
        public bool HasPlayer => !disposed && world.Player != null;
        public bool HasContainer => !disposed;
        public bool GetEntitiesByClassId(int entityClass, out IEnumerable<TrackingWorldEntity> result)
        { var entities = world.Entities.Where(entity => entity.ClassId == entityClass).ToArray(); result = entities; return entities.Length > 0; }
        public int QueryArea(Pos2d position) => area(position);
        public bool CanClick(TrackingWorldEntity entity) => canClick(entity);
        public bool CheckCosts(TrackingWorldEntity entity) => rules.CheckCosts(entity);
        public bool IsCharacter(TrackingWorldEntity entity) => facts.Component(entity.Native, "CharacterComponent") != null;
        public bool IsActivityRefresh(TrackingWorldEntity entity) => rules.IsActivityRefresh(entity);
        public bool FunctionDisabled(int entityClass) => rules.FunctionDisabled(entityClass);
        public float InteractionDuration(TrackingWorldEntity entity, int entityClass) => rules.InteractionDuration(entity, entityClass);
        public void ClickStage(TrackingWorldEntity entity) => click(entity);
        public void Broadcast(string key) => broadcast(key);
        public ITrackingAutoPlayable Play(GameObject prefab) => play(prefab);
        public event Action<TrackingWorldEntity> EntityStarted { add => world.EntityStarted += value; remove => world.EntityStarted -= value; }
        public event Action<TrackingWorldEntity> EntityRemoved { add => world.EntityRemoved += value; remove => world.EntityRemoved -= value; }
        public event Action<TrackingWorldEntity> StageInteracted { add => world.StageInteracted += value; remove => world.StageInteracted -= value; }
        public event Action<TrackingWorldEntity> ManualEntityClick;
        public event Action ManualMoveClick;
        public event Action<MapAutoActionType,bool> ActionStarted;
        public event Action<MapAutoActionType> ActionEnded;
        public void NotifyManualMove() => ManualMoveClick?.Invoke();
        public void NotifyManualEntity(int placement)
        { var entity = world.FindPlacement(placement); if (entity != null) ManualEntityClick?.Invoke(entity); }
        public void SetMovementState(bool value)
        {
            if (moving == value) return; moving = value;
            if (value) ActionStarted?.Invoke(MapAutoActionType.Move, false); else ActionEnded?.Invoke(MapAutoActionType.Move);
        }
        public void SetInteractionState(bool value)
        {
            if (interacting == value) return; interacting = value;
            if (value) ActionStarted?.Invoke(MapAutoActionType.Interaction, false); else ActionEnded?.Invoke(MapAutoActionType.Interaction);
        }
        public void NotifyTransferStarted(bool autoRouting) => ActionStarted?.Invoke(MapAutoActionType.WorldTransfer, autoRouting);
        public void NotifyTransferEnded() => ActionEnded?.Invoke(MapAutoActionType.WorldTransfer);
        public void Tick() { if (!disposed) handler.Update(); }
        public void Dispose()
        {
            if (disposed) return;
            handler.Dispose(); disposed = true;
            StateUpdated = null; ManualMoveClick = null; ManualEntityClick = null; ActionStarted = null; ActionEnded = null;
        }
    }
}
