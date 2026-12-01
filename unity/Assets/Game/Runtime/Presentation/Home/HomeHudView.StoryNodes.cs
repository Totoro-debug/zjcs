using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeHudView
    {
        private Zjcs.Presentation.World.NativeStoryUiBindings characterStoryWindows;

        // StoryUtils.IsAllNoTipWinClosed checks popup Panels/Dialogs. CharacterPanel
        // and its skill/appearance children belong to the main tab, not that stack.
        internal bool AnyStoryPopupOpen => HomeModalOpen || LastModalPopupWindowIgnoringTips(panelsAndDialogsOnly: true)
            || CharacterPageOpen && characterRoot.GetComponent<Zjcs.Presentation.Character.OfficialCharacterPanelView>().HasStoryPopup;

        internal GameObject FindCharacterStoryWindow(string path) => characterStoryWindows?.FindWindow(path)
            ?? (canvas ? new Zjcs.Presentation.World.NativeStoryUiBindings(canvas.transform).FindWindow(path) : null);
        internal Zjcs.Presentation.Character.CharacterSkillPanel StorySkillPanel => characterRoot
            ? characterRoot.GetComponentInChildren<Zjcs.Presentation.Character.CharacterSkillPanel>(true) : null;

        internal void BindStoryNodes()
        {
            if (!(host.NativeStorageStoryNodes is IProfessionStoryNodeRegister manager))
                throw new System.InvalidOperationException("The shared Home story registration bridge is unavailable.");
            Zjcs.Offline.Story.StoryUiRegistrations.Bind(
                Resources.Load<TextAsset>("StoryUI/initial-character-registrations"), "PublicBottomBar",
                path => bottomRenderer.Find(path), manager);
        }

        private void BindCharacterStoryNodes()
        {
            if (characterStoryWindows == null)
                characterStoryWindows = new Zjcs.Presentation.World.NativeStoryUiBindings(characterRoot.transform);
            if (host.NativeStorageStoryNodes is IProfessionStoryNodeRegister manager)
                characterRoot.GetComponent<Zjcs.Presentation.Character.OfficialCharacterPanelView>().BindStoryNodes(manager);
        }
    }
}
