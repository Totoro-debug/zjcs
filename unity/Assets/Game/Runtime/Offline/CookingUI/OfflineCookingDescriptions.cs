using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Offline.Cooking;
using Zjcs.Offline.Progression;
using Zjcs.Official.Cooking;
using Zjcs.Official.WorldUI;

namespace Zjcs.Offline.CookingUI
{
    public sealed class OfflineCookingDescriptions : ICookingDescriptionServices
    {
        private readonly OfficialCookingCatalog cooking;
        private readonly OfflineCookingEffectCatalog effects;
        private readonly Func<string, string> text;
        private readonly Func<string, object[], string> format;
        private readonly Func<bool> playerAvailable;
        private readonly Func<Dictionary<string, object>, bool> conditionMet;
        public OfflineCookingDescriptions(OfficialCookingCatalog cooking, OfflineCookingEffectCatalog effects,
            Func<string, string> text, Func<string, object[], string> format,
            Func<bool> playerAvailable, Func<Dictionary<string, object>, bool> conditionMet)
        {
            this.cooking = cooking ?? throw new ArgumentNullException(nameof(cooking));
            this.effects = effects ?? throw new ArgumentNullException(nameof(effects));
            this.text = text ?? throw new ArgumentNullException(nameof(text));
            this.format = format ?? throw new ArgumentNullException(nameof(format));
            this.playerAvailable = playerAvailable ?? throw new ArgumentNullException(nameof(playerAvailable));
            this.conditionMet = conditionMet ?? throw new ArgumentNullException(nameof(conditionMet));
        }
        public string Text(string key) => text(key);
        public string Format(string key, params object[] args) => format(key, args);
        public string PropertyName(int baseProperty) => text(effects.PropertyNameKey(baseProperty));
        public CookingDescriptionStatus Status(int id) => effects.Status(id);
        public bool ScopeLimited(int id) => effects.ScopeLimited(id, playerAvailable(), conditionMet);
        public IReadOnlyDictionary<int, long> SkillProperties(int entityId) => effects.SkillProperties(entityId);
        public IReadOnlyDictionary<int, long> PermanentProperties(int cookingId) => effects.PermanentProperties(cookingId);

        // LanguageUtils.SetCookingFormulaDesc: absent recipes leave the existing
        // label untouched; present effects retain recovery, buff, prop order.
        public void SetDescription(WorldMultiLanguageText target, int cookingId)
        {
            if (TryGetDescription(cookingId, out string description)) target.SetKey("{0}", description);
        }
        public bool TryGetDescription(int cookingId, out string description)
        {
            description = null;
            if (!cooking.TryGetRecipe(cookingId, out var recipe)) return false;
            var lines = new List<string>();
            foreach (int type in new[] { 0, 1, 2 }) {
                var effect = recipe.effects.FirstOrDefault(value => value.type == type);
                if (effect == null) continue;
                switch (type) {
                    case 0: lines.Add(OfficialCookingEffects.Recovery(effect.curePercent, effect.cureValue, this)); break;
                    case 1: lines.Add(OfficialCookingEffects.Buff(effect.statusEffectId, this)); break;
                    case 2: lines.Add(OfficialCookingEffects.Permanent(cookingId, this)); break;
                }
            }
            description = string.Join("\n", lines);
            return true;
        }
    }
}
