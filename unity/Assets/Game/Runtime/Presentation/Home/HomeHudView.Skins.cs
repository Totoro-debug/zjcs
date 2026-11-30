using System;
using UnityEngine;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeHudView
    {
        private HomeSkinScreenController homeSkin;
        private bool returnToCharacterAfterHomeSkin;

        public void ShowHomeSkins(bool returnToCharacter = false, int previewItemId = -1)
        {
            if (homeSkin != null && homeSkin.IsOpen) return;
            returnToCharacterAfterHomeSkin = returnToCharacter;
            if (returnToCharacter && characterRoot != null) characterRoot.SetActive(false);
            try
            {
                var canonical = GetBedAwards();
                homeSkin = new HomeSkinScreenController(host, this, CanvasTransform, canonical, canonical,
                    nativeFrameScreen, PostPartnerPromptSound, previewItemId);
            }
            catch (Exception error)
            {
                homeSkin = null;
                SetStandardHomeHudVisible(true);
                if (returnToCharacter && characterRoot != null) characterRoot.SetActive(true);
                returnToCharacterAfterHomeSkin = false;
                Debug.LogWarning("Home skin page unavailable: " + error.Message);
                Notify("装潢页面打开失败：" + error.Message);
            }
        }

        internal bool DecorationFunctionLimited(Zjcs.Official.HomeHudUI.FunctionType type)
            => nativeMenuPlayer.IsFunctionLimit(type);

        internal void SetDecorationUIVisible(Zjcs.Official.ProfessionUI.UIBase owner, bool visible)
        {
            SetStandardHomeHudVisible(visible);
            if (nativePlayerPanel == null) return;
            if (visible) nativePlayerPanel.Visibility.TryShow(owner);
            else nativePlayerPanel.Visibility.Hide(owner);
        }

        internal void SetStandardHomeHudVisible(bool visible)
        {
            if (homePanel != null) homePanel.SetActive(visible);
            if (bottomRenderer != null && !string.IsNullOrEmpty(bottomRenderer.RootName))
                bottomRenderer.Find("/" + bottomRenderer.RootName)?.SetActive(visible);
            // The original menu button owns its close animation and lifecycle.
        }

        internal void HomeSkinClosed(HomeSkinScreenController controller)
        {
            if (homeSkin == controller) homeSkin = null;
            SetStandardHomeHudVisible(true);
            if (returnToCharacterAfterHomeSkin && characterRoot != null)
            {
                characterRoot.SetActive(true);
                selectedTab = 0;
                ApplyTabVisuals();
            }
            returnToCharacterAfterHomeSkin = false;
        }

        private void OnCharacterNavigationRequested(string module)
        {
            if (NavigateSkillGiftSource(module)) return;
            if (string.Equals(module, "skill-gacha", StringComparison.Ordinal))
            {
                characterRoot.SetActive(false);
                host.OpenSkillGachaFromSource(() => {
                    characterRoot.SetActive(true);
                    characterRuntime.ReloadProfile();
                });
                return;
            }
            if (!string.Equals(module, "decoration-appearance", StringComparison.Ordinal)) return;
            ShowHomeSkins(true);
        }
    }
}
