using UnityEngine;

namespace Zjcs.Official.BattleUnitUI
{
    // Exact operations consumed from the original map proxy and loading manager.
    public interface IMapHpSliderEffectServices
    {
        GameObject MapRoot { get; }
        bool IsFront { get; }
        bool LoadingPanelAvailable { get; }
        bool SplashHidden { get; }
    }
}
