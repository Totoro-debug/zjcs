using Zjcs.Offline.World.Map13Navigation;
using Zjcs.Presentation.World.NativeMap13;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private OfflineMap13NavigationSession map13NavigationSession;
        private OfflineMap13NavigationSession Map13WaterNavigation => map13NavigationSession ??=
            Map13NavigationAssets.LoadDefault().Open(localSave.map13WaterStates);
        private void InitializeNativeMap13()
        {
            _ = Map13WaterNavigation;
            SetNativeWorldPose(map11WorldViewSource.cameraZ);
            MountPartitionGround(state => OfficialMap13NativeWorldView.Create(mapRoot, worldCamera, state));
        }
        private void DisposeNativeMap13()
        {
            map13Trees?.Dispose();map13Trees=null;
            CleanMainlineStoryPlayables();
            mainlineStoryPlayableScope?.Dispose();mainlineStoryPlayableScope=null;
            DisposePartitionGround<OfficialMap13NativeWorldView>();
            map13NavigationSession=null;
        }
    }
}
