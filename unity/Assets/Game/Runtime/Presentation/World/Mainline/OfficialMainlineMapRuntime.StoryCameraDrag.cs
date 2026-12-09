using System;
using System.Collections;
using UnityEngine;
using Zjcs.Official.StoryMasks;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private StoryCameraDragSession storyCameraDrag;
        private Action storyCameraDragRestore;

        [Serializable] private sealed class StoryCameraDragFields
        {
            public GuideDragDirection mDirection;
            public float mMinDragDistance = 0.2f;
            public int IsHideOtherUI = 1;
        }

        private IEnumerator WaitForStoryCameraDrag(Map10RuntimeStoryNode node)
        {
            var fields = JsonUtility.FromJson<StoryCameraDragFields>(node.sourceJson);
            if (nativeWorldCameraInput == null)
                throw new InvalidOperationException("Bind the actual world camera input before its drag guide.");
            if (storyCameraDrag != null) throw new InvalidOperationException("A camera drag guide is already active.");
            _ = StoryUi;
            bool wasHidden = storyWorldUiHidden;
            if (fields.IsHideOtherUI != 0)
            {
                SetStoryWorldUiHidden(true);
                storyCameraDragRestore = () => SetStoryWorldUiHidden(wasHidden);
            }
            storyMasks.Manager.SetInvisibleMask(true);
            StoryCameraDragSession current = null;
            try
            {
                current = storyCameraDrag = new StoryCameraDragSession(hud.ui.OverlayRoot,
                    nativeWorldCameraInput, fields.mDirection, fields.mMinDragDistance);
                while (!current.PanelReady) yield return null;
                storyMasks.Manager.SetInvisibleMask(false);
                current.BeginGuide(storyMasks.Manager.Reset);
                while (!current.Completed) yield return null;
            }
            finally
            {
                if (current == null || ReferenceEquals(storyCameraDrag, current)) CancelStoryCameraDrag();
            }
        }

        private void CancelStoryCameraDrag()
        {
            var current = storyCameraDrag;
            var restore = storyCameraDragRestore;
            storyCameraDrag = null;
            storyCameraDragRestore = null;
            try { current?.Dispose(); }
            finally { restore?.Invoke(); }
        }
    }
}
