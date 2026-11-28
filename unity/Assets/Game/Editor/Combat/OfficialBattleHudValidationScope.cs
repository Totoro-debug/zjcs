using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Presentation.Combat;

namespace Zjcs.Editor.Combat
{
    // A preview owns its in-memory player and native controls for exactly one scene.
    public sealed class OfficialBattleHudValidationScope
    {
        public OfficialBattleNativeSpeed Context { get; private set; }
        public float Multiplier { get; private set; } = 1;
        public int SuccessfulSwitches { get; private set; }

        public static OfficialBattleHudValidationScope Bind(OfficialBattleHudView view, Transform parent)
        {
            var owner = new GameObject("Native HUD validation services");
            owner.transform.SetParent(parent, false);
            var scope = new OfficialBattleHudValidationScope();
            var player = new OfflinePlayerProgress { Level = 5 };
            scope.Context = new OfficialBattleNativeSpeed(owner.transform, 1, () => player, null,
                id => id == 3005, () => scope.Multiplier, value =>
                {
                    scope.Multiplier = value;
                    scope.SuccessfulSwitches++;
                    scope.Context.NotifySpeedChanged();
                }, () => { }, () => null);
            ((OfficialBattleSpeedFightHost)scope.Context.Fight).OwnLifetime = true;
            view.BindNativeSpeed(scope.Context);
            scope.Context.Initialize();
            return scope;
        }

        public void Flush() => Context?.Tick();
    }
}
