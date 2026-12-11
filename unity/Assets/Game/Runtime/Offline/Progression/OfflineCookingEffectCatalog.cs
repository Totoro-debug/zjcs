using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using UnityEngine;
using Zjcs.Combat.Official;
using Zjcs.Offline.Equipment;
using Zjcs.Official.Cooking;

namespace Zjcs.Offline.Progression
{
    public sealed class OfflineCookingEffectCatalog
    {
        [Serializable] private sealed class Hashes { public string Manifest, EffectsSha256, SkillPropertiesSha256; }
        [Serializable] private sealed class Scope { public int Id; public string ConditionJson; }
        [Serializable] private sealed class Property { public int Id; public long Value; }
        [Serializable] private sealed class PropertyLevelRow { public int Level; public Property[] Values; }
        [Serializable] private sealed class PropertyClass { public int ClassId, Minimum, Maximum; public PropertyLevelRow[] Levels; }
        [Serializable] private sealed class PropertyNameRow { public int Id; public string Name; }
        [Serializable] private sealed class Text { public string Key, Value; }
        [Serializable] private sealed class Data
        {
            public string Manifest;
            public int BuffSubRank;
            public CookingDescriptionStatus[] Statuses;
            public Scope[] Scopes;
            public CookingPermanentRecipe[] Recipes;
            public CookingEffectTier[] Tiers;
            public PropertyClass[] Properties;
            public PropertyNameRow[] PropNames;
            public Text[] Texts;
        }
        private static OfflineCookingEffectCatalog shared;
        private readonly Dictionary<int, CookingDescriptionStatus> statuses;
        private readonly Dictionary<int, Dictionary<string, object>> conditions;
        private readonly Dictionary<int, CookingPermanentRecipe> recipes;
        private readonly Dictionary<int, List<CookingEffectTier>> tiers;
        private readonly Dictionary<int, Dictionary<int, Dictionary<int, long>>> properties;
        private readonly Dictionary<int, int> maximumLevels;
        private readonly Dictionary<int, string> propNames;
        private readonly Dictionary<string, string> texts;
        private readonly FightOfficialCombatCatalog skillProperties;
        private readonly int buffSubRank;
        public IReadOnlyDictionary<string, string> Texts => texts;

