using System;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.HomeAirship
{
    // Source sprites retain their native Unity asset identities and dependencies.
    public sealed class OfflineHomeAirshipAssets : ScriptableObject
    {
        [SerializeField] private Sprite mUnrepairedBackground;
        [SerializeField] private Sprite mRepairedBackground;
        [SerializeField] private TipDotNodeGraph mTradeGraph;
        [SerializeField] private string mUnlockNotice;
        public Sprite UnrepairedBackground => mUnrepairedBackground;
        public Sprite RepairedBackground => mRepairedBackground;
        public TipDotNodeGraph TradeGraph => mTradeGraph;
        public string UnlockNotice => mUnlockNotice;

        public static OfflineHomeAirshipAssets LoadDefault()
        {
            var assets = Resources.Load<OfflineHomeAirshipAssets>("Home/Airship/airship-assets");
            if (!assets || !assets.mUnrepairedBackground || !assets.mRepairedBackground || !assets.mTradeGraph
                || string.IsNullOrEmpty(assets.mUnlockNotice))
                throw new InvalidOperationException("The original airship background assets are unavailable.");
            return assets;
        }
    }
}
