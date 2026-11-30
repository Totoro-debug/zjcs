using System;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Presentation.Inventory
{
    public sealed partial class OfficialInventoryPanelView
    {
        // Resolve the original serialized registration lists against the retained
        // original hierarchy. The shared component owns enable/disable registration.
        public void BindStoryNodes(IProfessionStoryNodeRegister manager)
        {
            if (manager == null) throw new ArgumentNullException(nameof(manager));
            var resource = Resources.Load<TextAsset>("Inventory/story-nodes");
            if (!resource) throw new InvalidOperationException("Original inventory story registrations are unavailable.");
            GameObject Resolve(string path)
            {
                if (path == null) return null;
                if (!nodes.TryGetValue(path, out RectTransform target) || !target)
                    throw new InvalidOperationException("Original inventory story hierarchy differs: " + path);
                return target.gameObject;
            }
            Zjcs.Offline.Story.StoryUiRegistrations.Bind(resource, "PlayerBagPanel", Resolve, manager);
        }
    }
}
