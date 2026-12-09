using System;
using UnityEngine;
using Zjcs.Official.CookingUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.CookingUI
{
    // Cooking lists, details and rewards share the same original icon inputs.
    // The scene owns image scopes, attachments and pools for their full lifetime.
    public static class OfflineCookingIconBindings
    {
        public static void Bind(GameObject root, OfflineCookingAssets assets,
            IProfessionItemIconContext items, IItemIconAttachmentManager attachments)
        {
            if (!root || root.activeInHierarchy || !assets || items == null || attachments == null)
                throw new ArgumentException("Bind actual cooking icons and attachments before activation.");
            foreach (var icon in root.GetComponentsInChildren<ItemIcon>(true)) icon.Bind(items);
            foreach (var icon in root.GetComponentsInChildren<ItemIconCooking>(true)) icon.ConfigureCooking(assets.Effect);
            foreach (var attachment in root.GetComponentsInChildren<ItemIconAttachment>(true)) attachment.Bind(attachments);
        }
    }
}
