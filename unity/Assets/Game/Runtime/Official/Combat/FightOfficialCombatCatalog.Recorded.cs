using System.Collections.Generic;

namespace Zjcs.Combat.Official
{
    public sealed partial class FightOfficialCombatCatalog
    {
        // Recorded entities already contain their hit results; presentation-only skills
        // still read the same immutable configuration without requiring a simulation graph.
        public FightBattleSkillDefinition ReadRecordedSkill(int entityId, int slot, int itemId)
            => CreateSkillCore(entityId, slot, itemId, 1, 1, 1, null, false, false);
    }
}
