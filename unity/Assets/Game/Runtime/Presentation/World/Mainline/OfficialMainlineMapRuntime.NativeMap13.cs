using System.Collections.Generic;
using Zjcs.Offline.World;
using Zjcs.Offline.World.Map13Navigation;
using Zjcs.Presentation.World.NativeMap13;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private OfflineMap13NavigationSession map13NavigationSession;
        private void InitializeNativeMap13()
        {
            map13NavigationSession ??= Map13NavigationAssets.LoadDefault().Open(localSave.map13WaterStates);
            SetNativeWorldPose(map11WorldViewSource.cameraZ);
            MountPartitionGround(state => OfficialMap13NativeWorldView.Create(mapRoot, worldCamera, state));
        }
        private List<MapGridPoint> FindMainlinePath(OfficialMapPathRequest request) => puzzleModule.FindPath(request);

        private bool IsMainlineGridFit(MapGridPoint point) => puzzleModule.IsGridFit(point);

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
