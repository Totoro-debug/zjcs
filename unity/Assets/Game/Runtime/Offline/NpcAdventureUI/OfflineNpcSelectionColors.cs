using System;
using System.Linq;
using UnityEngine;
using P = Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.NpcAdventureUI
{
    public sealed class OfflineNpcSelectionColors : P.IProfessionItemColors
    {
        [Serializable] sealed class Envelope { public string manifest;public Palette colors; }
        [Serializable] sealed class Palette { public Color Green,White;public TextConfig TextColorConfig; }
        [Serializable] sealed class TextConfig { public Theme[] TextColorLists; }
        [Serializable] sealed class Theme { public int ThemeColorType;public int[] TypeList;public Value[] TextColors; }
        [Serializable] sealed class Value { public Color Color; }
        readonly Palette data;
        public OfflineNpcSelectionColors(TextAsset configuration)
        {
            if(!configuration)throw new ArgumentNullException(nameof(configuration));
            var source=JsonUtility.FromJson<Envelope>(configuration.text);
            if(source==null || string.IsNullOrEmpty(source.manifest) || source.colors?.TextColorConfig?.TextColorLists==null)
                throw new InvalidOperationException("Bind the current native item color configuration.");
            data=source.colors;
        }
        public Color Green => data.Green;
        public Color White => data.White;
        public Color LightRed => GetTextColor(P.ThemeColorType.Light,P.ColorType.Red);
        public Color GetTextColor(P.ThemeColorType theme,P.ColorType type)
        {
            var row=data.TextColorConfig.TextColorLists.Single(value=>value.ThemeColorType==(int)theme);
            int index=Array.IndexOf(row.TypeList,(int)type);
            if(index<0)throw new InvalidOperationException("The native item text color is absent.");
            return row.TextColors[index].Color;
        }
    }
}
