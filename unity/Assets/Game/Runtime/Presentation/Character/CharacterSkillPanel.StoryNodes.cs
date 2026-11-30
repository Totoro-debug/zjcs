using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Presentation.Character
{
    public sealed partial class CharacterSkillPanel
    {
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
