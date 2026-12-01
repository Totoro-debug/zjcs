#if UNITY_EDITOR
using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Official.EquipmentUI;
using Zjcs.Official.ProfessionUI;

public sealed partial class InitialMainlineHomeRunner
{
    private IEnumerator CheckEquipmentIconServices()
    {
        // Isolated component-contract fixture. These objects are never used as
        // production UI or evidence that native equipment graphics are complete.
        var root = new GameObject("Equipment icon service fixture"); root.SetActive(false);
        var service = new EquipmentIconServiceProbe();
        var locked = new GameObject("Locked"); locked.transform.SetParent(root.transform, false);
        var unlocked = new GameObject("Unlocked"); unlocked.transform.SetParent(root.transform, false);
        var buttonRoot = new GameObject("Lock button", typeof(RectTransform), typeof(Image), typeof(Button));
        buttonRoot.transform.SetParent(root.transform, false);
        var lockUi = root.AddComponent<EquipLockUI>(); lockUi.Services = service;
        lockUi.LockedObj = locked; lockUi.UnlockObj = unlocked; lockUi.LockBtn = buttonRoot.GetComponent<Button>();
        lockUi.Init(42); root.SetActive(true); yield return null;
        Require(service.LockSubscriptions == 1 && !locked.activeSelf && unlocked.activeSelf,
            "Original lock control subscribes once and reads the indexed item's unlocked state.");
        var pointer = new PointerEventData(EventSystem.current) { button = PointerEventData.InputButton.Left };
        ExecuteEvents.Execute(buttonRoot, pointer, ExecuteEvents.pointerClickHandler);
        Require(service.Locked && locked.activeSelf && !unlocked.activeSelf && service.Message == "ui_tip_equip_lock",
            "Original lock click commits the toggled state and selects its native notification.");
        service.NotifyLock(99, false);
        Require(locked.activeSelf, "An update for a different item does not refresh this lock.");
        ExecuteEvents.Execute(buttonRoot, pointer, ExecuteEvents.pointerClickHandler);
        Require(!service.Locked && !locked.activeSelf && unlocked.activeSelf && service.Message == "ui_tip_equip_unlock",
            "The second native click unlocks the same item.");
        root.SetActive(false); Require(service.LockSubscriptions == 0, "Disabled lock controls unsubscribe.");
        root.SetActive(true); Require(service.LockSubscriptions == 1, "Reopened lock controls resubscribe exactly once.");

        var gemRoot = new GameObject("Mini-gem fixture"); gemRoot.SetActive(false);
        var image = new GameObject("MiniGemImage", typeof(RectTransform), typeof(Image)).GetComponent<Image>();
        image.transform.SetParent(gemRoot.transform, false);
        var gem = gemRoot.AddComponent<ItemIconMiniGem>(); gem.Services = service; gem.MiniGemIcon = image;
        gem.Init(7); gemRoot.SetActive(true);
        Require(image.gameObject.activeSelf && image.sprite == service.Sprite && service.Loads == 1,
            "The native mini-gem resolves its configured gem type and sprite lease.");
        gemRoot.SetActive(false); Require(service.Disposals == 1, "Disabling releases its sprite lease.");
        gemRoot.SetActive(true); Require(service.Loads == 2, "Reopening reacquires the original sprite.");
        gem.Init(); Require(!image.gameObject.activeSelf && service.Disposals == 2,
            "Reinitializing to an empty gem releases the prior sprite and hides its graphic.");
        gem.Init(999); Require(!image.gameObject.activeSelf, "Unknown gem definitions use the original empty branch.");
        root.SetActive(false); gemRoot.SetActive(false);
        Destroy(root); Destroy(gemRoot); service.Dispose();
        Debug.Log("EQUIPMENT_ICON_SERVICES_PASSED: native lock pointer events, indexed updates, reopen cleanup and mini-gem sprite lease lifetime.");
    }

    private sealed class EquipmentIconServiceProbe : IEquipmentIconServices, IEquipmentIconPlayer, IDisposable
    {
        Action<ulong, bool> changed;
        internal bool Locked;
        internal string Message;
        internal int Loads, Disposals;
        internal int LockSubscriptions => changed?.GetInvocationList().Length ?? 0;
        internal readonly Texture2D Texture = new Texture2D(1, 1);
        internal Sprite Sprite;
        internal EquipmentIconServiceProbe() => Sprite = Sprite.Create(Texture, new Rect(0, 0, 1, 1), Vector2.zero);
        public IEquipmentIconPlayer Player => this;
        public ulong Id => 1;
        public int Rank => 1;
        public int PlanesRank => 1;
        public int EquipInlayCountLimit => 2;
        public event Action<ulong, bool> OnEquipLockedUpdate { add => changed += value; remove => changed -= value; }
#pragma warning disable 0067
        public event Action<int, int> OnEquipUpgrade;
        public event Action<int, int, int> OnInlayGem, OnTakeOffGem;
        public event Action<int, ulong, ulong> OnEquipUpdate;
#pragma warning restore 0067
        internal void NotifyLock(ulong index, bool value) => changed?.Invoke(index, value);
        public bool IsEquipLocked(ulong index) { Require(index == 42, "The native lock queries its bound item index."); return Locked; }
        public void SetEquipLocked(ulong index, bool value, Action<object, int> completed)
        { Require(index == 42, "The native lock request targets its bound item."); Locked = value; NotifyLock(index, value); completed(null, 0); }
        public void SystemMessage(string key) => Message = key;
        public EquipmentIconGemInfo GemInfo(int id) => id == 7 ? new EquipmentIconGemInfo { GemType = 3 } : null;
        public string MiniGemIconPath(int type) { Require(type == 3, "Gem metadata supplies the original gem type."); return "probe-gem"; }
        public IProfessionAssetOperation<Sprite> LoadSprite(string path)
        { Require(path == "probe-gem", "The original gem address reaches the resource host."); Loads++; return new Lease(this); }
        sealed class Lease : IProfessionAssetOperation<Sprite>
        {
            EquipmentIconServiceProbe owner;
            internal Lease(EquipmentIconServiceProbe value) => owner = value;
            public bool IsValid => owner != null;
            public int Status => 1;
            public Sprite Result => owner.Sprite;
#pragma warning disable 0067
            public event Action<IProfessionAssetOperation<Sprite>> Completed;
#pragma warning restore 0067
            public void Dispose() { Require(owner != null, "A sprite lease is released only once."); owner.Disposals++; owner = null; }
        }
        public void Dispose() { Destroy(Sprite); Destroy(Texture); }
        public bool IsEquipWorn(ulong index) => throw new NotSupportedException();
        public bool TryGetEquip(int pos, out IEquipmentIconItem item) => throw new NotSupportedException();
        public Dictionary<int, int> GetGemsByEquipItem(IProfessionItemData item) => throw new NotSupportedException();
        public int GetEquipUpgradeLevel(int pos, int planes, out int bless) => throw new NotSupportedException();
        public bool IsLimitInlayGem(int index, int pos, int rank) => throw new NotSupportedException();
        public bool IsBetterEquipItem(IProfessionItemData item, out long diff) => throw new NotSupportedException();
        public bool CanUpgradeEquip(int pos) => throw new NotSupportedException();
        public int PositionForItemType(int type) => throw new NotSupportedException();
        public int CanEquip(int profession, int type, int pos) => throw new NotSupportedException();
        public string InlaidIconPath(int pos) => throw new NotSupportedException();
        public ItemIconMiniGem InstantiateMiniGem(GameObject prefab, Transform parent) => throw new NotSupportedException();
    }
}
#endif
