using System;
using System.Linq;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.ProfessionUI
{
    public sealed partial class ProfessionNativeUiGraphic : IProfessionPartAnimatedSkeleton
    {
        // The original part controller selects clips from the actual bound rig.
        public string[] AnimationNames
        {
            get { Initialize(false); return State?.Source.AnimationNames.ToArray() ?? Array.Empty<string>(); }
        }
    }
}
