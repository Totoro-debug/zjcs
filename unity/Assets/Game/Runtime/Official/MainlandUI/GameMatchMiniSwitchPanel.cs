using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.WorldUI;
namespace Zjcs.Official.MainlandUI
{
    public sealed class GameMatchMiniSwitchPanel : GameMatchMiniPanel
    {
        private enum SwitchType { InstantToFull, InstantToSimple, SwitchToFull, SwitchToSimple }
        [SerializeField] private WorldStateSwitcher<SwitchType> mShowStates;
        [SerializeField] private WorldMultiLanguageText mSmallLeftTimeText;
        [SerializeField] private Button mFullContentBtn, mSimpleContentBtn;
        protected override void Awake()
        {
            base.Awake();
            if (mFullContentBtn) mFullContentBtn.onClick.AddListener(OnShowFullContent);
            if (mSimpleContentBtn) mSimpleContentBtn.onClick.AddListener(OnShowSimpleContent);
            ResetAnim();
        }
        protected override void OnDestory()
        {
            if (mFullContentBtn) mFullContentBtn.onClick.RemoveListener(OnShowFullContent);
            if (mSimpleContentBtn) mSimpleContentBtn.onClick.RemoveListener(OnShowSimpleContent);
            base.OnDestory();
        }
        private void ResetAnim() => mShowStates.SetState(SwitchType.InstantToSimple);
        protected override void SetLeftTimeText(string value) { base.SetLeftTimeText(value); mSmallLeftTimeText.SetKey(value); }
        private void OnShowFullContent() => mShowStates.SetState(SwitchType.SwitchToFull);
        private void OnShowSimpleContent() => mShowStates.SetState(SwitchType.SwitchToSimple);
        protected override void ShowContent() { base.ShowContent(); ResetAnim(); }
    }
}
