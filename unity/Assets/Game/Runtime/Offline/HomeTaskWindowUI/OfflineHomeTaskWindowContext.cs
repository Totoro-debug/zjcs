using System;
using UnityEngine;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.HomeTaskActivityUI;
using Zjcs.Official.HomeTaskHonorUI;
using Zjcs.Official.HomeTaskCostUI;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.HomeTaskWindowUI
{
    // Sections retain their actual task owners. The panel's aggregate event view
    // does not replace the player supplied to task/condition/transaction methods.
    public sealed class OfflineHomeTaskWindowContext
    {
        public IHomeTaskPanelServices Panel;
        public IHomeTaskListServices UsuallyList, HonorList;
        public IHomeDelegateTaskListServices DelegateList;
        public IHomeTaskRowServices UsuallyRows;
        public IHomeDelegateTaskRowServices DelegateRows;
        public IHomeTaskHonorRowServices HonorRows;
        public IHomeTaskCostServices Cost;
        public IHomeTaskActivityServices Activities;
        public Func<int, int> NextEffectRandom;
        public IProfessionSoundHost Sound;
        public IFontAssetFontService Fonts;
        public OfficialHomeTopBarAssetCatalog CurrencyCatalog;
        public Func<PlayerItemType, int, IDisposable> BindCurrencyPlayer;
        // Existing shared NPC/title/tip-dot/function services bind their native
        // controls here, including dynamically borrowed row/effect prefabs.
        public Action<GameObject> BindSharedControls;

        internal void RequireBound()
        {
            if (Panel?.Player == null || UsuallyList?.Player == null || DelegateList?.Player == null || HonorList?.Player == null
                || UsuallyRows?.Player == null || DelegateRows?.Player == null || HonorRows?.Player == null
                || Cost?.Player == null || Activities == null || NextEffectRandom == null || Sound == null || Fonts == null || BindSharedControls == null
                || !CurrencyCatalog || BindCurrencyPlayer == null)
                throw new InvalidOperationException("Bind every original task-window section and shared control before activation.");
        }
    }
}
