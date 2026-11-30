using System.Collections.Generic;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using UnityEngine.UI;

namespace Zjcs.Official.EquipmentUI
{
    // CharacterPanelEquipListPanel: original fields, lifecycle and list order;
    // player/window dependencies are supplied through the scene's local host.
    public sealed class CharacterPanelEquipListPanel : MonoBehaviour, LoopScrollDataSource
    {
        public GameObject myEquipItemPrefab;
        public GameObject EmptyTipsGo;
        public LoopVerticalScrollRect myScrollRect;
        public List<IEquipmentListItem> myItemDataList = new List<IEquipmentListItem>();
        private RectTransform mFirstEquipSlot;
        public IEquipmentListServices Services { get; set; }
        public int EquipPos { get; set; }

        private void OnEnable() => Services.OnEquipUpdate += MainPlayer_OnEquipUpdate;
        private void OnDisable()
        {
            if (Services != null) Services.OnEquipUpdate -= MainPlayer_OnEquipUpdate;
            myScrollRect.ClearCells();
            if (Services == null) return;
            foreach (var item in myItemDataList) Services.RemoveNewItem(item.ItemIndex);
        }

        public void Init(int pos) { EquipPos = pos; RefreshEquipList(); }
        private void MainPlayer_OnEquipUpdate(int pos, ulong from, ulong to) => Services.Close(gameObject);
        private void RefreshEquipList()
        {
            Services.GetCanWearEquipItems(EquipPos, myItemDataList);
            myItemDataList.Sort(Services.CompareOnEquipListPanel);
            myScrollRect.dataSource = this;
            myScrollRect.totalCount = myItemDataList.Count;
            myScrollRect.RefillCells();
            TryShowEmptyTips();
        }
        private void TryShowEmptyTips() => EmptyTipsGo.SetActive(myItemDataList.Count <= 0);
        public void ProvideData(Transform target, int index)
        {
            if (index == 0) mFirstEquipSlot = target as RectTransform;
            target.GetComponent<CharacterPanelEquipListPanelItem>().Init(myItemDataList[index], EquipPos, index);
        }
        public void DisableScrollDrag() => myScrollRect.vertical = false;
        public void EnableScrollDrag() => myScrollRect.vertical = true;
        public async UniTask<RectTransform> GetFirstEquipSlot(CancellationToken token)
        {
            await UniTask.WaitUntil(() => mFirstEquipSlot != null, PlayerLoopTiming.Update, token);
            return mFirstEquipSlot;
        }
    }
}
