using System;

namespace Zjcs.Combat.Official
{
    public sealed partial class FightOfficialCombatCatalog
    {
        // A parser owner for verified numeric inputs, sharing the same original
        // CalcSkillProps implementation as battle. This creates no battle state.
        public static FightOfficialCombatCatalog LoadSkillPropertyInput(string json, string sha256, string manifest)
        {
            VerifyPayload("skill property input", json, sha256, manifest);
            var data = Object(OfficialJson.Parse(json), "skill property input");
            if (string.IsNullOrEmpty(manifest) || !string.Equals(Convert.ToString(Required(data, "manifest")), manifest, StringComparison.Ordinal))
                throw new InvalidOperationException("Skill property input belongs to a different official source.");
            var catalog = new FightOfficialCombatCatalog {
                skillPropertyNames = Object(Required(data, "prop_names"), "property names")
            };
            catalog.ParseSkillPropertyTables(data);
            return catalog;
        }
    }
}