        public static OfflineCookingEffectCatalog LoadDefault()
        {
            if (shared != null) return shared;
            string Read(string name) => Resources.Load<TextAsset>("Cooking/" + name)?.text
                ?? throw new InvalidOperationException("Current cooking effect input is unbound: " + name);
            return shared = Load(Read("cooking-effects-current"), Read("cooking-skill-properties-current"), Read("cooking-effects-current-hashes"));
        }
        public static OfflineCookingEffectCatalog Load(string effectsJson, string skillJson, string hashesJson)
        {
            var hashes = JsonUtility.FromJson<Hashes>(hashesJson);
            if (hashes == null || string.IsNullOrWhiteSpace(hashes.Manifest))
                throw new InvalidOperationException("Cooking effect input identity is missing.");
            Verify(effectsJson, hashes.EffectsSha256);
            Verify(skillJson, hashes.SkillPropertiesSha256);
            var data = JsonUtility.FromJson<Data>(effectsJson);
            if (data == null || string.IsNullOrWhiteSpace(data.Manifest) || data.Manifest != hashes.Manifest
                || data.Statuses == null || data.Scopes == null || data.Recipes == null
                || data.Tiers == null || data.Properties == null || data.PropNames == null || data.Texts == null)
                throw new InvalidOperationException("Current cooking effect inputs are incomplete.");
            return new OfflineCookingEffectCatalog(data,
                FightOfficialCombatCatalog.LoadSkillPropertyInput(skillJson, hashes.SkillPropertiesSha256, data.Manifest));
        }
        private OfflineCookingEffectCatalog(Data data, FightOfficialCombatCatalog numbers)
        {
            skillProperties = numbers; buffSubRank = data.BuffSubRank;
            statuses = data.Statuses.ToDictionary(row => row.ClassId);
            conditions = data.Scopes.ToDictionary(row => row.Id,
                row => OfficialEquipmentJson.Parse(row.ConditionJson) as Dictionary<string, object>);
            recipes = data.Recipes.ToDictionary(row => row.Id);
            tiers = OfficialCookingEffects.PrepareTiers(data.Tiers);
            properties = data.Properties.ToDictionary(row => row.ClassId,
                row => row.Levels.ToDictionary(level => level.Level,
                    level => level.Values.ToDictionary(property => property.Id, property => property.Value)));
            maximumLevels = data.Properties.ToDictionary(row => row.ClassId, row => row.Maximum);
            propNames = data.PropNames.ToDictionary(row => row.Id, row => row.Name);
            texts = data.Texts.ToDictionary(row => row.Key, row => row.Value);
            foreach (var status in statuses.Values) {
                if (status.Scopes == null || status.FightStatusIds == null || status.Scopes.Any(id => !conditions.ContainsKey(id))
                    || status.FightStatusIds.Any(id => !numbers.HasEntityPropertyDefinition(id)))
                    throw new InvalidOperationException("An original cooking scope or property definition is unbound.");
            }
            foreach (var recipe in recipes.Values) {
                if (recipe.Effect == null || recipe.Effect.PropTypes == null || !tiers.ContainsKey(recipe.Id))
                    throw new InvalidOperationException("An original permanent cooking effect is unbound.");
                foreach (int property in recipe.Effect.PropTypes) ReadProperty(recipe.Effect.PropId, recipe.Rank, property);
            }
        }
        private static void Verify(string json, string expected)
        {
            using var sha = SHA256.Create();
            string actual = BitConverter.ToString(sha.ComputeHash(Encoding.UTF8.GetBytes(json))).Replace("-", "").ToLowerInvariant();
            if (actual != expected) throw new InvalidOperationException("Current cooking effect input SHA-256 differs.");
        }
        public CookingDescriptionStatus Status(int id) => statuses.TryGetValue(id, out var status) ? status : null;
        public string PropertyNameKey(int baseProperty) => "PropType." + propNames[baseProperty];
        public bool TryGetTiers(int cookingId, out IReadOnlyList<CookingEffectTier> values)
        {
            bool found = tiers.TryGetValue(cookingId, out var rows);
            values = rows;
            return found;
        }
        public bool TryGetTierInRange(int cookingId, long count, out CookingEffectTier tier)
            => OfficialCookingEffects.TryGetTierInRange(tiers, cookingId, count, out tier);
        public bool ScopeLimited(int id, bool playerAvailable, Func<Dictionary<string, object>, bool> isMet)
        {
            var condition = conditions[id];
            if (condition == null) return false;
            if (!playerAvailable) return true;
            return !isMet(condition);
        }
        public IReadOnlyDictionary<int, long> SkillProperties(int entityId)
        {
            if (!skillProperties.HasEntityPropertyDefinition(entityId))
                throw new InvalidOperationException("Current cooking status properties are unbound: " + entityId);
            return skillProperties.CalculateSkillProps(entityId, 1, 1, buffSubRank);
        }
        public bool TryAccumulatePermanent(int cookingId, long count, Dictionary<int, long> result)
        {
            if (!recipes.TryGetValue(cookingId, out var recipe)) return false;
            OfficialCookingEffects.CalcCookingPropValue(recipe, count, ref result, tiers, ReadProperty);
            return true;
        }
        public IReadOnlyDictionary<int, long> PermanentProperties(int cookingId, long count = 1)
        {
            var result = new Dictionary<int, long>();
            if (!TryAccumulatePermanent(cookingId, count, result))
                throw new InvalidOperationException("Current permanent cooking effect is unbound: " + cookingId);
            return result;
        }
        private long ReadProperty(int classId, int level, int property)
        {
            var rows = properties[classId];
            if (!rows.TryGetValue(level, out var values)) {
                int maximum = maximumLevels[classId];
                if (level < maximum || !rows.TryGetValue(maximum, out values))
                    throw new InvalidOperationException("The exact current cooking property level is unbound: " + classId + "/" + level);
            }
            return values.TryGetValue(property, out long value) ? value : 0L;
        }
    }
}
