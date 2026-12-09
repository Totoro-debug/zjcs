using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.StoryUiEnvironment;
using Zjcs.Official.WorldUI;

namespace Zjcs.Offline.Story
{
    // UIRootManager's reference set and the selected WorldUIRoot's actual group.
    // Popup containers remain siblings of that group throughout story playback.
    public sealed class NativeStorySceneUi : IStoryUiEnvironmentRoot
    {
        private readonly HashSet<object> hiddenReferences = new HashSet<object>();
        private readonly WorldPanel worldPanel;
        public WorldPanel WorldPanel => worldPanel;
        public CanvasGroup MainCanvasGroup { get; }
        public StoryPlayEnvMainUI Main { get; }
        public StoryPlayEnvOtherUI Other { get; }

        public NativeStorySceneUi(CanvasGroup mainCanvasGroup, WorldPanel panel)
        {
            MainCanvasGroup = mainCanvasGroup ? mainCanvasGroup : throw new ArgumentNullException(nameof(mainCanvasGroup));
            worldPanel = panel ? panel : throw new ArgumentNullException(nameof(panel));
            Main = new StoryPlayEnvMainUI { UIRootManager = this };
            Other = new StoryPlayEnvOtherUI { UIRootManager = this };
        }
        public void SetActiveUIVisible(object reference, bool visible)
        {
            if (!(visible ? hiddenReferences.Remove(reference) : hiddenReferences.Add(reference))) return;
            if (!MainCanvasGroup) return;
            bool show = hiddenReferences.Count <= 0;
            MainCanvasGroup.alpha = show ? 1 : 0;
            MainCanvasGroup.interactable = show;
            MainCanvasGroup.blocksRaycasts = show;
        }
        public void SetOtherUIVisible(object reference, bool visible)
        {
            // This map scope has the original WorldUIRoot. Home roots and the
            // home bottom bar are owned by their own scene services.
            if (worldPanel) { if (visible) worldPanel.ShowUI(); else worldPanel.HideUI(); }
        }
        public void ResetStory()
        {
            Main.Reset();
            Other.Reset();
        }
    }
}
