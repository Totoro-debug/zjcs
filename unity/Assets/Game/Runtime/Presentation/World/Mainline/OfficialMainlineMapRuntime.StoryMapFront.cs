using System.Collections;
using UnityEngine;
using Zjcs.Offline.Story;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private void StartStoryMapFrontWait(Map10RuntimeStoryNode node)
        {
            StartStoryWait(ContinueStoryAfterUi(WaitForStoryMapFront(), node));
        }

        private IEnumerator WaitForStoryMapFront() => StoryMapFrontWait.Run(
                () => isActiveAndEnabled && mapRoot != null && mapRoot.gameObject.activeInHierarchy
                    && battleController == null,
                // This host has no separate animated loading splash. Its entry
                // barrier waits for the actual shared world and camera load.
                () => mainlineSharedWorld?.IsLoaded == true && mainlineSharedLoading == null
                    && (nativeWorldCamera == null || nativeWorldCamera.IsReady),
                () => Time.timeAsDouble, ResetStoryWaitMask, SetStoryWaitMask);
    }
}
