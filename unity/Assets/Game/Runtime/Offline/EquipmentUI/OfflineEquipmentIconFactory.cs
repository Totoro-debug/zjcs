using System;
using TMPro;
using UnityEngine;
using Zjcs.Official.EquipmentUI;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;

namespace Zjcs.Offline.EquipmentUI
{
    public sealed class OfflineEquipmentIconFactory : IDisposable
    {
        private readonly GameObject staging;
        private readonly IProfessionItemIconContext items;
        private readonly IEquipmentIconServices services;
        private readonly IItemIconAttachmentManager attachments;
        private readonly Func<string, string> localize;
        private readonly Func<TMP_FontAsset> font;
        private readonly IProfessionSoundHost sound;

        public OfflineEquipmentIconFactory(IProfessionItemIconContext items, IEquipmentIconServices services,
            IItemIconAttachmentManager attachments, Func<string, string> localize,
            Func<TMP_FontAsset> font, IProfessionSoundHost sound)
        {
            this.items = items ?? throw new ArgumentNullException(nameof(items));
            this.services = services ?? throw new ArgumentNullException(nameof(services));
            this.attachments = attachments ?? throw new ArgumentNullException(nameof(attachments));
            this.localize = localize ?? throw new ArgumentNullException(nameof(localize));
            this.font = font ?? throw new ArgumentNullException(nameof(font));
            this.sound = sound ?? throw new ArgumentNullException(nameof(sound));
            staging = new GameObject("Original equipment icon service injection");
            staging.SetActive(false);
        }

        public GameObject Instantiate(GameObject prefab, Transform parent)
        {
            if (!staging) throw new ObjectDisposedException(nameof(OfflineEquipmentIconFactory));
            if (!prefab || !parent) throw new ArgumentNullException();
            var instance = Object.Instantiate(prefab, staging.transform, false);
            try
            {
                OfflineEquipmentIconBinding.Bind(instance, items, services, attachments, localize, font, sound);
                instance.transform.SetParent(parent, false);
                instance.transform.localPosition = Vector3.zero;
                instance.transform.localRotation = Quaternion.identity;
                instance.transform.localScale = Vector3.one;
                instance.SetActive(true);
                return instance;
            }
            catch { Object.Destroy(instance); throw; }
        }

        public void Dispose() { if (staging) Object.Destroy(staging); }
    }
}
