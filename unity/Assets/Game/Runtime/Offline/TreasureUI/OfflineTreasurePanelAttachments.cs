using System;
using UnityEngine;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.TreasureUI
{
    // Fragment rows use the original PieceTip template; every other attachment
    // remains with the scene's shared item owner, including its original pools.
    public sealed class OfflineTreasurePanelAttachments : IItemIconAttachmentManager, IDisposable
    {
        readonly IItemIconAttachmentManager common;
        readonly ItemIconAttachmentManager pieces;
        public OfflineTreasurePanelAttachments(IItemIconAttachmentManager common)
        {
            this.common = common ?? throw new ArgumentNullException(nameof(common));
            var config = Resources.Load<ItemIconAttachmentConfig>("Treasure/NativePanelRows/OriginalPanelAttachmentConfig");
            var images = Resources.Load<OfflineProfessionImageCatalog>("Treasure/NativePanelRows/OriginalPanelAttachmentImages");
            if (!config || !images) throw new InvalidOperationException("Original fragment row attachments are unavailable.");
            pieces = new ItemIconAttachmentManager(new OfflineProfessionImageResourceLoader(images), () => config, new GAction());
        }
        IItemIconAttachmentManager Owner(ItemIconAttachmentType type) => type == ItemIconAttachmentType.PieceTip ? pieces : common;
        public GameObject GetAttachment(ItemIconAttachmentType type, Transform parent, bool active) => Owner(type).GetAttachment(type, parent, active);
        public void RecycleAttachment(ItemIconAttachmentType type, ItemIconAttachmentCell cell) => Owner(type).RecycleAttachment(type, cell);
        public void Dispose() => pieces.Dispose();
    }
}
