using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;

namespace Zjcs.Offline.CookingUI
{
    public sealed class OfflineCookingDetailAssets : ScriptableObject
    {
        [Serializable] private sealed class Text { public string Key, Value; }
        [Serializable] private sealed class Data { public string Manifest; public Text[] Texts; }
        public GameObject Cooking, Formula, Efficiency;
        public TextAsset Texts;
        private Dictionary<string, string> words;
        public IReadOnlyDictionary<string, string> Words
        {
            get {
                if (words != null) return words;
                if (!Cooking || !Formula || !Efficiency || !Texts)
                    throw new InvalidOperationException("Original cooking detail assets are unbound.");
                var data = JsonUtility.FromJson<Data>(Texts.text);
                if (data == null || string.IsNullOrEmpty(data.Manifest) || data.Texts == null)
                    throw new InvalidOperationException("Use the fixed current cooking detail words.");
                return words = data.Texts.ToDictionary(row => row.Key, row => row.Value);
            }
        }
        public static OfflineCookingDetailAssets LoadDefault()
            => Resources.Load<OfflineCookingDetailAssets>("Cooking/NativeDetail/OfflineCookingDetailAssets")
                ?? throw new InvalidOperationException("Original cooking detail windows are unavailable.");
    }
}
