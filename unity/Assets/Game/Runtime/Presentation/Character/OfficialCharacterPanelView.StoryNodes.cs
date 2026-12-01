using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Presentation.Character
{
    public sealed partial class OfficialCharacterPanelView
    {
        public void BindNativeEquipment(Zjcs.Offline.EquipmentUI.IOfflineCharacterEquipmentWindows windows)
            => equipSlots.BindNativeWindows(windows);

        public bool HasStoryPopup => activeDialog || propPanels != null && propPanels.HasDialog
            || rankPanel != null && rankPanel.IsOpen || equipSlots != null && equipSlots.HasStoryPopup
            || skillPanel != null && skillPanel.HasStoryPopup || wardrobeView != null && wardrobeView.HasStoryPopup;

        public void BindStoryNodes(IProfessionStoryNodeRegister manager)
        {
            Zjcs.Offline.Story.StoryUiRegistrations.Bind(
                Resources.Load<TextAsset>("StoryUI/initial-character-registrations"), "CharacterPanel",
                path => Node(path)?.gameObject, manager);
            skillPanel.BindStoryNodes(manager);
        }
    }
}
