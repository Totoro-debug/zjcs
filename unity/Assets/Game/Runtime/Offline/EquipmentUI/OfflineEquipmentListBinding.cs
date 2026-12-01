using System;
using TMPro;
using UnityEngine;
using Zjcs.Official.EquipmentUI;
using Zjcs.Official.ProfessionUI;
using StoryNodeRegister = Zjcs.Official.StoryNodes.StoryNodeRegister;
using Object = UnityEngine.Object;

namespace Zjcs.Offline.EquipmentUI
{
    public static class OfflineEquipmentListBinding
    {
        public static CharacterPanelEquipListPanel Bind(GameObject root, IEquipmentListServices services,
            IProfessionWindowService windows, Func<string, string> localize, Func<TMP_FontAsset> font,
            IProfessionSoundHost sound, Action<GameObject> configureNative)
        {
            if (!root || services == null || windows == null || localize == null || font == null
                || sound == null || configureNative == null) throw new ArgumentNullException();
            if (root.activeInHierarchy)
                throw new InvalidOperationException("Bind the original equipment list before activation.");
            var panel = root.GetComponent<CharacterPanelEquipListPanel>();
            if (!panel || !panel.myScrollRect || !panel.myScrollRect.DefaultPrefabSource.Prefab)
                throw new InvalidOperationException("Original equipment list and loop row are unavailable.");
            panel.Services = services;
            foreach (var node in root.GetComponentsInChildren<StoryNodeRegister>(true))
                node.NodeRegisterManager = services.StoryNodes;
            foreach (var close in root.GetComponentsInChildren<CloseWindowBtn>(true)) close.Init(windows);
            configureNative(root);
            OfflineEquipmentIconBinding.BindTextAndSound(root, localize, font, sound);
            // The original default pool instantiates through UIUtils and injects
            // the owning scene container before row OnEnable/Start/ProvideData.
            panel.myScrollRect.DefaultPrefabSource.InstantiatePrefab = (prefab, parent, world) =>
            {
                if (!parent || parent.gameObject.activeInHierarchy)
                    throw new InvalidOperationException("Original loop rows require their inactive pool root.");
                var instance = Object.Instantiate(prefab, parent, world);
                try
                {
                    var row = instance.GetComponent<CharacterPanelEquipListPanelItem>();
                    if (!row) throw new InvalidOperationException("Original equipment loop row controller is unavailable.");
                    row.Services = services;
                    foreach (var node in instance.GetComponentsInChildren<StoryNodeRegister>(true))
                        node.NodeRegisterManager = services.StoryNodes;
                    configureNative(instance);
                    OfflineEquipmentIconBinding.BindTextAndSound(instance, localize, font, sound);
                    return instance;
                }
                catch { Object.Destroy(instance); throw; }
            };
            return panel;
        }
    }
}
