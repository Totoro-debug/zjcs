using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;

namespace Zjcs.Offline.HomeTaskUI
{
    // Current ClientHandInItemCondition / ClientGameMonsterDestroyCondition and
    // common GameMonsterDestroyCondition. Inventory is presentation readiness;
    // the owning native model supplies the committed instance's scalar progress.
    public sealed class OfflineHomeDelegateTaskDescriptions
    {
        readonly OfflineHomeDelegateTaskData data;
        readonly Func<int, long> itemCount;
        readonly Func<string, string> localize;
        public OfflineHomeDelegateTaskDescriptions(OfflineHomeDelegateTaskData data,
            Func<int, long> itemCount, Func<string, string> localize = null)
        {
            this.data = data ?? throw new ArgumentNullException(nameof(data));
            this.itemCount = itemCount ?? throw new ArgumentNullException(nameof(itemCount));
            this.localize = localize ?? OfflineHomeDelegateTaskTexts.Text;
        }

        public string Description(int classId)
        {
            var condition = (JObject)data.Task(classId).CopyOriginalRow()["FinishCondition"];
            string key = $"task_{classId}_desc";
            switch ((string)condition["_type"])
            {
                case "HandInItemCondition": {
                    var item = ((JObject)condition["Items"])?.Properties().FirstOrDefault();
                    return item == null ? string.Empty : string.Format(localize(key), (long)item.Value,
                        localize($"item_{item.Name}_name"));
                }
                case "GameMonsterDestroyCondition": {
                    var monsters = condition["MonsterIds"] as JArray;
                    return monsters == null || monsters.Count == 0 ? string.Empty
                        : string.Format(localize(key), (int)condition["Count"], localize($"monster_{(int)monsters[0]}"));
                }
                default: throw new NotSupportedException("Original delegate description is unbound: " + condition["_type"]);
            }
        }

        public ConditionDescComponent Progress(int classId, long committedProgress, string metColor, string notMetColor)
        {
            var condition = (JObject)data.Task(classId).CopyOriginalRow()["FinishCondition"];
            string type = (string)condition["_type"];
            long target = type == "HandInItemCondition" ? 1 : (long)condition["Count"];
            var result = new ConditionDescComponent {
                Key = data.Task(classId).ProgressKey,
                TextProcessor = new ColorProcessor(committedProgress >= target ? metColor : notMetColor)
            };
            switch (type)
            {
                case "HandInItemCondition": {
                    var item = ((JObject)condition["Items"]).Properties().First();
                    int id = int.Parse(item.Name, CultureInfo.InvariantCulture);
                    long needed = (long)item.Value;
                    result.Args = new object[] { Math.Min(itemCount(id), needed), needed, new CultureTextArg($"item_{id}_name") };
                    break;
                }
                case "GameMonsterDestroyCondition": {
                    var monsters = condition["MonsterIds"] as JArray;
                    string nameKey = monsters == null || monsters.Count == 0 ? string.Empty : $"monster_{(int)monsters[0]}";
                    result.Args = new object[] { Math.Min(committedProgress, target), (int)condition["Count"], new CultureTextArg(nameKey) };
                    break;
                }
                default: throw new NotSupportedException("Original delegate progress description is unbound: " + type);
            }
            return result;
        }

        // Shared by material and monster conditions: the original processor
        // changes only the named {c} marker; uncolored text remains unchanged.
        sealed class ColorProcessor : IWorldTextProcessor
        {
            readonly string color;
            public ColorProcessor(string color) { this.color = color; }
            public string Process(string text) => string.IsNullOrEmpty(color) ? text : text.Replace("{c}", color);
        }
    }

    public static class OfflineHomeDelegateTaskTexts
    {
        static readonly Lazy<IReadOnlyDictionary<string, string>> words = new Lazy<IReadOnlyDictionary<string, string>>(() => {
            var asset = Resources.Load<TextAsset>("Home/home-delegate-task-texts");
            if (!asset) throw new InvalidOperationException("Original delegate descriptions are unavailable.");
            var value = JObject.Parse(asset.text);
            if (string.IsNullOrEmpty((string)value["manifest"])) throw new FormatException("Review the selected delegate language source.");
            return ((JObject)value["texts"]).Properties().ToDictionary(row => row.Name, row => (string)row.Value, StringComparer.Ordinal);
        });
        public static IReadOnlyDictionary<string, string> Words => words.Value;
        public static string Text(string key) => Words.TryGetValue(key, out var value) ? value : key;
    }
}
