using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        private sealed partial class FurnitureStories
        {
            [Serializable] private sealed class HintEntry { public string Key, Text; }
            [Serializable] private sealed class HintDocument { public string Manifest; public HintEntry[] Entries; }
            private Dictionary<string, string> maskHints;
            private string LocalizeStoryMask(string key)
            {
                if (maskHints == null)
                {
                    var asset = Resources.Load<TextAsset>("StoryUI/initial-mask-hints");
                    var data = asset ? JsonUtility.FromJson<HintDocument>(asset.text) : null;
                    if (data == null || data.Manifest != "911_156995" || data.Entries == null)
                        throw new InvalidOperationException("Selected original onboarding mask hints are unavailable.");
                    maskHints = data.Entries.ToDictionary(entry => entry.Key, entry => entry.Text);
                }
                return maskHints.TryGetValue(key, out var text) ? text : home.catalog.LocalizedText(key, key);
            }
        }
    }
}
