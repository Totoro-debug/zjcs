using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Offline.ProfessionUI;

namespace Zjcs.Offline.HomeTaskUI
{
    // Packaged addresses for the complete original task window. Task state,
    // navigation and transactions are supplied by its owning profile services.
    public sealed class OfflineHomeTaskWindowAssets : ScriptableObject
    {
        public GameObject Prefab;
        public TextAsset Texts;
        public OfflineProfessionImageCatalog Resources;
        public int DelegateCostItemId;
        public Sprite DelegateCostIcon;
        [Serializable] sealed class TextData { public TextRow[] texts; }
        [Serializable] sealed class TextRow { public string key, text; }
        Dictionary<string, string> language;

        public static OfflineHomeTaskWindowAssets LoadDefault()
        {
            var resources = UnityEngine.Resources.Load<OfflineProfessionImageCatalog>("Home/OfflineHomeTaskWindowResources");
            var result = UnityEngine.Resources.Load<OfflineHomeTaskWindowAssets>("Home/OfflineHomeTaskWindowAssets");
            if (!result || !result.Prefab || !result.Texts || !resources || result.Resources != resources
                || resources.Entries == null || resources.Entries.Length == 0 || result.DelegateCostItemId <= 0 || !result.DelegateCostIcon)
                throw new InvalidOperationException("Original task window resources are unbound.");
            return result;
        }

        public string Text(string key)
        {
            if (language == null)
            {
                if (!Texts) throw new InvalidOperationException("Original task window language is absent.");
                language = new Dictionary<string, string>(StringComparer.Ordinal);
                foreach (var row in JsonUtility.FromJson<TextData>(Texts.text).texts)
                    language.Add(row.key, row.text);
            }
            return language.TryGetValue(key, out var value) ? value : key;
        }
    }
}
