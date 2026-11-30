using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.Skills;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Presentation.Character
{
    public sealed partial class CharacterSkillPanel
    {
        internal bool HasStoryPopup => promoteDialog || detailDialog || pieceDialog || mergeDialog
            || resultDialog || confirmationDialog || recommendDialog || auxiliaryDialog || petSkillDetailDialog
            || skillVideoDialog || resultReport != null && resultReport.IsOpen;

        private IProfessionStoryNodeRegister storyNodeRegister;
        public int StoryListType => listType;
        public event Action StorySkillDetailOpened;
        public event Action StorySkillEquipped;

        // WearSkillNode inspects plan 0 and the actual formal skill list. The
        // guide never installs an item or chooses a substitute for the player.
        public int[] StoryEmptySkillSlots(int itemType)
        {
            int[] slots = itemType == ActiveSkillItemType ? progression.Player.Skills.Plans[0].ActiveSkills
                : itemType == PassiveSkillItemType ? progression.Player.Skills.Plans[0].PassiveSkills
                : throw new ArgumentOutOfRangeException(nameof(itemType));
            return Enumerable.Range(0, slots.Length).Where(index => slots[index] == 0).ToArray();
        }

        public int StoryWearableSkillCount(int itemType)
        {
            int[] equipped = itemType == ActiveSkillItemType ? progression.Player.Skills.Plans[0].ActiveSkills
                : progression.Player.Skills.Plans[0].PassiveSkills;
            return progression.Player.Skills.Skills.Count(item => item != null && item.Rank > 0
                && progression.SkillDefinition(item.ClassId)?.ItemType == itemType
                && !equipped.Contains(item.ClassId)
                && OfflineSkillProgression.IsAvailableFor(progression.SkillDefinition(item.ClassId), progression.SkillContext()));
        }

        public Button StorySkillTab(int itemType)
        {
            string namePart = itemType == ActiveSkillItemType ? "ActiveSkillTab" : "PassiveSkillTab";
            return buttons.Values.FirstOrDefault(value => value && value.name.Contains(namePart));
        }

        public RectTransform StoryFirstSkillItem => listRows.Count == 0 || !listRows[0]
            ? null : listRows[0].GetComponentsInChildren<RectTransform>()
                .FirstOrDefault(value => value.name.StartsWith("SkillListItem_", StringComparison.Ordinal));

        public RectTransform StorySkillSlot(int itemType, int slot)
        {
            var group = itemType == ActiveSkillItemType ? activeGroup : passiveGroup;
            return group.Cast<Transform>().Where(value => value.name.StartsWith("SkillContentPanelSkillGroupItem", StringComparison.Ordinal)
                || value.GetComponent<Button>()).ElementAt(slot) as RectTransform;
        }

        private void BindSkillDetailStoryNodes(Dictionary<string, RectTransform> dialogNodes)
        {
            if (storyNodeRegister == null) return;
            Zjcs.Offline.Story.StoryUiRegistrations.Bind(
                Resources.Load<TextAsset>("StoryUI/initial-character-registrations"), "SkillPanelSkillDetailDialog",
                path => dialogNodes.TryGetValue(path, out var target) ? target.gameObject : null, storyNodeRegister);
            StorySkillDetailOpened?.Invoke();
        }
        public void BindStoryNodes(IProfessionStoryNodeRegister manager)
        {
            storyNodeRegister = manager;
            if (!panel || manager == null) return;
            Zjcs.Offline.Story.StoryUiRegistrations.Bind(
                Resources.Load<TextAsset>("StoryUI/initial-character-registrations"), "CharacterPanelSkillPanel",
                path => nodes.TryGetValue(path, out RectTransform node) ? node.gameObject : null, manager);
        }
    }
}
