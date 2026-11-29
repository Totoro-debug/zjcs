using System;
using System.Collections.Generic;
using System.Reflection;
using Zjcs.Official.HomeDecorationUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;

namespace UnityEngine { }
namespace Zjcs.Official.ProfessionUI
{
    public class UIBase
    {
        protected void InitWrapper(Action action) { action(); }
        protected virtual void OnEnableAndInited() { }
        protected virtual void OnDisableAndInited() { }
    }
    public interface IProfessionItemInfo { int ClassId { get; } }
    public interface IProfessionItemData { IProfessionItemInfo Info { get; } }
    public class ItemIcon { }
    public sealed class ItemIconHomeSkin : ItemIcon
    {
        public bool Selected, Equipped, Named;
        public IProfessionItemInfo Info;
        public Action<ItemIcon> Click;
        public void Init(IProfessionItemInfo info) { Info = info; }
        public void SetBottomName() { Named = true; }
        public void SetClickListener(Action<ItemIcon> action) { Click = action; }
        public void SetSelectStatus(bool value) { Selected = value; }
        public void SetEquipStatus(bool value) { Equipped = value; }
    }
}
namespace Zjcs.Official.WorldUI
{
    public sealed class WorldStateSwitcher<T> { public T State; public void SetState(T state) { State = state; } }
}

public static class HomeDecorationItemChecks
{
    sealed class Info : IProfessionItemInfo { public int ClassId { get; set; } }
    sealed class Item : IProfessionItemData { public IProfessionItemInfo Info { get; set; } }
    sealed class Card : HomeSkinItem
    {
        public void Enable() { OnEnableAndInited(); }
        public void Disable() { OnDisableAndInited(); }
    }
    sealed class Services : IHomeDecorationItemServices
    {
        public bool CanShow;
        public int Registered, Unregistered;
        public IProfessionItemData Owned, Removed;
        public void Register(IHomeDecorationItemNewMark marker) { Registered++; }
        public void UnRegister(IHomeDecorationItemNewMark marker) { Unregistered++; }
        public bool CanShowNewMark(IProfessionItemInfo info) { return CanShow; }
        public IEnumerable<IProfessionItemData> FindItemsById(int id) { yield return Owned; }
        public void RemoveNewItem(IProfessionItemData item) { Removed = item; }
    }
    static int checks;
    static void Require(bool value, string message) { if (!value) throw new Exception(message); checks++; }
    public static int Run()
    {
        checks = 0;
        var info = new Info { ClassId = 4215 };
        var sameId = new Info { ClassId = 4215 };
        var data = new HomeSkinItemInfo { ItemInfo = info };
        Require(data == new HomeSkinItemInfo { ItemInfo = info }, "Identity compares the original item reference");
        Require(data != new HomeSkinItemInfo { ItemInfo = sameId }, "A matching ID does not replace item identity");
        Require(data != new HomeSkinItemInfo { ItemInfo = info, IsPreview = true }, "Preview participates in identity");
        var services = new Services { Owned = new Item { Info = info } };
        var icon = new ItemIconHomeSkin();
        var mark = new WorldStateSwitcher<bool>();
        var card = new Card { Services = services, ItemIcon = icon, NewMarkStateSwitcher = mark };
        int selected = 0, canSelect = 0;
        card.Init(data, true, false, value => { canSelect++; return false; }, value => selected++);
        card.Enable();
        Require(services.Registered == 1 && icon.Info == info && icon.Named, "Activation initializes icon before registration");
        Require(icon.Equipped && !icon.Selected, "Wearing and selection are independent");
        icon.Click(icon);
        Require(canSelect == 1 && selected == 0 && !icon.Selected, "Rejected selection has no callback or state change");
        card.Init(data, false, false, null, value => selected++);
        card.Enable();
        icon.Click(icon); icon.Click(icon);
        Require(selected == 1 && icon.Selected && !icon.Equipped, "One selected card invokes its callback only once");
        card.SetSelectStatus(false); icon.Click(icon);
        Require(selected == 2 && icon.Selected, "Deselection permits another original click");
        card.BeforeNewItemUpdate();
        card.OnNewItemUpdate(new Item { Info = new Info { ClassId = 999 } });
        card.AfterNewItemUpdate();
        Require(!mark.State, "Unrelated inventory items do not set a new mark");
        services.CanShow = false; card.OnNewItemUpdate(services.Owned); card.AfterNewItemUpdate();
        Require(!mark.State, "A decoration that cannot be worn has no new mark");
        services.CanShow = true; card.OnNewItemUpdate(services.Owned); card.AfterNewItemUpdate();
        Require(mark.State, "A wearable new decoration shows the original mark");
        card.Disable();
        Require(services.Removed == services.Owned && services.Unregistered == 1 && !mark.State,
            "Disable removes the exact owned item mark, then unregisters");
        services.Removed = null; card.RemoveNewMark();
        Require(services.Removed == null, "Repeated cleanup does not remove another item mark");
        card.BeforeNewItemUpdate(); card.AfterNewItemUpdate();
        Require(!mark.State, "New mark refresh resets stale state");
        return checks;
    }
}
