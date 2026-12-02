using UnityEngine;
namespace Zjcs.Official.MainlandUI
{
    public sealed class AloneWorldMapEntryUIItem : MonoBehaviour
    {
        private AloneWorldMapEntryItemContentBase mItemContent;
        public GameObject BorrowContentItem(AloneWorldMapEntryUIManager manager, MainlandAloneMapData data, RectTransform slot)
        {
            mItemContent = manager.Borrow(manager.Services.UiPrefabPath(data.AloneMapEntryId), slot);
            mItemContent.Init(manager, data); return mItemContent.gameObject;
        }
        public void TryRecyle(AloneWorldMapEntryUIManager manager)
        {
            if (!mItemContent) return;
            if (manager) manager.Return(mItemContent); else Destroy(mItemContent.gameObject);
            mItemContent = null;
        }
    }
}
