using UnityEngine;
using Zjcs.Official.EntityViews;

namespace Zjcs.Official.MapCharacterEffects
{
    public interface IEntityUniformFloatMovementTarget
    { bool EntityEnted { get; } void FollowMove(Vector3 offset); void StopFollow(); }
    [RequireComponent(typeof(Component))]
    public sealed class MapCharacterUniformFloatMovementTargetSupport : MonoBehaviour, IEntityUniformFloatMovementTarget
    {
        [SerializeField] private ECViewDriver viewDriver;
        private IEntityUniformFloatMovementTarget target;
        public bool EntityEnted => target?.EntityEnted ?? true;
        private void Start() { target = viewDriver ? viewDriver.GetComponent<IEntityUniformFloatMovementTarget>() : null; }
        public void FollowMove(Vector3 offset) => target?.FollowMove(offset);
        public void StopFollow() => target?.StopFollow();
    }
}
