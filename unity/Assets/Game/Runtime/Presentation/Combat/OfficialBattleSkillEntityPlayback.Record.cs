using System;
using Zjcs.Official.StoryPlayables;

namespace Zjcs.Presentation.Combat
{
    public sealed partial class OfficialBattleSkillEntityPlayback
    {
        public void EndRecordedMovement(EcEntityIdentifier id) => moveViews.Remove(id);

        /// <summary>Recorded removal owns this exact skill identity, independently of local rule timing.</summary>
        public void EndRecordedCast(EcEntityIdentifier id)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfficialBattleSkillEntityPlayback));
            var cast = casts.Find(value => !value.Removed && value.Id.Equals(id));
            if (cast != null) Remove(cast);
        }
    }
}
