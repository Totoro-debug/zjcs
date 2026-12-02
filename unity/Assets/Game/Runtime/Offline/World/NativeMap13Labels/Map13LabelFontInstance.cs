using System;
using TMPro;
using Zjcs.Offline.World.NativeLabelResources;
using Zjcs.Official.World.NativeLabelUI;

namespace Zjcs.Offline.World.NativeMap13Labels
{
    public sealed class Map13LabelFontInstance : IMultiLanguageFontService, IDisposable
    {
        private readonly MainlineLabelFontInstance instance;

        public Map13LabelFontInstance(TMP_FontAsset source) =>
            instance = new MainlineLabelFontInstance(source);

        public TMP_FontAsset Font => instance.Font;
        public MultiLanguageFontAsset GetMultiLanguageFontAsset() => new MultiLanguageFontAsset(Font);
        public void Dispose() => instance.Dispose();
    }
}
