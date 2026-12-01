using System;
using System.Collections.Generic;
using System.Globalization;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Offline.Progression;

namespace Zjcs.Offline.HomeTaskUI
{
    // Original commission-rule text and the original generic rule window.
    // Refresh time follows the shared, user-confirmed local schedule.
    public sealed class OfflineHomeTaskRuleAssets : ScriptableObject, IProfessionRuleTipData
    {
        public GameObject Prefab;
        public TextAsset Configuration;
        [Serializable] sealed class Definition
        {
            public string ruleKey, titleKey;
            public string[] tipKeys;
            public bool hideTimeZone;
            public TextRow[] texts;
        }
        [Serializable] sealed class TextRow { public string key, text; }
        Definition definition;
        Dictionary<string, string> texts;
        WorldTextReplacer replacer;

        public static OfflineHomeTaskRuleAssets LoadDefault()
        {
            var result = Resources.Load<OfflineHomeTaskRuleAssets>("Home/OfflineHomeTaskRuleAssets");
            if (!result || !result.Prefab || !result.Configuration)
                throw new InvalidOperationException("Original commission-rule window is unbound.");
            return result;
        }

        void Load()
        {
            if (definition != null) return;
            var parsed = JsonUtility.FromJson<Definition>(Configuration.text);
            if (parsed.ruleKey != "CommissionTaskRule" || string.IsNullOrEmpty(parsed.titleKey)
                || parsed.tipKeys == null || parsed.tipKeys.Length == 0 || parsed.texts == null)
                throw new InvalidOperationException("Original commission-rule definition is incomplete.");
            var language = new Dictionary<string, string>(StringComparer.Ordinal);
            foreach (var row in parsed.texts) language.Add(row.key, row.text);
            if (!language.ContainsKey(parsed.titleKey) || !language.ContainsKey("time_format")
                || !language.ContainsKey("time_zone_format"))
                throw new InvalidOperationException("Original commission-rule language is incomplete.");
            foreach (string key in parsed.tipKeys)
                if (!language.ContainsKey(key)) throw new InvalidOperationException("Original commission-rule body is absent: " + key);
            definition = parsed;
            texts = language;
            replacer = new WorldTextReplacer(Raw);
            replacer.Register("DailyResetTime", () => string.Format(Raw("time_format"),
                OfflineRefreshClock.TimeOfDay.Hours.ToString(CultureInfo.InvariantCulture),
                OfflineRefreshClock.TimeOfDay.Minutes.ToString("D2", CultureInfo.InvariantCulture)));
            replacer.Register("TimeZone", () => {
                if (definition.hideTimeZone) return string.Empty;
                double hours = TimeZoneInfo.Local.GetUtcOffset(DateTime.Now).TotalHours;
                string offset = (hours >= 0 ? "+" : string.Empty) + hours.ToString("0.##", CultureInfo.InvariantCulture);
                return string.Format(Raw("time_zone_format"), offset);
            });
        }

        string Raw(string key) => texts.TryGetValue(key, out var value) ? value : key;
        public string Text(string key) { Load(); return replacer.ReplaceText(Raw(key)); }
        void RequireRule(string key)
        {
            Load();
            if (key != definition.ruleKey) throw new ArgumentException("This catalog contains the original commission rule.", nameof(key));
        }
        public string GetTitleKey(string key) { RequireRule(key); return definition.titleKey; }
        public IReadOnlyList<string> GetTipsKey(string key) { RequireRule(key); return Array.AsReadOnly(definition.tipKeys); }
    }
}
