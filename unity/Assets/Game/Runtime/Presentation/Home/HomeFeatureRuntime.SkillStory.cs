using System;
using System.Collections;
using Newtonsoft.Json.Linq;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using Zjcs.Offline.HomeStoryDialog;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        private sealed partial class FurnitureStories
        {
            // Original WearSkillNode: tab -> first displayed item -> EquipBtn
            // -> the initially empty slot -> actual skill update, for each type.
            private IEnumerator WaitWearSkills(JObject data)
            {
                string key = (string)data["CharacterSkillPanelKey"];
                if (!home.NativeStorageStoryNodes.GetNode(key))
                    throw new InvalidOperationException("Original character skill story node is not registered: " + key);
                var panel = home.hud?.StorySkillPanel;
                if (!panel || !panel.IsOpen)
                    throw new InvalidOperationException("Original character skill panel is not open.");
                var manager = EnsureMaskHost().Manager;
                manager.Reset();
                bool detailOpened = false, equipped = false;
                Action detail = () => detailOpened = true;
                Action skillUpdate = () => equipped = true;
                Button waitingButton = null;
                UnityAction clicked = null;
                panel.StorySkillDetailOpened += detail;
                panel.StorySkillEquipped += skillUpdate;
                try
                {
                    foreach (var value in (JArray)data["ItemTypes"])
                    {
                        int type = (int)value;
                        int[] emptySlots = panel.StoryEmptySkillSlots(type);
                        int count = Math.Min(emptySlots.Length, panel.StoryWearableSkillCount(type));
                        if (count == 0) continue;
                        if (panel.StoryListType != type)
                        {
                            var tab = panel.StorySkillTab(type);
                            if (!tab) throw new InvalidOperationException("Original skill category tab is unavailable: " + type);
                            manager.OpenRectMask(tab, ReadMaskSetting(data["SwitchTabMaskSet"]));
                            while (panel.StoryListType != type) yield return null;
                            manager.CloseRectMask();
                        }
                        for (int index = 0; index < count; index++)
                        {
                            if (!panel.StoryFirstSkillItem) break;
                            yield return null; // Original DelayFrame(1).
                            manager.OpenRectMask(panel.StoryFirstSkillItem, ReadMaskSetting(data["SelectSkillMaskSet"]));
                            detailOpened = false;
                            while (!detailOpened) yield return null;
                            var buttonNode = home.NativeStorageStoryNodes.GetNode("SkillDetailDialogPanel.EquipBtn");
                            waitingButton = buttonNode ? buttonNode.GetComponent<Button>() : null;
                            if (!waitingButton) throw new InvalidOperationException("Original skill detail EquipBtn is unavailable.");
                            manager.OpenRectMask(waitingButton, ReadMaskSetting(data["WearSkillButtonMaskSet"]));
                            bool doneClick = false;
                            clicked = () => doneClick = true;
                            waitingButton.onClick.AddListener(clicked);
                            while (!doneClick) yield return null;
                            if (waitingButton) waitingButton.onClick.RemoveListener(clicked);
                            waitingButton = null;
                            clicked = null;
                            manager.OpenRectMask(panel.StorySkillSlot(type, emptySlots[index]),
                                ReadMaskSetting(data["SkillEmptySlotMaskSet"]));
                            equipped = false;
                            while (!equipped) yield return null;
                            manager.CloseRectMask();
                        }
                    }
                }
                finally
                {
                    if (waitingButton && clicked != null) waitingButton.onClick.RemoveListener(clicked);
                    if (panel)
                    {
                        panel.StorySkillDetailOpened -= detail;
                        panel.StorySkillEquipped -= skillUpdate;
                    }
                    manager.CloseRectMask();
                }
            }
        }
    }
}
