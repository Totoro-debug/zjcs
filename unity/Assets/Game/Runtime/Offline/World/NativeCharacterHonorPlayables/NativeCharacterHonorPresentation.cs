using System;
using TMPro;
using UnityEngine;
using Zjcs.Official.ActivityBattleUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Offline.World.NativeCharacterHonorPlayables
{
    // Invoke while the shared playable factory still owns the inactive tree.
    public sealed class NativeCharacterHonorPresentation
    {
        private readonly IFontAssetFontService fonts;
        private readonly IProfessionImageResourceLoader resources;
        private readonly Func<string,string> localizer;
        public NativeCharacterHonorPresentation(IFontAssetFontService fonts,IProfessionImageResourceLoader resources,Func<string,string> localizer)
        {
            this.fonts=fonts??throw new ArgumentNullException(nameof(fonts));
            this.resources=resources??throw new ArgumentNullException(nameof(resources));
            this.localizer=localizer??throw new ArgumentNullException(nameof(localizer));
        }
        public void BindTree(GameObject tree)
        {
            foreach(var text in tree.GetComponentsInChildren<TMP_Text>(true))fonts.SetupFont(text.font);
            foreach(var text in tree.GetComponentsInChildren<WorldMultiLanguageText>(true))text.Localizer=localizer;
            foreach(var material in tree.GetComponentsInChildren<MultiFontTextMaterial>(true))material.Configure(fonts,resources);
        }
    }
}
