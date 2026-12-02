using Zjcs.Offline.Progression;
using Zjcs.Presentation.World.NativeMap12;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private OfficialMap12NativeWorldView nativeMap12World;
        private OfflineMainlineSave nativeMap12ObservedSave;

        private void InitializeNativeMap12()
        {
            // Bind the partition to the saved/default entry pose, after CreateWorldCamera.
            SetNativeWorldPose(avatar.transform.position.z - 20f);
            nativeMap12World = OfficialMap12NativeWorldView.Create(mapRoot, worldCamera, new MainlineNativeGroundState(this));
            nativeMap12ObservedSave = progressionSave.Save;
        }

        private void RefreshNativeMap12State() => RefreshPartitionState(nativeMap12World, ref nativeMap12ObservedSave);
    }
}
