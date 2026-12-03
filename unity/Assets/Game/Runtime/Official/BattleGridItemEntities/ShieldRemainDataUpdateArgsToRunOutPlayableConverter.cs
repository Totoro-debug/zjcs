using System;
using Zjcs.Official.BattleSkillPlayables;

namespace Zjcs.Official.BattleGridItemEntities
{
    [Serializable]
    public sealed class ShieldRemainDataUpdateArgsToRunOutPlayableConverter : FightViewArgsConverter<PlayPlayableByIndexData>
    {
        public override bool TryConvert(FightViewEventArgs args, out PlayPlayableByIndexData data)
        {
            data = default;
            if (!(args is ShieldRemainDataUpdateArgs shield) || !shield.ApplyEntity || shield.RemainValue != 0L) return false;
            var id = shield.ApplyEntity.Id;
            data = new PlayPlayableByIndexData { Source = id, Target = id, Index = 0 };
            return true;
        }
    }
}
