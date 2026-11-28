using Zjcs.Official.BattleHudUI;
namespace Zjcs.Presentation.Combat
{
    public sealed class OfficialBattleSpeedFightHost : BattleHudFight
    {
        internal IBattleHudFightComponent Value;
        public override IBattleHudFightComponent Component => Value;
    }
}
