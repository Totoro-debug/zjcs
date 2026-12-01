#if UNITY_EDITOR
using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using StoryNodeRegister = Zjcs.Official.StoryNodes.StoryNodeRegister;
using UnityEngine;
using Zjcs.Official.EquipmentUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryNodes;
using Zjcs.Official.WorldUI;

public sealed partial class InitialMainlineHomeRunner
{
    [Serializable] private sealed class EquipmentListTexts { public EquipmentListText[] texts; }
    [Serializable] private sealed class EquipmentListText { public string key, text; }
    private IEnumerator CheckNativeEquipmentList()
    {
        var prefab = Resources.Load<GameObject>("Equipment/UI/CharacterPanelEquipListPanel");
        Require(prefab, "The complete native equipment-list prefab imported.");
        var staging = new GameObject("Native equipment list inactive binding");
        staging.SetActive(false);
        staging.transform.SetParent(home.Hud.CanvasTransform, false);
        var root = Instantiate(prefab, staging.transform, false);
        var texts = JsonUtility.FromJson<EquipmentListTexts>(Resources.Load<TextAsset>("Equipment/UI/list-texts").text)
            .texts.ToDictionary(value => value.key, value => value.text);
        foreach (var label in root.GetComponentsInChildren<WorldMultiLanguageText>(true))
            label.Localizer = key => texts.TryGetValue(key, out string text) ? text : key;
        var service = new EmptyEquipmentListProbe(home.NativeStorageStoryNodes);
        var panel = root.GetComponent<CharacterPanelEquipListPanel>();
        panel.Services = service;
        foreach (var node in root.GetComponentsInChildren<StoryNodeRegister>(true)) node.NodeRegisterManager = service.StoryNodes;
        var rowPrefab = panel.myScrollRect.DefaultPrefabSource.Prefab;
        Require(rowPrefab && rowPrefab.name == "CharacterPanelEquipListItem"
            && rowPrefab.GetComponent<CharacterPanelEquipListPanelItem>(),
            "The original scroll source retains its actual equipment row prefab.");
        foreach (var canvas in root.GetComponentsInChildren<Canvas>(true))
        {
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            canvas.worldCamera = null;
        }
        root.transform.SetParent(home.Hud.CanvasTransform, false);
        root.SetActive(true);
        panel.Init(10);
        var popup = root.GetComponent<WorldPopupWindow>();
        popup.SetCanvasSortingOrder(100);
        popup.Show();
        yield return new WaitForSeconds(.5f);
        Require(service.Queries == 1 && panel.EquipPos == 10 && panel.myScrollRect.totalCount == 0
            && panel.EmptyTipsGo.activeInHierarchy, "The original empty-list branch uses the local player query.");
        panel.DisableScrollDrag(); Require(!panel.myScrollRect.vertical, "The original guide can disable list dragging.");
        panel.EnableScrollDrag(); Require(panel.myScrollRect.vertical, "The original guide restores list dragging.");
        yield return Capture("initial-equipment-native-empty-list.png");
        service.NotifyEquipUpdate();
        Require(service.Closed == root && !root.activeSelf, "A real equipment update closes the list through its original subscription.");
        root.SetActive(true);
        panel.Init(10);
        Require(service.Queries == 2, "Reopening the native list queries current player data.");
        root.SetActive(false);
        Require(service.Subscribers == 0, "Closing the native list unregisters equipment updates.");
        Destroy(root); Destroy(staging);
        Debug.Log("INITIAL_NATIVE_EQUIPMENT_LIST_PASSED: native hierarchy/row reference, empty branch, guide drag flags, equip update, reopen and cleanup.");
    }

    // This fixture exercises the no-items branch without synthesizing equipment,
    // inventory grants, icon graphics, a compare window, or completed story nodes.
    private sealed class EmptyEquipmentListProbe : IEquipmentListServices
    {
        private Action<int, ulong, ulong> updated;
        internal int Queries;
        internal GameObject Closed;
        internal int Subscribers => updated?.GetInvocationList().Length ?? 0;
        public event Action<int, ulong, ulong> OnEquipUpdate { add => updated += value; remove => updated -= value; }
        public IStoryNodeRegisterMgr StoryNodes { get; }
        internal EmptyEquipmentListProbe(IStoryNodeRegisterMgr nodes) => StoryNodes = nodes;
        internal void NotifyEquipUpdate() => updated?.Invoke(10, 0, 1);
        public void GetCanWearEquipItems(int pos, List<IEquipmentListItem> items) { Queries++; items.Clear(); }
        public int CompareOnEquipListPanel(IEquipmentListItem a, IEquipmentListItem b) => throw new NotSupportedException();
        public void Close(GameObject window) { Closed = window; window.SetActive(false); }
        public void OpenCompare(IWindowOperator owner, int pos, IEquipmentListItem item, Action opened) => throw new NotSupportedException();
        public void RegisterNewMark(CharacterPanelEquipListPanelItem item) => throw new NotSupportedException();
        public void UnregisterNewMark(CharacterPanelEquipListPanelItem item) => throw new NotSupportedException();
        public void RemoveNewItem(ulong index) => throw new NotSupportedException();
        public bool IsEquipCabinetTakeOut(ulong index) => throw new NotSupportedException();
        public void TriggerNewMarkUpdate(CharacterPanelEquipListPanelItem item) => throw new NotSupportedException();
        public ItemIcon ReuseIcon(ItemIcon previous, IEquipmentListItem item, Transform slot) => throw new NotSupportedException();
        public void RecycleIcon(ItemIcon icon) => throw new NotSupportedException();
    }
}
#endif
