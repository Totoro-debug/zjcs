using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.EquipmentUI
{
    public sealed class PlayerGemBlessPropItem : MonoBehaviour
    {
        [SerializeField] private Button mButton;
        [SerializeField] private BlessLevelTextViewChanger mTextViewChanger;
        private int mItemRank, mServerRank;
        private string mNameDesc, mValueDesc;
        private bool mIsEffect => mItemRank == mServerRank;
        public IEquipmentGemServices Services { get; set; }
        private void Awake() { if (mButton) mButton.onClick.AddListener(OnClick); }
        public void Init(int itemRank, int serverRank, string nameDesc, string valueDesc)
        {
            mItemRank = itemRank; mServerRank = serverRank;
            mNameDesc = nameDesc; mValueDesc = valueDesc;
            mTextViewChanger.Refresh(mIsEffect);
        }
        private void OnClick()
        {
            if (mServerRank == 0) return; // Original Rank.None.
            if (!mIsEffect) { Services.PopupRankMismatch(this, "ui_rank_gem_prop_dismatch"); return; }
            Services.PopupBless(this, mItemRank, Services.Text("ui_blessing_prop_desc", mNameDesc, mValueDesc), mIsEffect);
        }
    }
}
