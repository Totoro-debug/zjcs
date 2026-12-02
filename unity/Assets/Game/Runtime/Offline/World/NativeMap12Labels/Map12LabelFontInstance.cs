using System;
using TMPro;
using Zjcs.Offline.World.NativeLabelResources;
using Zjcs.Official.World.NativeLabelUI;

namespace Zjcs.Offline.World.NativeMap12Labels
{
    public sealed class Map12LabelFontInstance : IMultiLanguageFontService, IDisposable
    {
        private readonly MainlineLabelFontInstance instance;

        public Map12LabelFontInstance(TMP_FontAsset source) =>
            instance = new MainlineLabelFontInstance(source);

        public TMP_FontAsset Font => instance.Font;
        public MultiLanguageFontAsset GetMultiLanguageFontAsset() => new MultiLanguageFontAsset(Font);
        public void Dispose() => instance.Dispose();
    }
}
