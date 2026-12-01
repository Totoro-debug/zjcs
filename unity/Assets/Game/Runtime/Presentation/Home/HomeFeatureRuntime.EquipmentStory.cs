using System;
using System.Collections;
using System.Threading;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Official.EquipmentUI;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        private sealed partial class FurnitureStories
        {
            private IEnumerator WaitSelectFirstEquipment(JObject data)
            {
                var window = home.hud?.FindCharacterStoryWindow("Character/CharacterPanelEquipListPanel");
                var panel = window ? window.GetComponent<CharacterPanelEquipListPanel>() : null;
                if (!panel)
                {
                    Debug.LogError("[Story] SelectFirstEquipNode can`t find panel:CharacterPanelEquipListPanel");
                    yield break;
                }
                panel.DisableScrollDrag();
                var manager = EnsureMaskHost().Manager;
                using (var cancel = new CancellationTokenSource())
                {
                    try
                    {
                        manager.Reset();
                        manager.SetInvisibleMask(true);
                        var first = panel.GetFirstEquipSlot(cancel.Token).GetAwaiter();
                        while (!first.IsCompleted) yield return null;
                        manager.OpenRectMask(first.GetResult(), ReadMaskSetting(data["MaskSetting"]));
                        manager.SetInvisibleMask(false);
                        // StoryActionWaitWindowOpen observes the native compare
                        // controller. It never selects, wears or acknowledges it.
                        while (true)
                        {
                            var comparison = home.hud?.FindCharacterStoryWindow("Character/CharacterPanelEquipComparePanel");
                            if (comparison && comparison.GetComponent<CharacterPanelEquipComparePanel>()) break;
                            yield return null;
                        }
                    }
                    finally
                    {
                        cancel.Cancel();
                        if (panel) panel.EnableScrollDrag();
                        manager.SetInvisibleMask(false);
                        manager.CloseRectMask();
                    }
                }
            }
        }
    }
}
