using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
namespace Zjcs.Official.MainlandUI
{
    public sealed class AchievementChestAwardBtn : MonoBehaviour
    {
        public TipDotNodeLinker Linker;
        public WorldStateSwitcher<bool> StateSwitcher;
        private void OnEnable() { Linker.OnStateChanged.AddListener(OnStateChanged); Refresh(); }
        private void OnDisable() => Linker.OnStateChanged.RemoveListener(OnStateChanged);
        private void OnStateChanged(TipDotStateInfo info) => Refresh();
        private void Refresh() => StateSwitcher.SetState(Linker.IsShowTip);
    }
}
