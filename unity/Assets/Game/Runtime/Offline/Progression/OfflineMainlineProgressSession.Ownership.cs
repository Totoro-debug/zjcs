using System;
using System.IO;
using Zjcs.Offline.State;

namespace Zjcs.Offline.Progression
{
    public sealed partial class OfflineMainlineProgressSession
    {
        // Shared local features must bind the actual selected save owner.
        public bool OwnsProfile(ProfileSlotCatalog slots, string slotId)
            => slots != null && ProfileSlotCatalog.TryParseSlotId(slotId)
                && string.Equals(Path.GetFullPath(savePath), Path.GetFullPath(slots.GetProgressPath(slotId)),
                    StringComparison.OrdinalIgnoreCase);
    }
}
