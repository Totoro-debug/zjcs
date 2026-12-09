using System;
using UnityEngine;
using Zjcs.Official.StoryUiEnvironment;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        [Serializable] private sealed class StoryUiEnvironmentFields
        {
            public int HideMainUI, InStoryMode;
            public int IsHideOtherUI = 1, IsNeedHideOtherUI = 1;
        }
        private Map10RuntimeStoryNode graphDialogueSourceNode;
        private void ApplyNativeStoryStartUi(Map10RuntimeStoryNode node)
        {
            if (hud.ui.NativeWindows == null) return;
            var fields = JsonUtility.FromJson<StoryUiEnvironmentFields>(node.sourceJson);
            var ui = hud.ui.NativeWindows.SceneUi;
            storyWorldUiHidden = fields.HideMainUI != 0;
            ui.Main.Apply(new StoryPlayMainUIEnvParam { NodeId = node.id, IsForce = true, IsHide = fields.HideMainUI != 0 });
            ui.Other.Apply(new StoryPlayEnvOtherUIParam { RefSource = activeStory.key, IsShow = fields.InStoryMode == 0 });
        }
        private void ApplyNativeStoryDialogUi(Map10RuntimeStoryNode node, bool entering)
        {
            if (hud.ui.NativeWindows == null) return;
            var fields = JsonUtility.FromJson<StoryUiEnvironmentFields>(node.sourceJson);
            bool hide = node.type == "OptionDialogNode" ? fields.IsNeedHideOtherUI != 0 : fields.IsHideOtherUI != 0;
            if (hide) hud.ui.NativeWindows.SceneUi.Main.Apply(new StoryPlayMainUIEnvParam { NodeId = node.id, IsHide = entering });
        }
        private bool ApplyNativeStoryUiHidden(bool hidden)
        {
            if (hud.ui.NativeWindows == null) return false;
            storyWorldUiHidden = hidden;
            var ui = hud.ui.NativeWindows.SceneUi;
            ui.Main.Apply(new StoryPlayMainUIEnvParam { IsForce = true, IsHide = hidden });
            ui.Other.Apply(new StoryPlayEnvOtherUIParam { RefSource = activeStory?.key, IsShow = !hidden });
            return true;
        }
    }
}
