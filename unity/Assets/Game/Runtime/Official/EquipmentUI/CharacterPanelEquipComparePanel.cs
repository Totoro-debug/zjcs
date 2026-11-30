using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.WorldUI;
using EquipPosType = Zjcs.Official.HomeHudUI.EquipPos;

namespace Zjcs.Official.EquipmentUI
{
    public sealed class CharacterPanelEquipComparePanel : MonoBehaviour
    {
        public GameObject WearObj;
        public EquipDetailDialog WearEquipoDetail;
        public Button WearBtn;
        public GameObject CompareObj;
        public EquipDetailDialog OldEquipDetail, NewEquipDetail;
        public Button ReplaceBtn;
        [SerializeField] private WorldStateSwitcher<int> mIsBetterStateSwither;
        [SerializeField] private EquipCompareRedDotItem mEquipCompareRedDot;
        [SerializeField] private List<EquipRedDotItemBase> mEquipRedDots;
        [SerializeField] private WorldStateSwitcher<bool> mIsSelfItemSwitcher;
        public IEquipmentCompareServices Services { get; set; }
        public ulong Index { get; private set; }
        public int EquipPos { get; private set; }

        private void Awake()
        {
            WearBtn.onClick.AddListener(OnConfirmBtnClick);
            ReplaceBtn.onClick.AddListener(OnConfirmBtnClick);
        }
        public void Init(int position, ulong index) => Init(position, Services.Item(index));
        public void Init(int position, IEquipmentIconItem newItem, bool isCompareMyself = true)
        {
            EquipPos = position;
            Index = newItem.ItemIndex;
            bool own = newItem.PlayerId == Services.Player.Id;
            mIsSelfItemSwitcher.SetState(own);
            if (!Services.Player.TryGetEquip(position, out var worn))
            {
                WearObj.SetActive(true); CompareObj.SetActive(false);
                WearEquipoDetail.Init(newItem, 0);
            }
            else
            {
                WearObj.SetActive(false); CompareObj.SetActive(true);
                OldEquipDetail.Init(own, worn, 0, null, true);
                NewEquipDetail.Init(own, newItem, 0, null, true, isCompareMyself);
                mIsBetterStateSwither.SetState(CompareEquipScore(newItem, worn));
                mEquipCompareRedDot.SetCompareEquips(newItem, worn);
            }
            if (own)
                foreach (var redDot in mEquipRedDots) redDot.SetEquipPos((EquipPosType)position);
        }
        private int CompareEquipScore(IEquipmentIconItem next, IEquipmentIconItem previous)
        {
            long nextScore = Services.EquipScore(next), previousScore = Services.EquipScore(previous);
            return nextScore == previousScore ? 0 : previousScore > nextScore ? -1 : 1;
        }
        private void OnConfirmBtnClick()
        {
            // In the current original method suitId remains zero. The native
            // request therefore goes directly to OperPlayerWearEquip; no new
            // suit-confirmation condition is introduced by the local host.
            Services.Wear(EquipPos, Index, Services.CurrentFightGameId, OnWearSuccess);
        }
        private void OnWearSuccess()
        {
            Services.SystemMessage("CharacterPanel.WearEquipSuccess");
            Services.Close(gameObject);
        }
    }
}
