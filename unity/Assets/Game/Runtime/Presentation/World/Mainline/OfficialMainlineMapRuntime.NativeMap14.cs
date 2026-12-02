using System;
using UnityEngine;
using Zjcs.Presentation.World.NativeMap14;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private float nativeMap14RefreshAt;

        private void InitializeNativeMap14()
        {
            if (mapClassId != 14 || avatar == null || worldCamera == null || mainlineSharedWorld?.IsReady != true)
                throw new InvalidOperationException("The native Map14 terrain requires its running shared world, player and camera.");
            MountPartitionGround(state => OfficialMap14NativeWorldView.Create(mapRoot, worldCamera, state, mainlineSharedWorld),
                refreshOnSave: false, revealOnGoddess: false);
            InitializeRoadblockDisplays();
            nativeMap14RefreshAt = Time.unscaledTime + 0.25f;
        }

        private void RefreshNativeMap14State()
        {
            if (partitionGround is not OfficialMap14NativeWorldView view || !view || Time.unscaledTime < nativeMap14RefreshAt) return;
            nativeMap14RefreshAt = Time.unscaledTime + 0.25f;
            view.RefreshState();
            RefreshRoadblockDisplays();
        }

        private void DisposeNativeMap14()
        {
            DisposeRoadblockDisplays();
            DisposePartitionGround<OfficialMap14NativeWorldView>();
        }
    }
}
