using System;
using System.Collections;
using System.IO;
using UnityEngine;
using Zjcs.Offline.Story;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        [Serializable] private sealed class StoryStateWaitFields
        {
            public int NeedMask, ActionType, Revert;
        }

        private void StartStoryStateWait(Map10RuntimeStoryNode node)
        {
            var fields = JsonUtility.FromJson<StoryStateWaitFields>(node.sourceJson);
            if (fields == null) throw new InvalidDataException("Original story wait parameters are missing.");
            IEnumerator wait;
            if (node.type == "WaitEnterGameNode")
            {
                // Begin constructs the local battle synchronously. IsInitialized
                // is published only after scene, HUD, camera, speed and audio setup;
                // this host has no asynchronous loading splash to close afterward.
                wait = StoryStateWaits.EnterGame(() => battleController != null && battleController.IsInitialized,
                    () => Time.timeAsDouble, ResetStoryWaitMask, SetStoryWaitMask, fields.NeedMask != 0);
            }
            else
            {
                // The current island graph queries Common.ActionType.Move (1).
                // Read the shared navigation owner, never a duplicated story timer.
                if (fields.ActionType != 1)
                    throw new InvalidDataException("Bind the original action agent for story action " + fields.ActionType);
                wait = StoryStateWaits.PlayerAction(() => navigation.IsMoving, fields.Revert != 0,
                    () => Time.timeAsDouble, ResetStoryWaitMask, SetStoryWaitMask, fields.NeedMask != 0);
            }
            StartStoryWait(ContinueStoryAfterUi(wait, node));
        }

        private void ResetStoryWaitMask()
        {
            _ = StoryUi;
            storyMasks.Manager.Reset();
        }

        private void SetStoryWaitMask(bool active) => storyMasks.Manager.SetInvisibleMask(active);
    }
}
