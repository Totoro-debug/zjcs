using Zjcs.Official.BattleHudUI;
namespace Zjcs.Presentation.Combat
{
    [UnityEngine.ExecuteAlways]
    public sealed class OfficialBattleSpeedFightHost : BattleHudFight
    {
        internal IBattleHudFightComponent Value;
        public override IBattleHudFightComponent Component => Value;
        public bool OwnLifetime { get; set; }
        private void Update()
        {
            if (OwnLifetime) (Value as OfficialBattleNativeSpeed)?.Tick();
        }
        private void OnDestroy()
        {
            if (OwnLifetime) (Value as OfficialBattleNativeSpeed)?.DisposeFromFight();
        }
    }
}
