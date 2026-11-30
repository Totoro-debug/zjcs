using System;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        private HomeNpcActorView homeNpc;
        public UnityEngine.Transform HomeNpcTransform => homeNpc?.Transform;
        internal void PlayHomeNpcStoryBehaviour(int classId, string behaviour)
        {
            if (homeNpc == null || homeNpc.ClassId != classId)
            {
                DisposeHomeNpc();
                if (storage == null) throw new InvalidOperationException("The original Home animation clock is unavailable.");
                homeNpc = new HomeNpcActorView(scene, classId, storage.RegisterAnimator);
            }
            homeNpc.PlayStoryBehaviour(behaviour);
        }
        private void DisposeHomeNpc()
        {
            var npc = homeNpc;
            homeNpc = null;
            npc?.Dispose();
        }
    }
}
