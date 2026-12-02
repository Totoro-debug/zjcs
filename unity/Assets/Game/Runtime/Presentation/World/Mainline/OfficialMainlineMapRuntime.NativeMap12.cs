using Zjcs.Presentation.World.NativeMap12;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private void InitializeNativeMap12()
        {
            // Bind the partition to the saved/default entry pose, after CreateWorldCamera.
            SetNativeWorldPose(avatar.transform.position.z - 20f);
            MountPartitionGround(state => OfficialMap12NativeWorldView.Create(mapRoot, worldCamera, state));
        }
    }
}
