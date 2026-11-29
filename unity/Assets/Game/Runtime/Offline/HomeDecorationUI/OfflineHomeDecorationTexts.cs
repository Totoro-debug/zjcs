using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;

namespace Zjcs.Offline.HomeDecorationUI
{
    public sealed class OfflineHomeDecorationTexts
    {
        [Serializable] sealed class Row { public string key, text; }
        [Serializable] sealed class Data { public Row[] texts; }
        readonly Dictionary<string, string> texts;
        public OfflineHomeDecorationTexts(TextAsset source)
        {
            if (!source) throw new InvalidOperationException("Original decoration text table is unbound.");
            var rows = JsonUtility.FromJson<Data>(source.text)?.texts;
            if (rows == null || rows.Any(row => row == null || string.IsNullOrEmpty(row.key) || row.text == null))
                throw new InvalidDataException("Original decoration text entries are invalid.");
            texts = rows.ToDictionary(row => row.key, row => row.text, StringComparer.Ordinal);
        }
        public static OfflineHomeDecorationTexts LoadDefault() => new OfflineHomeDecorationTexts(
            Resources.Load<TextAsset>("Home/Decoration/texts"));
        // Selected LocalizationTextService.GetMissingKeyText returns its key.
        public string Text(string key) => string.IsNullOrEmpty(key) ? string.Empty : texts.TryGetValue(key, out var text) ? text : key;
    }
}
