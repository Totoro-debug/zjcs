using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Presentation.Character
{
    public sealed partial class OfficialCharacterPanelView
    {
        public void BindStoryNodes(IProfessionStoryNodeRegister manager)
        {
            Zjcs.Offline.Story.StoryUiRegistrations.Bind(
                Resources.Load<TextAsset>("StoryUI/initial-character-registrations"), "CharacterPanel",
                path => Node(path)?.gameObject, manager);
            skillPanel.BindStoryNodes(manager);
        }
    }
}
