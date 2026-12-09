using Zjcs.Presentation.World;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        private sealed partial class FurnitureStories
        {
            private string LocalizeStoryMask(string key)
                => NativeStoryMaskHost.LocalizeInitialHint(key) ?? home.catalog.LocalizedText(key, key);
        }
    }
}
