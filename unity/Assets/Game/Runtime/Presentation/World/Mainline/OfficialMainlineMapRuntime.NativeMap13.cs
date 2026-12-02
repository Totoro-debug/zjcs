using System.Collections.Generic;
using Zjcs.Offline.Progression;
using Zjcs.Offline.World;
using Zjcs.Offline.World.Map13Navigation;
using Zjcs.Presentation.World.NativeMap13;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private OfficialMap13NativeWorldView nativeMap13World;
        private OfflineMap13NavigationSession map13NavigationSession;
        private OfflineMainlineSave nativeMap13ObservedSave;
        private void InitializeNativeMap13()
        {
            map13NavigationSession ??= Map13NavigationAssets.LoadDefault().Open(localSave.map13WaterStates);
            SetNativeWorldPose(map11WorldViewSource.cameraZ);
            nativeMap13World=OfficialMap13NativeWorldView.Create(mapRoot,worldCamera,new MainlineNativeGroundState(this));
            nativeMap13ObservedSave=progressionSave.Save;
        }
        private List<MapGridPoint> FindMainlinePath(OfficialMapPathRequest request) => puzzleModule.FindPath(request);

        private bool IsMainlineGridFit(MapGridPoint point) => puzzleModule.IsGridFit(point);

        private void RefreshNativeMap13State()
        {
            map13Trees?.Refresh();
            RefreshPartitionState(nativeMap13World, ref nativeMap13ObservedSave);
        }
        private void DisposeNativeMap13()
        {
            map13Trees?.Dispose();map13Trees=null;
            CleanMainlineStoryPlayables();
            mainlineStoryPlayableScope?.Dispose();mainlineStoryPlayableScope=null;
            nativeMap13World?.Dispose();nativeMap13World=null;
            map13NavigationSession=null;
        }
    }
}
