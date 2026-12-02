using System;
using System.Collections.Generic;
using TMPro;

namespace Zjcs.Offline.ProfessionUI
{
    // TMP resolves named gradient tags through this application-wide registry.
    // Keep original presets rather than replacing tags with approximate colors.
    public static class OfflineProfessionGradientPresets
    {
        public static void Register(IEnumerable<TMP_ColorGradient> presets)
        {
            if (presets == null) throw new ArgumentNullException(nameof(presets));
            foreach (var preset in presets) {
                if (!preset) throw new InvalidOperationException("An original named gradient preset is unbound.");
                MaterialReferenceManager.AddColorGradientPreset(TMP_TextUtilities.GetSimpleHashCode(preset.name), preset);
            }
        }
    }
}
