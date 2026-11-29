using UnityEditor;
using UnityEngine;
using Zjcs.Presentation.Combat;

namespace Zjcs.Editor.Combat
{
    public static class OfficialBattleSourceValidation
    {
        [MenuItem("Zjcs/Combat/Validate Runtime Data Sources")]
        public static void Run()
        {
            var hud = OfficialBattleHudCatalog.LoadDefault();
            hud.Load();
            hud.TryGetUnitBar(0, out _);
            hud.LoadCustomActionWorldRuntime();
            OfficialBattleSkillQualityCatalog.Load();
            OfficialBattleSkillSlotBindings.Load();
            OfficialBattleModelCatalog.LoadDefault();
            OfficialBattleSkillEntityViewCatalog.Load();
            Debug.Log("Official battle runtime data sources and catalog bindings validated.");
        }
    }
}
