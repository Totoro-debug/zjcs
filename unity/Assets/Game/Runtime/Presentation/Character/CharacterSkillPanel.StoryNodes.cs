using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Presentation.Character
{
    public sealed partial class CharacterSkillPanel
    {
        internal bool HasStoryPopup => promoteDialog || detailDialog || pieceDialog || mergeDialog
            || resultDialog || confirmationDialog || recommendDialog || auxiliaryDialog || petSkillDetailDialog
            || skillVideoDialog || resultReport != null && resultReport.IsOpen;

        private IProfessionStoryNodeRegister storyNodeRegister;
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
