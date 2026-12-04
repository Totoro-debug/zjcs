using System;
using UnityEngine;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.EntityViews;
using Zjcs.Official.World.NativeTerrain.Common;

namespace Zjcs.Official.MapCharacterInput
{
    public interface IWorldPlayerInputContext
    {
        long PlayerId { get; }
        bool IsMyself { get; }
        Sprite GetPlayerSprite();
        bool TryHandleClick(long playerId, bool isMyself);
        void FireEntityClick(ECViewEntityData entity, Pos2d position, bool isLogicClick);
    }
    // The original click branch is retained as a consumed boundary until the
    // formal map input service is connected; it never invents a local action.
    public sealed class WorldPlayerInput : MonoBehaviour
    {
        [SerializeField] private bool ignoreClick;
        public IWorldPlayerInputContext Context { get; set; }
        public long PlayerId => Context?.PlayerId ?? -1;
        public bool IsMyself => Context?.IsMyself ?? false;
        public Sprite GetEntitySprite() => Context?.GetPlayerSprite();
        public void OnClick(Pos2d position, bool isLogicClick)
        {
            if (ignoreClick || Context == null || Context.TryHandleClick(PlayerId, IsMyself)) return;
            throw new InvalidOperationException("Original WorldPlayerInput map click service is not bound.");
        }
    }
}
