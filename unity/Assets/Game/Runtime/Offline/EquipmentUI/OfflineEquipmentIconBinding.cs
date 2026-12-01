using System;
using TMPro;
using UnityEngine;
using Zjcs.Official.EquipmentUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Offline.EquipmentUI
{
    // UIUtils.Instantiate injects the scene container before original lifecycle
    // callbacks run. Keep that order for the common equipment icon and cells.
    public static class OfflineEquipmentIconBinding
    {
        public static void Bind(GameObject root, IProfessionItemIconContext items,
            IEquipmentIconServices services, IItemIconAttachmentManager attachments,
            Func<string, string> localize, Func<TMP_FontAsset> font, IProfessionSoundHost sound)
        {
            if (!root || items == null || services == null || attachments == null
                || localize == null || font == null || sound == null) throw new ArgumentNullException();
            if (root.activeInHierarchy)
                throw new InvalidOperationException("Bind original equipment icons before activation.");
            foreach (var icon in root.GetComponentsInChildren<ItemIcon>(true)) icon.Bind(items);
            foreach (var icon in root.GetComponentsInChildren<ItemIconEquip>(true)) icon.Services = services;
            foreach (var cell in root.GetComponentsInChildren<EquipLockUI>(true)) cell.Services = services;
            foreach (var cell in root.GetComponentsInChildren<ItemIconMiniGem>(true)) cell.Services = services;
            foreach (var attachment in root.GetComponentsInChildren<ItemIconAttachment>(true)) attachment.Bind(attachments);
            BindTextAndSound(root, localize, font, sound);
        }

        internal static void BindTextAndSound(GameObject root, Func<string, string> localize,
            Func<TMP_FontAsset> font, IProfessionSoundHost sound)
        {
            var originalRegionalFont = font();
            if (!originalRegionalFont) throw new InvalidOperationException("Original equipment language font is unavailable.");
            // Outline components build meshes during OnEnable, before the
            // language components can apply their regional font provider.
            foreach (var label in root.GetComponentsInChildren<TMP_Text>(true)) label.font = originalRegionalFont;
            foreach (var label in root.GetComponentsInChildren<WorldMultiLanguageText>(true))
            {
                label.Localizer = localize;
                label.FontProvider = font;
            }
            foreach (var click in root.GetComponentsInChildren<UIClickSound>(true)) click.AkEvent.InstanceHost = sound;
        }
    }
}
