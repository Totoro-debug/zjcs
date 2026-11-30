using System;
using UnityEngine;
using UnityEngine.EventSystems;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.EquipmentUI
{
    public sealed class CharacterPanelEquipListPanelItem : MonoBehaviour, IPointerClickHandler,
        IWindowOperator, ILoopScrollItemRecyclable
    {
        [SerializeField] private Transform mSlot;
        private ItemIcon mItemIcon;
        private int EquipPos;
        private IEquipmentListItem ItemData;
        private bool mShowAttach, myShowNewMark;
        private int mIndex = -1;
        private Action mOnIconClick;
        public IEquipmentListServices Services { get; set; }
        public ItemIcon ItemIcon => mItemIcon;
        public GameObject Operator => gameObject;
        private void Start() => Services.RegisterNewMark(this);
        private void OnDestroy() => Services?.UnregisterNewMark(this);
        private void OnItemClick(ItemIcon icon)
        {
            if (ItemData == null) return;
            Services.RemoveNewItem(ItemData.ItemIndex);
            Services.OpenCompare(this, EquipPos, ItemData, () => mOnIconClick?.Invoke());
        }
        public void BeforeNewItemUpdate() => myShowNewMark = false;
        public void OnNewItemUpdate(IEquipmentListItem data)
        {
            if (!myShowNewMark && !Services.IsEquipCabinetTakeOut(data.ItemIndex)
                && ItemData.ItemIndex == data.ItemIndex) myShowNewMark = true;
        }
        public void AfterNewItemUpdate()
        {
            if (mShowAttach) mItemIcon.SetAttachment(ItemIconAttachmentType.NewTip, myShowNewMark);
        }
        public void OnPointerClick(PointerEventData eventData)
        {
            if (ItemData != null) Services.RemoveNewItem(ItemData.ItemIndex);
        }
        public void Init(IEquipmentListItem data, int pos, int index = -1, bool showAttach = true, Action onIconClick = null)
        {
            ItemData = data; EquipPos = pos; mIndex = index; mShowAttach = showAttach; mOnIconClick = onIconClick;
            SetItemIcon();
            Services.TriggerNewMarkUpdate(this);
            if (index == 0) Services.StoryNodes.RegisterNode("EquipListPanel.FirstItem", mItemIcon.gameObject);
        }
        public void OnRecycle()
        {
            if (!mItemIcon) return;
            Services.RecycleIcon(mItemIcon);
            mItemIcon = null;
        }
        private void SetItemIcon()
        {
            mItemIcon = Services.ReuseIcon(mItemIcon, ItemData, mSlot);
            mItemIcon.SetClickListener(OnItemClick);
            mItemIcon.SetBottomName();
        }
        private void OnDisable()
        {
            if (mIndex == 0) Services.StoryNodes.UnregisterNode("EquipListPanel.FirstItem");
        }
    }
}
